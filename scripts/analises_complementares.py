#!/usr/bin/env python3
"""Análises complementares de robustez do modelo final.

O modelo final usa spline cúbica (4 graus de liberdade) para a câmera frontal.
Gera:
- Benjamini-Hochberg para as 16 comparações de marca;
- sensibilidade a dólares constantes de 2025;
- sensibilidade das duas linhas "8GB / 12GB";
- complete cases de armazenamento;
- comparação de formas funcionais por BIC;
- curva parcial da spline da câmera frontal.

Uso:
    python scripts/analises_complementares.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from patsy import bs  # noqa: F401
from statsmodels.stats.multitest import multipletests

from ajustar_modelo import FORMULA, load_modelo, pct

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "dados" / "processados"
OUT = ROOT / "dados" / "resultados"
AUX = ROOT / "dados" / "auxiliares"
FIG = ROOT / "figuras"

FORMULA_SEM_RAM_DUAL = FORMULA.replace(" + ram_dual", "")
FORMULA_SEM_STORAGE_MISSING = FORMULA.replace(" + storage_missing", "")

BASE = (
    "log_price ~ "
    "C(company_group, Treatment('Oppo'))"
    " + C(processor_tier, Treatment('intermediario'))"
    " + ram_dual + storage_missing + is_fold"
)


def fit_cluster(df: pd.DataFrame, formula: str):
    return smf.ols(formula, data=df).fit(
        cov_type="cluster",
        cov_kwds={"groups": df["cluster"]},
    )


def tabela_fdr(df: pd.DataFrame) -> pd.DataFrame:
    m = fit_cluster(df, FORMULA)
    termos = [t for t in m.params.index if "company_group" in t]
    nomes = [t.split("[T.", 1)[1].rstrip("]") for t in termos]
    pvals = np.array([float(m.pvalues[t]) for t in termos])

    rejeita, p_fdr, _, _ = multipletests(
        pvals,
        alpha=0.05,
        method="fdr_bh",
    )

    out = pd.DataFrame(
        {
            "marca": nomes,
            "coef_log": [float(m.params[t]) for t in termos],
            "efeito_pct": [pct(float(m.params[t])) for t in termos],
            "p_nominal": pvals,
            "p_fdr_bh": p_fdr,
            "significativo_fdr_5pct": rejeita,
        }
    )
    return out.sort_values("p_nominal").reset_index(drop=True)


def adicionar_ano(df: pd.DataFrame) -> pd.DataFrame:
    """Acopla ano com validação forte da ordem do pipeline atual.

    O pré-processamento grava os dois CSVs na mesma ordem. Para não aceitar
    silenciosamente uma reordenação, conferimos simultaneamente preço, marca
    e model_base antes de copiar o ano.
    """
    tratados = pd.read_csv(PROC / "celulares_tratados.csv")
    if len(tratados) != len(df):
        raise RuntimeError("Bancos tratado e de modelagem têm tamanhos diferentes.")

    checks = [
        np.allclose(tratados["price_usd"].to_numpy(), df["price_usd"].to_numpy()),
        np.array_equal(
            tratados["company_name"].astype(str).to_numpy(),
            df["company_name"].astype(str).to_numpy(),
        ),
        np.array_equal(
            tratados["model_base"].astype(str).to_numpy(),
            df["model_base"].astype(str).to_numpy(),
        ),
    ]
    if not all(checks):
        raise RuntimeError(
            "A ordem das linhas mudou entre celulares_tratados.csv e "
            "celulares_modelo.csv. Reexecute scripts/preprocessar.py."
        )

    d = df.copy()
    d["year"] = tratados["year"].astype(int).to_numpy()
    return d


def sensibilidade_inflacao(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    d = adicionar_ano(df)

    cpi = pd.read_csv(AUX / "cpi_us_annual.csv")
    d = d.merge(
        cpi,
        on="year",
        how="left",
        validate="many_to_one",
    )

    if d["cpi_u"].isna().any():
        anos = sorted(d.loc[d["cpi_u"].isna(), "year"].unique())
        raise RuntimeError(f"CPI ausente para {anos}")

    base_year = 2025
    cpi_base = float(
        cpi.loc[cpi["year"] == base_year, "cpi_u"].iloc[0]
    )

    d["price_usd_2025"] = d["price_usd"] * cpi_base / d["cpi_u"]
    d["log_price_2025"] = np.log(d["price_usd_2025"])

    m_nom = fit_cluster(d, FORMULA)
    formula_real = FORMULA.replace("log_price", "log_price_2025", 1)
    m_real = fit_cluster(d, formula_real)

    linhas = []
    for termo in m_nom.params.index:
        if termo == "Intercept":
            continue
        nominal = pct(float(m_nom.params[termo]))
        real = pct(float(m_real.params[termo]))
        linhas.append(
            {
                "termo": termo,
                "coef_nominal": float(m_nom.params[termo]),
                "efeito_nominal_pct": nominal,
                "p_nominal": float(m_nom.pvalues[termo]),
                "coef_real_2025": float(m_real.params[termo]),
                "efeito_real_2025_pct": real,
                "p_real_2025": float(m_real.pvalues[termo]),
                "delta_efeito_pp": real - nominal,
            }
        )

    out = pd.DataFrame(linhas)
    flag = (
        "C(processor_tier, Treatment('intermediario'))"
        "[T.flagship]"
    )
    resumo = {
        "base_year": base_year,
        "cpi_base": cpi_base,
        "r2_adj_nominal": float(m_nom.rsquared_adj),
        "r2_adj_real_2025": float(m_real.rsquared_adj),
        "flagship_nominal_pct": pct(float(m_nom.params[flag])),
        "flagship_real_2025_pct": pct(float(m_real.params[flag])),
        "fold_nominal_pct": pct(float(m_nom.params["is_fold"])),
        "fold_real_2025_pct": pct(float(m_real.params["is_fold"])),
        "ram_elast_nominal": float(m_nom.params["log_ram"]),
        "ram_elast_real_2025": float(m_real.params["log_ram"]),
    }
    return out, resumo


def sensibilidade_ram_dual(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    flag = (
        "C(processor_tier, Treatment('intermediario'))"
        "[T.flagship]"
    )
    linhas = []

    for ram_assumida in (8.0, 10.0, 12.0):
        d = df.copy()
        mask = d["ram_dual"].eq(1)
        d.loc[mask, "ram_gb"] = ram_assumida
        d.loc[mask, "log_ram"] = np.log(ram_assumida)

        m = fit_cluster(d, FORMULA_SEM_RAM_DUAL)

        linhas.append(
            {
                "ram_assumida_dual_gb": ram_assumida,
                "r2_adj": float(m.rsquared_adj),
                "bic": float(m.bic),
                "flagship_pct": pct(float(m.params[flag])),
                "fold_pct": pct(float(m.params["is_fold"])),
                "ram_elast": float(m.params["log_ram"]),
                "storage_128_pct": 100
                * (
                    math.exp(float(m.params["storage_gb"]) * 128)
                    - 1
                ),
            }
        )

    out = pd.DataFrame(linhas)
    resumo = {
        "flagship_min": float(out["flagship_pct"].min()),
        "flagship_max": float(out["flagship_pct"].max()),
        "fold_min": float(out["fold_pct"].min()),
        "fold_max": float(out["fold_pct"].max()),
        "ram_elast_min": float(out["ram_elast"].min()),
        "ram_elast_max": float(out["ram_elast"].max()),
    }
    return out, resumo


def sensibilidade_storage_complete_case(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    d = df.loc[df["storage_missing"].eq(0)].copy()
    m = fit_cluster(d, FORMULA_SEM_STORAGE_MISSING)
    flag = (
        "C(processor_tier, Treatment('intermediario'))"
        "[T.flagship]"
    )

    rows = []
    for termo in [flag, "log_ram", "storage_gb", "is_fold"]:
        b = float(m.params[termo])
        mult = 1.0
        leitura = termo
        if termo == "log_ram":
            mult = math.log(2)
            leitura = "dobrar_ram"
        elif termo == "storage_gb":
            mult = 128
            leitura = "storage_128gb"

        rows.append(
            {
                "termo": termo,
                "leitura": leitura,
                "coef": b,
                "efeito_pct": 100 * (math.exp(b * mult) - 1),
                "p": float(m.pvalues[termo]),
            }
        )

    out = pd.DataFrame(rows)
    resumo = {
        "n": int(m.nobs),
        "n_clusters": int(d["cluster"].nunique()),
        "r2_adj": float(m.rsquared_adj),
        "flagship_pct": pct(float(m.params[flag])),
        "fold_pct": pct(float(m.params["is_fold"])),
        "ram_elast": float(m.params["log_ram"]),
    }
    return out, resumo


def comparar_formas(df: pd.DataFrame) -> pd.DataFrame:
    """Compara a especificação final com alternativas plausíveis.

    A spline de 4 gl foi escolhida porque, na revisão, reduziu o BIC em
    ~18 pontos contra log(front_mp) sem custo preditivo material em GroupKFold.
    Aqui ela continua sendo comparada a formas vizinhas.
    """
    specs = {
        "principal: log RAM + storage linear + spline frontal df=4": FORMULA,
        "log RAM + storage linear + log frontal": (
            BASE + " + log_ram + storage_gb + log_front_mp"
        ),
        "log RAM + storage linear + frontal linear": (
            BASE + " + log_ram + storage_gb + front_mp"
        ),
        "RAM linear + storage linear + spline frontal df=4": (
            BASE
            + " + ram_gb + storage_gb"
            " + bs(front_mp, df=4, degree=3)"
        ),
        "spline RAM + storage linear + spline frontal df=4": (
            BASE
            + " + bs(ram_gb, df=4, degree=3)"
            " + storage_gb"
            " + bs(front_mp, df=4, degree=3)"
        ),
        "log RAM + log1p storage + spline frontal df=4": (
            BASE
            + " + log_ram + np.log1p(storage_gb)"
            " + bs(front_mp, df=4, degree=3)"
        ),
        "log RAM + spline storage + spline frontal df=4": (
            BASE
            + " + log_ram"
            " + bs(storage_gb, df=4, degree=3)"
            " + bs(front_mp, df=4, degree=3)"
        ),
    }

    rows = []
    for nome, formula in specs.items():
        m = smf.ols(formula, data=df).fit()
        rows.append(
            {
                "especificacao": nome,
                "k": int(m.df_model) + 1,
                "r2_adj": float(m.rsquared_adj),
                "aic": float(m.aic),
                "bic": float(m.bic),
            }
        )

    out = pd.DataFrame(rows)
    ref = float(
        out.loc[
            out["especificacao"].str.startswith("principal:"),
            "bic",
        ].iloc[0]
    )
    out["delta_bic_vs_principal"] = out["bic"] - ref
    return out.sort_values("bic").reset_index(drop=True)


def camera_spline(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Curva parcial da câmera frontal, relativa a 16 MP."""
    m = smf.ols(FORMULA, data=df).fit()

    mp = np.linspace(float(df["front_mp"].min()), float(df["front_mp"].max()), 150)
    grid = pd.DataFrame(
        {
            "company_group": "Oppo",
            "processor_tier": "intermediario",
            "ram_gb": 8.0,
            "log_ram": math.log(8.0),
            "ram_dual": 0,
            "storage_gb": 128.0,
            "storage_missing": 0,
            "front_mp": mp,
            "log_front_mp": np.log(mp),
            "is_fold": 0,
        }
    )
    pred = np.asarray(m.predict(grid), dtype=float)

    ref = grid.iloc[[int(np.argmin(np.abs(mp - 16.0)))]].copy()
    ref["front_mp"] = 16.0
    ref["log_front_mp"] = math.log(16.0)
    ref_log = float(np.asarray(m.predict(ref))[0])

    out = pd.DataFrame(
        {
            "front_mp": mp,
            "efeito_vs_16mp_pct": 100 * (np.exp(pred - ref_log) - 1),
        }
    )

    pontos = {}
    for valor in (8, 12, 16, 24, 32, 48, 60):
        r = ref.copy()
        r["front_mp"] = float(valor)
        r["log_front_mp"] = math.log(float(valor))
        pl = float(np.asarray(m.predict(r))[0])
        pontos[str(valor)] = 100 * (math.exp(pl - ref_log) - 1)

    return out, {"referencia_mp": 16, "efeitos_pct": pontos}


