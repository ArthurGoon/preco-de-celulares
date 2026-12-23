#!/usr/bin/env python3
"""Gera docs/dados.json, usado pelo painel interativo (docs/index.html).

Para cada aparelho, grava o preço observado e o preço previsto só pelo hardware, sem usar a marca.
A previsão é feita fora da amostra, com a mesma validação agrupada por modelo do restante do projeto.
Também grava os coeficientes do modelo principal para a calculadora de preço.

Uso:
    python scripts/gerar_painel.py
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.model_selection import GroupKFold

from ajustar_modelo import FORMULA, N_SPLITS, ROOT, SEED, load_modelo, load_tratados

FORMULA_HARDWARE = FORMULA.replace("C(company_group, Treatment('Oppo')) + ", "")
FAIXAS = ["entrada", "intermediario", "intermediario_alto", "flagship"]
FORMATOS = ["phone", "tablet", "foldable"]


def previsto_pelo_hardware(df: pd.DataFrame) -> np.ndarray:
    previsto = np.full(len(df), np.nan)
    cv = GroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    for treino, teste in cv.split(df, groups=df["cluster"]):
        modelo = smf.ols(FORMULA_HARDWARE, data=df.iloc[treino]).fit()
        previsto[teste] = np.exp(modelo.predict(df.iloc[teste]))
    return previsto


def calculadora(df: pd.DataFrame) -> dict:
    """Efeitos do modelo principal. A câmera entra como tabela, porque no modelo ela é uma spline."""
    modelo = smf.ols(FORMULA, data=df).fit()
    base = {"company_group": "Oppo", "processor_tier": "intermediario", "log_ram": np.log(8), "ram_dual": 0,
            "storage_gb": 128.0, "storage_missing": 0, "front_mp": 16.0, "is_fold": 0}

    def log_preco(**muda) -> float:
        return float(modelo.predict(pd.DataFrame([{**base, **muda}])).iloc[0])

    zero = log_preco()
    marcas = sorted(df["company_group"].unique())
    cameras = [int(v) for v in df["front_mp"].value_counts().loc[lambda n: n >= 10].index if float(v).is_integer()]
    folga = np.quantile(modelo.resid, [0.1, 0.9])
    return {
        "base": zero,
        "marca": {m: log_preco(company_group=m) - zero for m in marcas},
        "faixa": {f: log_preco(processor_tier=f) - zero for f in FAIXAS},
        "camera": {str(c): log_preco(front_mp=float(c)) - zero for c in sorted(cameras)},
        "log_ram": float(modelo.params["log_ram"]),
        "armazenamento_gb": float(modelo.params["storage_gb"]),
        "dobravel": float(modelo.params["is_fold"]),
        "folga": [float(v) for v in folga],
    }


def main() -> None:
    df, extra = load_modelo(), load_tratados()
    if not np.allclose(df["price_usd"], extra["price_usd"]):
        raise SystemExit("as duas tabelas processadas não estão na mesma ordem")
    previsto = previsto_pelo_hardware(df)
    marcas = sorted(df["company_group"].unique())
    aparelhos = [
        [t.model_name, marcas.index(t.company_group), int(t.year), int(t.price_usd), round(p),
         FAIXAS.index(t.processor_tier), None if t.ram_dual else t.ram_gb,
         None if t.storage_missing else int(t.storage_gb), FORMATOS.index(t.form_factor)]
        for t, p in zip(extra.itertuples(), previsto)
    ]
    saida = {
        "colunas": ["nome", "marca", "ano", "preco", "previsto", "faixa", "ram", "armazenamento", "formato"],
        "marcas": marcas, "aparelhos": aparelhos, "calculadora": calculadora(df),
    }
    destino = ROOT / "docs" / "dados.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    razao = df["price_usd"] / previsto
    r2 = 1 - np.var(np.log(razao)) / np.var(df["log_price"])
    print(f"{len(aparelhos)} aparelhos em {destino.relative_to(ROOT)}; R² fora da amostra só com hardware: {r2:.2f}")
    print((razao.groupby(df["company_group"]).median() - 1).mul(100).round(0).sort_values().to_string())


if __name__ == "__main__":
    main()
