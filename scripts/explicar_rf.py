#!/usr/bin/env python3
"""SHAP out-of-fold para o benchmark Random Forest.

Cada observação é explicada por uma floresta treinada sem qualquer SKU do
mesmo modelo comercial. SHAP é interpretado como contribuição preditiva, não
como efeito causal.

Gera:
- dados/resultados/shap_importancia_features.csv
- dados/resultados/shap_importancia_conceitos.csv
- dados/resultados/shap_oof.csv
- dados/resultados/shap_metricas.json
- figuras/fig_shap_importancia_conceitos.pdf/png
- figuras/fig_shap_beeswarm.pdf/png
- figuras/fig_shap_ram.pdf/png
- figuras/fig_shap_storage.pdf/png
- figuras/fig_shap_front_mp.pdf/png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold
from statsmodels.nonparametric.smoothers_lowess import lowess

from ajustar_modelo import (
    N_SPLITS,
    SEED,
    design_rf,
    load_modelo,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dados" / "resultados"
FIG = ROOT / "figuras"


def conceito(nome: str) -> str:
    if nome.startswith("company_group_"):
        return "Marca"
    if nome.startswith("processor_tier_"):
        return "Faixa do processador"

    mapa = {
        "log_ram": "RAM",
        "ram_dual": "RAM informada como faixa",
        "storage_gb": "Armazenamento",
        "storage_missing": (
            "Armazenamento não reportado"
        ),
        "log_front_mp": "Câmera frontal",
        "is_fold": "Dobrável",
    }
    return mapa.get(nome, nome)


def salvar_dependencia(
    x: np.ndarray,
    y: np.ndarray,
    xlabel: str,
    nome: str,
) -> None:
    ordem = np.argsort(x)
    suav = lowess(
        y[ordem],
        x[ordem],
        frac=0.35,
        return_sorted=True,
    )

    fig, ax = plt.subplots(
        figsize=(6.8, 4.0)
    )
    ax.scatter(
        x,
        y,
        s=12,
        alpha=0.35,
    )
    ax.plot(
        suav[:, 0],
        suav[:, 1],
        linewidth=1.5,
    )
    ax.axhline(
        0,
        linewidth=0.8,
    )
    ax.set_xlabel(xlabel)
    ax.set_ylabel(
        "contribuição SHAP out-of-fold (US$)"
    )
    fig.tight_layout()

    fig.savefig(
        FIG / f"{nome}.pdf",
        bbox_inches="tight",
    )
    fig.savefig(
        FIG / f"{nome}.png",
        dpi=300,
        bbox_inches="tight",
    )
    plt.close(fig)


def main() -> None:
    OUT.mkdir(
        parents=True,
        exist_ok=True,
    )
    FIG.mkdir(
        parents=True,
        exist_ok=True,
    )

    df = load_modelo()
    X = design_rf(df)
    y = df["price_usd"].to_numpy()
    groups = df["cluster"].to_numpy()

    cv = GroupKFold(
        n_splits=N_SPLITS,
        shuffle=True,
        random_state=SEED,
    )

    shap_oof = np.full(
        (len(df), X.shape[1]),
        np.nan,
        dtype=float,
    )
    base_oof = np.full(
        len(df),
        np.nan,
        dtype=float,
    )
    pred_oof = np.full(
        len(df),
        np.nan,
        dtype=float,
    )
    fold_oof = np.full(
        len(df),
        -1,
        dtype=int,
    )

    folds = []

    for fold, (tr, te) in enumerate(
        cv.split(
            X,
            y,
            groups=groups,
        ),
        start=1,
    ):
        gtr = set(groups[tr])
        gte = set(groups[te])
        if gtr.intersection(gte):
            raise RuntimeError(
                f"vazamento de grupo no fold {fold}"
            )

        rf = RandomForestRegressor(
            n_estimators=500,
            random_state=SEED,
            n_jobs=1,
        )
        rf.fit(
            X.iloc[tr],
            y[tr],
        )

        pred_oof[te] = rf.predict(
            X.iloc[te]
        )
        fold_oof[te] = fold

        explainer = shap.TreeExplainer(rf)
        exp = explainer(
            X.iloc[te],
            check_additivity=False,
        )

        vals = np.asarray(
            exp.values,
            dtype=float,
        )
        if vals.ndim != 2:
            raise RuntimeError(
                "SHAP retornou dimensão inesperada."
            )

        shap_oof[te, :] = vals

        b = np.asarray(exp.base_values)
        if b.ndim == 0:
            base_oof[te] = float(b)
        else:
            base_oof[te] = b.reshape(-1)

        rmse_fold = float(
            np.sqrt(
                np.mean(
                    (
                        y[te]
                        - pred_oof[te]
                    )
                    ** 2
                )
            )
        )
        folds.append(
            {
                "fold": fold,
                "n_test": int(len(te)),
                "groups_test": int(
                    len(gte)
                ),
                "rmse_usd": rmse_fold,
            }
        )

    if (
        np.isnan(shap_oof).any()
        or np.isnan(pred_oof).any()
        or (fold_oof < 1).any()
    ):
        raise RuntimeError(
            "Há observações sem resultado out-of-fold."
        )

    rmse = float(
        np.sqrt(
            np.mean(
                (y - pred_oof) ** 2
            )
        )
    )
    mae = float(
        np.mean(
            np.abs(y - pred_oof)
        )
    )

    feature_imp = pd.DataFrame(
        {
            "variavel": X.columns,
            "mean_abs_shap_usd": np.mean(
                np.abs(shap_oof),
                axis=0,
            ),
        }
    ).sort_values(
        "mean_abs_shap_usd",
        ascending=False,
    )
    feature_imp.to_csv(
        OUT
        / "shap_importancia_features.csv",
        index=False,
    )

    grupos: dict[str, list[int]] = {}
    for j, nome in enumerate(X.columns):
        grupos.setdefault(
            conceito(nome),
            [],
        ).append(j)

    rows = []
    for nome, idxs in grupos.items():
        agregado = shap_oof[
            :,
            idxs,
        ].sum(axis=1)
        rows.append(
            {
                "conceito": nome,
                "mean_abs_shap_usd": float(
                    np.mean(
                        np.abs(agregado)
                    )
                ),
            }
        )

    concept_imp = pd.DataFrame(
        rows
    ).sort_values(
        "mean_abs_shap_usd",
        ascending=False,
    )
    concept_imp.to_csv(
        OUT
        / "shap_importancia_conceitos.csv",
        index=False,
    )

    oof = pd.DataFrame(
        {
            "row": np.arange(len(df)),
            "fold": fold_oof,
            "cluster": groups,
            "price_usd": y,
            "pred_rf_oof": pred_oof,
            "base_value": base_oof,
        }
    )
    for j, nome in enumerate(X.columns):
        oof[
            f"shap__{nome}"
        ] = shap_oof[:, j]

    oof.to_csv(
        OUT / "shap_oof.csv",
        index=False,
    )

    metrics = {
        "cv": "GroupKFold",
        "agrupamento": (
            "company_name | model_base"
        ),
        "n_splits": N_SPLITS,
        "n_groups": int(
            pd.Series(groups).nunique()
        ),
        "rmse_oof_usd": rmse,
        "mae_oof_usd": mae,
        "folds": folds,
        "top_conceitos": (
            concept_imp.head(5)
            .to_dict(orient="records")
        ),
    }
    (
        OUT / "shap_metricas.json"
    ).write_text(
        json.dumps(
            metrics,
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    p = concept_imp.sort_values(
        "mean_abs_shap_usd",
        ascending=True,
    )
    fig, ax = plt.subplots(
        figsize=(7.2, 4.2)
    )
    ax.barh(
        p["conceito"],
        p["mean_abs_shap_usd"],
    )
    ax.set_xlabel(
        "média de |SHAP| na predição (US$)"
    )
    ax.set_title(
        "Random Forest: importância preditiva out-of-fold"
    )
    fig.tight_layout()
    fig.savefig(
        FIG
        / "fig_shap_importancia_conceitos.pdf",
        bbox_inches="tight",
    )
    fig.savefig(
        FIG
        / "fig_shap_importancia_conceitos.png",
        dpi=300,
        bbox_inches="tight",
    )
    plt.close(fig)

    # O beeswarm do SHAP espalha os pontos com jitter aleatorio. Sem fixar a
    # semente, cada execucao gera um PNG diferente, e a figura deixa de ser
    # reproduzivel byte a byte junto com o resto do pipeline.
    np.random.seed(SEED)
    exp_all = shap.Explanation(
        values=shap_oof,
        base_values=base_oof,
        data=X.to_numpy(),
        feature_names=list(X.columns),
    )
    shap.plots.beeswarm(
        exp_all,
        max_display=15,
        show=False,
    )
    plt.tight_layout()
    plt.savefig(
        FIG / "fig_shap_beeswarm.pdf",
        bbox_inches="tight",
    )
    plt.savefig(
        FIG / "fig_shap_beeswarm.png",
        dpi=300,
        bbox_inches="tight",
    )
    plt.close()

    j_ram = list(X.columns).index(
        "log_ram"
    )
    salvar_dependencia(
        np.exp(
            X["log_ram"].to_numpy()
        ),
        shap_oof[:, j_ram],
        "RAM (GB)",
        "fig_shap_ram",
    )

    j_storage = list(X.columns).index(
        "storage_gb"
    )
    salvar_dependencia(
        X["storage_gb"].to_numpy(),
        shap_oof[:, j_storage],
        "Armazenamento (GB)",
        "fig_shap_storage",
    )

    j_front = list(X.columns).index(
        "log_front_mp"
    )
    salvar_dependencia(
        np.exp(
            X["log_front_mp"].to_numpy()
        ),
        shap_oof[:, j_front],
        "Câmera frontal (MP)",
        "fig_shap_front_mp",
    )

    print(
        "OK — SHAP out-of-fold gravado."
    )
    print(
        f"  RMSE OOF RF = US$ {rmse:.1f}"
    )
    print(
        concept_imp.head(8).to_string(
            index=False
        )
    )


if __name__ == "__main__":
    main()
