"""Gera docs/dados.json, usado pelo painel (docs/index.html).

Tudo sai do modelo principal. O preço sugerido pela ficha técnica é o que o modelo estima para um
aparelho igual em uma marca média. Assim, a média das diferenças de uma marca é o prêmio dela.

Uso:
    python scripts/gerar_painel.py
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from ajustar_modelo import (
    FORMULA,
    N_SPLITS,
    OUT,
    ROOT,
    SEED,
    fit_ols_cluster,
    load_modelo,
    load_tratados,
    pct,
    premio_marca,
)
from sklearn.model_selection import GroupKFold

FAIXAS = ["entrada", "intermediario", "intermediario_alto", "flagship"]
FORMATOS = ["phone", "tablet", "foldable"]
COLUNAS = ["nome", "marca", "modelo", "ano", "preco", "sugerido", "faixa", "ram", "armazenamento", "formato", "camera"]


def faixa(nome: str) -> str:
    return f"C(processor_tier, Treatment('intermediario'))[T.{nome}]"


def sugerido_pela_ficha(df: pd.DataFrame, m, premio: pd.DataFrame) -> pd.Series:
    """Preço ajustado sem o prêmio da marca do próprio aparelho."""
    log_premio = np.log1p(premio.set_index("marca")["premio_pct"] / 100)
    return np.exp(m.fittedvalues - df["company_group"].map(log_premio))


def erros_fora_da_amostra(df: pd.DataFrame) -> np.ndarray:
    """Erro em log de cada versão, medido em modelos que o ajuste não viu."""
    erro = np.empty(len(df))
    cv = GroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    for treino, teste in cv.split(df, groups=df["cluster"]):
        m = smf.ols(FORMULA, data=df.iloc[treino]).fit()
        erro[teste] = df["log_price"].iloc[teste] - m.predict(df.iloc[teste])
    return erro


def folga(df: pd.DataFrame) -> dict:
    """Faixa em que caem 8 de cada 10 erros."""
    erro = erros_fora_da_amostra(df)
    dobravel = df["is_fold"].eq(1)
    return {
        "comum": np.quantile(erro[~dobravel], [0.1, 0.9]).tolist(),
        "dobravel": np.quantile(erro[dobravel], [0.1, 0.9]).tolist(),
    }


def calculadora(df: pd.DataFrame, m, premio: pd.DataFrame) -> dict:
    """Parcelas do modelo em log. O ponto de partida é uma marca média, com processador intermediário,
    8 GB de RAM, 128 GB, câmera frontal de 16 MP, sem dobrar."""
    base = {"company_group": "Oppo", "processor_tier": "intermediario", "log_ram": math.log(8), "ram_dual": 0,
            "storage_gb": 128.0, "storage_missing": 0, "front_mp": 16.0, "is_fold": 0}

    def log_preco(**muda) -> float:
        return float(m.predict(pd.DataFrame([{**base, **muda}])).iloc[0])

    log_premio = np.log1p(premio.set_index("marca")["premio_pct"] / 100)
    zero = log_preco()
    return {
        "base": zero - float(log_premio["Oppo"]),
        "marca": {marca: float(v) for marca, v in log_premio.sort_index().items()},
        "faixa": {f: log_preco(processor_tier=f) - zero for f in FAIXAS},
        "camera": {f"{c:g}": log_preco(front_mp=float(c)) - zero for c in sorted(df["front_mp"].unique())},
        "log_ram": float(m.params["log_ram"]),
        "armazenamento_gb": float(m.params["storage_gb"]),
        "sem_armazenamento": float(m.params["storage_missing"]),
        "dobravel": float(m.params["is_fold"]),
        "folga": folga(df),
    }


def caracteristicas(m) -> list[dict]:
    """Diferença de preço ligada a cada característica, com IC de 95%."""
    itens = [
        ("Processador topo de linha", "contra intermediário", faixa("flagship"), 1.0),
        ("Dobrável", "contra comum", "is_fold", 1.0),
        ("Dobro de RAM", "8 GB contra 4 GB, por exemplo", "log_ram", math.log(2)),
        ("Processador intermediário alto", "contra intermediário", faixa("intermediario_alto"), 1.0),
        ("Mais 128 GB", "de armazenamento", "storage_gb", 128.0),
        ("Processador de entrada", "contra intermediário", faixa("entrada"), 1.0),
    ]
    ic = m.conf_int()
    return [
        {"nome": nome, "detalhe": detalhe, "pct": pct(m.params[t] * k), "lo": pct(ic.loc[t, 0] * k), "hi": pct(ic.loc[t, 1] * k)}
        for nome, detalhe, t, k in itens
    ]


def main() -> None:
    df, extra = load_modelo(), load_tratados()
    if not np.allclose(df["price_usd"], extra["price_usd"]):
        raise SystemExit("As tabelas processadas estão em ordens diferentes. Rode scripts/preprocessar.py.")
    m = fit_ols_cluster(df)[0]
    premio = premio_marca(df, m)
    sugerido = sugerido_pela_ficha(df, m, premio)
    marcas = sorted(df["company_group"].unique())
    modelos = pd.factorize(df["cluster"])[0].tolist()
    aparelhos = [
        [t.model_name, marcas.index(t.company_group), modelo, int(t.year), round(t.price_usd), round(s, 1),
         FAIXAS.index(t.processor_tier), None if t.ram_dual else t.ram_gb,
         None if t.storage_missing else int(t.storage_gb), FORMATOS.index(t.form_factor), t.front_mp]
        for t, modelo, s in zip(extra.itertuples(), modelos, sugerido)
    ]
    metricas = json.loads((OUT / "metricas_modelo.json").read_text(encoding="utf-8"))
    saida = {
        "colunas": COLUNAS,
        "marcas": marcas,
        "aparelhos": aparelhos,
        "modelos": int(df["cluster"].nunique()),
        "explica": metricas["explicacao_fora_da_amostra"],
        "premio": {
            t.marca: {"pct": t.premio_pct, "lo": t.ic95_lo, "hi": t.ic95_hi, "modelos": t.modelos}
            for t in premio.itertuples()
        },
        "caracteristicas": caracteristicas(m),
        "calculadora": calculadora(df, m, premio),
    }
    destino = ROOT / "docs" / "dados.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"OK: {len(aparelhos)} versões em {destino.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