def figura_forma_funcional(tab: pd.DataFrame) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    p = tab.sort_values("delta_bic_vs_principal", ascending=True).copy()
    y = np.arange(len(p))
    fig, ax = plt.subplots(figsize=(8.4, 5.0))
    ax.barh(y, p["delta_bic_vs_principal"])
    ax.set_yticks(y)
    ax.set_yticklabels(p["especificacao"])
    ax.axvline(0, linewidth=0.8)
    ax.set_xlabel("ΔBIC em relação ao modelo principal")
    ax.set_title("Sensibilidade à forma funcional")
    fig.tight_layout()
    fig.savefig(FIG / "fig_forma_funcional.pdf", bbox_inches="tight")
    fig.savefig(FIG / "fig_forma_funcional.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def figura_camera_spline(tab: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(7.0, 4.0))
    ax.plot(tab["front_mp"], tab["efeito_vs_16mp_pct"], linewidth=1.6)
    ax.axhline(0, linewidth=0.8)
    ax.axvline(16, linewidth=0.8, linestyle="--")
    ax.set_xlabel("Câmera frontal (MP)")
    ax.set_ylabel("diferença prevista vs. 16 MP (%)")
    ax.set_title("Relação não linear da câmera frontal no modelo principal")
    fig.tight_layout()
    fig.savefig(FIG / "fig_camera_spline.pdf", bbox_inches="tight")
    fig.savefig(FIG / "fig_camera_spline.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    df = load_modelo()

    fdr = tabela_fdr(df)
    inflacao, inflacao_resumo = sensibilidade_inflacao(df)
    ram, ram_resumo = sensibilidade_ram_dual(df)
    storage, storage_resumo = sensibilidade_storage_complete_case(df)
    forma = comparar_formas(df)
    cam, cam_resumo = camera_spline(df)

    fdr.to_csv(OUT / "marcas_fdr.csv", index=False)
    inflacao.to_csv(OUT / "coefs_inflacao_2025.csv", index=False)
    ram.to_csv(OUT / "sensibilidade_ram_dual.csv", index=False)
    storage.to_csv(
        OUT / "sensibilidade_storage_complete_case.csv",
        index=False,
    )
    forma.to_csv(OUT / "forma_funcional.csv", index=False)
    cam.to_csv(OUT / "efeito_camera_spline.csv", index=False)

    figura_forma_funcional(forma)
    figura_camera_spline(cam)

    fdr_sig = fdr.loc[
        fdr["significativo_fdr_5pct"],
        "marca",
    ].tolist()

    def pfdr(marca: str) -> float:
        return float(
            fdr.loc[fdr["marca"] == marca, "p_fdr_bh"].iloc[0]
        )

    log_alt = forma.loc[
        forma["especificacao"] == "log RAM + storage linear + log frontal"
    ].iloc[0]
    principal = forma.loc[
        forma["especificacao"].str.startswith("principal:")
    ].iloc[0]

    metrics = {
        "fdr_marcas": {
            "metodo": "Benjamini-Hochberg",
            "alpha": 0.05,
            "significativas": fdr_sig,
            "p_fdr_poco": pfdr("POCO"),
            "p_fdr_xiaomi": pfdr("Xiaomi"),
        },
        "inflacao": inflacao_resumo,
        "ram_dual": ram_resumo,
        "storage_complete_case": storage_resumo,
        "camera_spline": cam_resumo,
        "forma_funcional": {
            "melhor_especificacao": str(forma.iloc[0]["especificacao"]),
            "bic_melhor": float(forma.iloc[0]["bic"]),
            "bic_principal": float(principal["bic"]),
            "bic_log_frontal": float(log_alt["bic"]),
            "delta_bic_log_menos_principal": float(
                log_alt["bic"] - principal["bic"]
            ),
        },
    }

    (OUT / "metricas_complementares.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("OK — análises complementares gravadas.")
    print("  FDR 5%:", ", ".join(fdr_sig))
    print(
        "  inflação: flagship "
        f"{inflacao_resumo['flagship_nominal_pct']:.1f}% -> "
        f"{inflacao_resumo['flagship_real_2025_pct']:.1f}%"
    )
    print(
        "  RAM dual 8/10/12 GB: flagship "
        f"{ram_resumo['flagship_min']:.1f}% a "
        f"{ram_resumo['flagship_max']:.1f}%"
    )
    print(f"  complete case storage: n={storage_resumo['n']}")
    print(
        "  forma frontal: ΔBIC(log - spline principal) = "
        f"{metrics['forma_funcional']['delta_bic_log_menos_principal']:.2f}"
    )


if __name__ == "__main__":
    main()
