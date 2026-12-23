"""O que a Random Forest usa para prever o preço, medido com valores SHAP.

Cada aparelho é explicado por uma floresta que não viu nenhuma versão do mesmo modelo.
SHAP mostra a contribuição para a previsão, não efeito causal.

Gera em dados/resultados/: shap_oof.csv, shap_importancia_conceitos.csv e shap_metricas.json.
Gera em figuras/: 08_shap_importancia.png e 09_shap_por_aparelho.png.

Uso:
    python scripts/explicar_rf.py
"""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from ajustar_modelo import N_SPLITS, OUT, ROOT, SEED, design_rf, load_modelo
from joblib import Parallel, delayed
from matplotlib.colors import LinearSegmentedColormap
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold

FIG = ROOT / "figuras"
TINTA, LEVE, LINHA, VERDE, LARANJA = "#1f2421", "#5d645f", "#dfe1db", "#0f8f84", "#d9622b"

CONCEITOS = {
    "log_ram": "RAM",
    "ram_dual": "RAM informada como faixa",
    "storage_gb": "Armazenamento",
    "storage_missing": "Armazenamento não informado",
    "log_front_mp": "Câmera frontal",
    "is_fold": "Dobrável",
}
FAIXAS = {
    "entrada": "de entrada", "intermediario": "intermediário",
    "intermediario_alto": "intermediário alto", "flagship": "topo de linha",
}


def conceito(coluna: str) -> str:
    if coluna.startswith("company_group_"):
        return "Marca"
    if coluna.startswith("processor_tier_"):
        return "Faixa do processador"
    return CONCEITOS[coluna]


def rotulo(coluna: str) -> str:
    if coluna.startswith("company_group_"):
        return "Marca: " + coluna.removeprefix("company_group_")
    if coluna.startswith("processor_tier_"):
        return "Processador " + FAIXAS[coluna.removeprefix("processor_tier_")]
    return CONCEITOS[coluna]


def explicar_fold(X: pd.DataFrame, y: np.ndarray, tr: np.ndarray, te: np.ndarray):
    rf = RandomForestRegressor(n_estimators=500, random_state=SEED, n_jobs=1).fit(X.iloc[tr], y[tr])
    explicacao = shap.TreeExplainer(rf)(X.iloc[te], check_additivity=False)
    previsto = rf.predict(X.iloc[te])
    soma = explicacao.base_values.reshape(-1) + explicacao.values.sum(axis=1)
    if np.abs(soma - previsto).max() > 0.01:
        raise RuntimeError("Os valores SHAP não somam a previsão da floresta.")
    return te, previsto, explicacao.base_values.reshape(-1), explicacao.values


def figura_conceitos(tabela: pd.DataFrame) -> None:
    t = tabela[tabela["mean_abs_shap_usd"] >= 1].iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    ax.barh(t["conceito"], t["mean_abs_shap_usd"], color=VERDE, height=0.62)
    for i, v in enumerate(t["mean_abs_shap_usd"]):
        ax.text(v + 4, i, f"US$ {v:.0f}", va="center", color=TINTA)
    ax.set_xlim(0, t["mean_abs_shap_usd"].max() * 1.15)
    ax.set_xlabel("Quanto a característica move a previsão, em média")
    ax.set_title("A faixa do processador é o que mais move a previsão", loc="left", fontweight="bold")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=LINHA)
    fig.savefig(FIG / "08_shap_importancia.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def figura_aparelhos(X: pd.DataFrame, valores: np.ndarray, base: np.ndarray) -> None:
    np.random.seed(SEED)  # o espalhamento dos pontos é sorteado
    mapa = LinearSegmentedColormap.from_list("painel", [VERDE, "#c9ccc5", LARANJA])
    explicacao = shap.Explanation(
        values=valores, base_values=base, data=X.to_numpy(), feature_names=[rotulo(c) for c in X.columns])
    shap.plots.beeswarm(explicacao, max_display=12, show=False, color=mapa, group_remaining_features=False)
    ax = plt.gca()
    ax.set_xlabel("Contribuição para a previsão (US$)")
    ax.set_title("Cada ponto é um aparelho", loc="left", fontweight="bold")
    barra = plt.gcf().axes[-1]
    barra.set_ylabel("Valor da característica", labelpad=-10)
    barra.set_yticklabels(["baixo", "alto"])
    plt.savefig(FIG / "09_shap_por_aparelho.png", dpi=200, bbox_inches="tight")
    plt.close()


def main() -> None:
    FIG.mkdir(exist_ok=True)
    plt.rcParams.update({
        "font.family": ["Lato", "DejaVu Sans"], "font.size": 11, "axes.labelcolor": LEVE, "text.color": TINTA,
        "xtick.color": LEVE, "ytick.color": TINTA, "axes.edgecolor": LINHA,
    })
    df = load_modelo()
    X, y = design_rf(df), df["price_usd"].to_numpy()
    cv = GroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    partes = Parallel(n_jobs=2)(
        delayed(explicar_fold)(X, y, tr, te) for tr, te in cv.split(X, y, groups=df["cluster"]))

    fold = np.zeros(len(df), dtype=int)
    previsto, base = np.empty(len(df)), np.empty(len(df))
    valores = np.empty(X.shape)
    for k, (te, p, b, v) in enumerate(partes, start=1):
        fold[te], previsto[te], base[te], valores[te] = k, p, b, v
    if (fold == 0).any():
        raise RuntimeError("Há aparelhos sem previsão fora da amostra.")

    conceitos = np.array([conceito(c) for c in X.columns])
    importancia = pd.DataFrame([
        {"conceito": c, "mean_abs_shap_usd": np.abs(valores[:, conceitos == c].sum(axis=1)).mean()}
        for c in dict.fromkeys(conceitos)
    ]).sort_values("mean_abs_shap_usd", ascending=False)
    importancia.to_csv(OUT / "shap_importancia_conceitos.csv", index=False)

    saida = pd.DataFrame({"fold": fold, "modelo": df["cluster"], "price_usd": y, "previsto_usd": previsto, "base_usd": base})
    saida = pd.concat([saida, pd.DataFrame(valores, columns=[f"shap__{c}" for c in X.columns])], axis=1)
    saida.round(2).to_csv(OUT / "shap_oof.csv", index=False)

    erro = np.abs(y - previsto)
    metricas = {
        "validacao": "GroupKFold por modelo", "n_splits": N_SPLITS, "modelos": int(df["cluster"].nunique()),
        "rmse_usd": float(np.sqrt(np.mean(erro**2))), "mae_usd": float(erro.mean()),
        "erro_mediano_pct": float(np.median(erro / y) * 100),
    }
    (OUT / "shap_metricas.json").write_text(json.dumps(metricas, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    figura_conceitos(importancia)
    figura_aparelhos(X, valores, base)
    print(json.dumps(metricas, ensure_ascii=False))
    print(importancia.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
