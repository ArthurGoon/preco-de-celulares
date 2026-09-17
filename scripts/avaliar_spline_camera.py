#!/usr/bin/env python3
"""Compara o modelo principal com uma spline para a câmera frontal.

Não altera o modelo principal nem sobrescreve resultados existentes.
Gera:
    dados/resultados/comparacao_spline_camera.csv
    dados/resultados/comparacao_spline_camera.json

Critérios comparados:
- BIC e R² ajustado na amostra completa;
- RMSE por GroupKFold com os mesmos grupos do projeto;
- estabilidade dos coeficientes centrais:
  flagship, RAM, armazenamento, dobrável e marcas.

Uso:
    python scripts/avaliar_spline_camera.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from patsy import bs  # noqa: F401
from sklearn.model_selection import GroupKFold

from ajustar_modelo import (
    FORMULA,
    N_SPLITS,
    SEED,
    load_modelo,
    pct,
    smearing_factor,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dados" / "resultados"

FORMULA_SPLINE = (
    "log_price ~ C(company_group, Treatment('Oppo'))"
    " + C(processor_tier, Treatment('intermediario'))"
    " + log_ram + ram_dual + storage_gb + storage_missing"
    " + bs(front_mp, df=4, degree=3)"
    " + is_fold"
)


def rmse_groupkfold(df: pd.DataFrame, formula: str) -> dict:
    cv = GroupKFold(
        n_splits=N_SPLITS,
        shuffle=True,
        random_state=SEED,
    )
    groups = df["cluster"].to_numpy()
    folds = []

    for fold, (tr, te) in enumerate(
        cv.split(df, groups=groups),
        start=1,
    ):
        dtr = df.iloc[tr]
        dte = df.iloc[te]

        if set(dtr["cluster"]).intersection(set(dte["cluster"])):
            raise RuntimeError(f"vazamento de grupo no fold {fold}")

        m = smf.ols(formula, data=dtr).fit()

        smear = smearing_factor(
            dtr["log_price"].to_numpy(),
            m.fittedvalues.to_numpy(),
        )

        pred = np.exp(m.predict(dte).to_numpy()) * smear
        y = dte["price_usd"].to_numpy()

        folds.append(
            float(np.sqrt(np.mean((y - pred) ** 2)))
        )

    arr = np.asarray(folds)
    return {
        "rmse_mean": float(arr.mean()),
        "rmse_sd": float(arr.std(ddof=1)),
        "folds": folds,
    }


def fit_cluster(df: pd.DataFrame, formula: str):
    return smf.ols(formula, data=df).fit(
        cov_type="cluster",
        cov_kwds={"groups": df["cluster"]},
    )


def termo_flagship(index) -> str:
    return next(
        t for t in index
        if "processor_tier" in t and "[T.flagship]" in t
    )


def resumo_coeficientes(m_principal, m_spline) -> pd.DataFrame:
    termos = {
        "flagship": termo_flagship(m_principal.params.index),
        "log_ram": "log_ram",
        "storage_gb": "storage_gb",
        "is_fold": "is_fold",
    }

    for termo in m_principal.params.index:
        if "company_group" in termo:
            marca = termo.split("[T.", 1)[1].rstrip("]")
            termos[f"marca_{marca}"] = termo

    rows = []
    for nome, termo in termos.items():
        bp = float(m_principal.params[termo])
        bspl = float(m_spline.params[termo])

        rows.append(
            {
                "termo": nome,
                "coef_principal": bp,
                "coef_spline": bspl,
                "efeito_principal_pct": pct(bp),
                "efeito_spline_pct": pct(bspl),
                "delta_efeito_pp": pct(bspl) - pct(bp),
                "p_principal": float(m_principal.pvalues[termo]),
                "p_spline": float(m_spline.pvalues[termo]),
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    df = load_modelo()

    principal_plain = smf.ols(FORMULA, data=df).fit()
    spline_plain = smf.ols(FORMULA_SPLINE, data=df).fit()

    principal_cluster = fit_cluster(df, FORMULA)
    spline_cluster = fit_cluster(df, FORMULA_SPLINE)

    cv_principal = rmse_groupkfold(df, FORMULA)
    cv_spline = rmse_groupkfold(df, FORMULA_SPLINE)

    coefs = resumo_coeficientes(
        principal_cluster,
        spline_cluster,
    )
    coefs.to_csv(
        OUT / "comparacao_spline_camera.csv",
        index=False,
    )

    delta_bic = float(spline_plain.bic - principal_plain.bic)
    delta_rmse = float(
        cv_spline["rmse_mean"] - cv_principal["rmse_mean"]
    )
    delta_rmse_pct = float(
        100 * delta_rmse / cv_principal["rmse_mean"]
    )

    chave = termo_flagship(principal_cluster.params.index)
    flag_principal = pct(float(principal_cluster.params[chave]))
    flag_spline = pct(float(spline_cluster.params[chave]))

    ram_principal = float(principal_cluster.params["log_ram"])
    ram_spline = float(spline_cluster.params["log_ram"])

    fold_principal = pct(float(principal_cluster.params["is_fold"]))
    fold_spline = pct(float(spline_cluster.params["is_fold"]))

    resumo = {
        "principal": {
            "formula": FORMULA,
            "k": int(principal_plain.df_model) + 1,
            "r2_adj": float(principal_plain.rsquared_adj),
            "aic": float(principal_plain.aic),
            "bic": float(principal_plain.bic),
            "cv_groupkfold": cv_principal,
            "flagship_pct": flag_principal,
            "ram_elast": ram_principal,
            "fold_pct": fold_principal,
        },
        "spline_camera": {
            "formula": FORMULA_SPLINE,
            "k": int(spline_plain.df_model) + 1,
            "r2_adj": float(spline_plain.rsquared_adj),
            "aic": float(spline_plain.aic),
            "bic": float(spline_plain.bic),
            "cv_groupkfold": cv_spline,
            "flagship_pct": flag_spline,
            "ram_elast": ram_spline,
            "fold_pct": fold_spline,
        },
        "comparacao": {
            "delta_bic_spline_menos_principal": delta_bic,
            "delta_rmse_spline_menos_principal": delta_rmse,
            "delta_rmse_pct": delta_rmse_pct,
            "delta_flagship_pp": flag_spline - flag_principal,
            "delta_ram_elast": ram_spline - ram_principal,
            "delta_fold_pp": fold_spline - fold_principal,
        },
    }

    (
        OUT / "comparacao_spline_camera.json"
    ).write_text(
        json.dumps(resumo, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("=" * 68)
    print("COMPARAÇÃO — CÂMERA FRONTAL")
    print("=" * 68)
    print(
        f"BIC principal: {principal_plain.bic:.2f}\n"
        f"BIC spline:    {spline_plain.bic:.2f}\n"
        f"Delta BIC (spline - principal): {delta_bic:.2f}"
    )
    print()
    print(
        f"CV GroupKFold principal: "
        f"US$ {cv_principal['rmse_mean']:.2f} "
        f"(sd {cv_principal['rmse_sd']:.2f})"
    )
    print(
        f"CV GroupKFold spline:    "
        f"US$ {cv_spline['rmse_mean']:.2f} "
        f"(sd {cv_spline['rmse_sd']:.2f})"
    )
    print(
        f"Delta RMSE: {delta_rmse:+.2f} USD "
        f"({delta_rmse_pct:+.2f}%)"
    )
    print()
    print(
        f"Flagship: {flag_principal:.1f}% -> {flag_spline:.1f}%"
    )
    print(
        f"RAM elasticidade: "
        f"{ram_principal:.3f} -> {ram_spline:.3f}"
    )
    print(
        f"Dobrável: {fold_principal:.1f}% -> {fold_spline:.1f}%"
    )
    print()
    print("Arquivos:")
    print("  dados/resultados/comparacao_spline_camera.csv")
    print("  dados/resultados/comparacao_spline_camera.json")


if __name__ == "__main__":
    main()
