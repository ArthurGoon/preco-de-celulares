#!/usr/bin/env python3
"""Regenera figuras dependentes da especificação final revisada.

O script R continua responsável pelas figuras exploratórias e por marca.
Este arquivo sobrescreve as figuras que dependem diretamente da forma
funcional do modelo:
- fig04_forest_hardware
- fig06_cenario_ceteris_paribus
- fig09_robustez_formatos
- fig11_importancia_rf
"""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from patsy import bs  # noqa: F401
import statsmodels.formula.api as smf

from ajustar_modelo import FORMULA, load_modelo

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "dados" / "resultados"
FIG = ROOT / "figuras"


def salvar(fig, nome: str, nota: str | None = None) -> None:
    """Grava a figura em PDF e PNG.

    `nota` é a linha de rodapé da figura. Ela é escrita em coordenadas de
    figura, e não de eixos, porque `ax.text` com y negativo fica por baixo do
    rótulo do eixo x: com `bbox_inches="tight"` os dois se sobrepõem. Aqui a
    faixa inferior é reservada antes de posicionar o texto.
    """
    if nota is None:
        fig.tight_layout()
    else:
        fig.tight_layout(rect=(0, 0.085, 1, 1))
        fig.text(0.01, 0.012, nota, fontsize=9)
    fig.savefig(FIG / f"{nome}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{nome}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def pct(b: float, mult: float = 1.0) -> float:
    return 100 * (math.exp(b * mult) - 1)


def figura_hardware() -> None:
    cf = pd.read_csv(RES / "coefs_modelo_final.csv")

    mapa = [
        (
            "Chip de entrada",
            r"processor_tier.*entrada",
            1.0,
        ),
        (
            "Chip intermediário alto",
            r"processor_tier.*intermediario_alto",
            1.0,
        ),
        (
            "Chip flagship",
            r"processor_tier.*flagship",
            1.0,
        ),
        ("Dobrável", r"^is_fold$", 1.0),
        ("RAM (dobrar)", r"^log_ram$", math.log(2)),
        ("Armazenamento (+128 GB)", r"^storage_gb$", 128.0),
        (
            "Armazenamento não reportado",
            r"^storage_missing$",
            1.0,
        ),
        ("RAM informada como faixa", r"^ram_dual$", 1.0),
    ]

    rows = []
    for rot, padrao, mult in mapa:
        r = cf.loc[
            cf["termo"].str.contains(padrao, regex=True)
        ].iloc[0]
        rows.append(
            {
                "rotulo": rot,
                "pct": pct(float(r["coef_log"]), mult),
                "lo": pct(float(r["ic95_lo"]), mult),
                "hi": pct(float(r["ic95_hi"]), mult),
            }
        )

    d = pd.DataFrame(rows).sort_values("pct")
    y = np.arange(len(d))

    fig, ax = plt.subplots(figsize=(7.4, 4.5))
    ax.hlines(y, d["lo"], d["hi"], linewidth=1.2)
    ax.scatter(d["pct"], y, s=36)
    ax.axvline(0, linewidth=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels(d["rotulo"])
    ax.set_xlabel("associação percentual no preço, com IC de 95%")
    ax.set_title("Hardware e formato no modelo principal")
    salvar(
        fig,
        "fig04_forest_hardware",
        nota=(
            "A câmera frontal é modelada por spline e aparece separadamente "
            "no apêndice."
        ),
    )


def referencia() -> dict:
    return {
        "company_group": "Oppo",
        "processor_tier": "intermediario",
        "ram_gb": 8.0,
        "log_ram": math.log(8.0),
        "ram_dual": 0,
        "storage_gb": 128.0,
        "storage_missing": 0,
        "front_mp": 16.0,
        "log_front_mp": math.log(16.0),
        "is_fold": 0,
    }


def figura_cenario() -> None:
    df = load_modelo()
    m = smf.ols(FORMULA, data=df).fit()

    base = referencia()
    tiers = ["entrada", "intermediario", "intermediario_alto", "flagship"]
    nomes_t = ["Entrada", "Intermediário", "Intermediário alto", "Flagship"]

    dt = pd.DataFrame([{**base, "processor_tier": x} for x in tiers])
    pred_t = np.exp(np.asarray(m.predict(dt), dtype=float))

    fold = pd.DataFrame(
        [{**base, "processor_tier": "flagship", "is_fold": 1}]
    )
    pred_fold = float(np.exp(np.asarray(m.predict(fold), dtype=float))[0])

    marcas = ["Infinix", "Realme", "Xiaomi", "Oppo", "Samsung", "Apple", "Sony"]
    dm = pd.DataFrame([{**base, "company_group": x} for x in marcas])
    pred_m = np.exp(np.asarray(m.predict(dm), dtype=float))

    labels = nomes_t + ["Flagship + dobrável"] + marcas
    vals = list(pred_t) + [pred_fold] + list(pred_m)
    grupos = (
        ["faixa"] * len(nomes_t)
        + ["faixa"]
        + ["marca"] * len(marcas)
    )
    pd.DataFrame(
        {"grupo": grupos, "cenario": labels, "preco_previsto": vals}
    ).to_csv(RES / "cenarios_modelo.csv", index=False)
    y = np.arange(len(labels))

    fig, ax = plt.subplots(figsize=(7.4, 4.8))
    ax.barh(y, vals)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("preço previsto de lançamento (US$)")
    ax.set_title("Aparelho-tipo: hardware e marca, ceteris paribus")
    ax.axhline(4.5, linewidth=0.8)
    salvar(fig, "fig06_cenario_ceteris_paribus")


def figura_robustez() -> None:
    rb = pd.read_csv(RES / "robustez_formatos.csv").copy()
    rb = rb.iloc[::-1].reset_index(drop=True)
    y = np.arange(len(rb))

    fig, ax = plt.subplots(figsize=(7.3, 4.2))
    ax.hlines(
        y,
        rb["flagship_lo"],
        rb["flagship_hi"],
        linewidth=1.2,
    )
    ax.scatter(rb["flagship_pct"], y, s=34)
    ax.axvspan(
        rb["flagship_pct"].min(),
        rb["flagship_pct"].max(),
        alpha=0.12,
    )
    ax.set_yticks(y)
    ax.set_yticklabels(rb["especificacao"])
    ax.set_xlabel("associação do chip flagship no preço (%)")
    ax.set_title("Robustez do coeficiente flagship")
    salvar(
        fig,
        "fig09_robustez_formatos",
        nota=(
            "Faixa observada: "
            f"{rb['flagship_pct'].min():.1f}% a "
            f"{rb['flagship_pct'].max():.1f}%.".replace(".", ",")
        ),
    )


def figura_importancia() -> None:
    imp = pd.read_csv(RES / "importancia_rf.csv").copy()
    coluna = (
        "importancia_rmse_oof"
        if "importancia_rmse_oof" in imp.columns
        else "importancia"
    )
    imp = (
        imp.sort_values(coluna, ascending=False)
        .head(10)
        .sort_values(coluna, ascending=True)
    )

    nomes = (
        imp["variavel"]
        .str.replace("processor_tier_", "faixa: ", regex=False)
        .str.replace("company_group_", "marca: ", regex=False)
        .str.replace("log_front_mp", "câmera frontal", regex=False)
        .str.replace("log_ram", "RAM (log)", regex=False)
        .str.replace("storage_gb", "armazenamento (GB)", regex=False)
        .str.replace(
            "storage_missing",
            "armazenamento ausente",
            regex=False,
        )
        .str.replace("is_fold", "dobrável", regex=False)
        .str.replace("ram_dual", "RAM em faixa", regex=False)
    )

    fig, ax = plt.subplots(figsize=(7.3, 4.6))
    ax.barh(nomes, imp[coluna])
    ax.set_xlabel(
        "aumento do RMSE ao permutar a variável no fold de teste"
    )
    ax.set_title("Random Forest: importância de permutação out-of-fold")
    salvar(fig, "fig11_importancia_rf")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    figura_hardware()
    figura_cenario()
    figura_robustez()
    figura_importancia()
    print(
        "OK — figuras revisadas: fig04, fig06, fig09 e fig11."
    )


if __name__ == "__main__":
    main()
