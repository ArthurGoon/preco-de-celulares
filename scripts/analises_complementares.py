"""Testes de robustez do modelo principal.

Gera em dados/resultados/:
- sensibilidade_premio.csv: o prêmio de cada marca em outras versões da análise;
- conferencia_precos.csv: preços da planilha contra preços publicados pelos fabricantes e pela imprensa;
- sensibilidade_ram_dual.csv e sensibilidade_storage_complete_case.csv;
- forma_funcional.csv: outras formas para RAM, armazenamento e câmera, por BIC e por erro fora da amostra;
- efeito_camera_spline.csv: a curva da câmera frontal;
- metricas_complementares.json: o resumo de tudo.

Uso:
    python scripts/analises_complementares.py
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
from patsy import build_design_matrices, dmatrix
from sklearn.model_selection import GroupKFold

AUX = ROOT / "dados" / "auxiliares"

FLAGSHIP = "C(processor_tier, Treatment('intermediario'))[T.flagship]"
SEM_RAM = FORMULA.replace(" + log_ram + ram_dual", "")
SEM_CAMERA = FORMULA.replace(" + bs(front_mp, df=4, degree=3)", "")
SEM_FAIXA = FORMULA.replace(" + C(processor_tier, Treatment('intermediario'))", "")
SEM_DOBRAVEL = FORMULA.replace(" + is_fold", "")
SEM_RAM_DUAL = FORMULA.replace(" + ram_dual", "")
SEM_ARMAZENAMENTO_AUSENTE = FORMULA.replace(" + storage_missing", "")


def ajustar(df: pd.DataFrame, formula: str = FORMULA):
    return fit_ols_cluster(df, formula)[0]


def carregar() -> pd.DataFrame:
    """Base do modelo com ano, nome e formato, conferindo se as duas tabelas estão na mesma ordem."""
    df, extra = load_modelo(), load_tratados()
    iguais = (
        np.allclose(extra["price_usd"], df["price_usd"])
        and (extra["company_name"] == df["company_name"]).all()
        and (extra["model_base"] == df["model_base"]).all()
    )
    if not iguais:
        raise SystemExit("As tabelas processadas estão em ordens diferentes. Rode scripts/preprocessar.py.")
    for coluna in ("year", "model_name", "form_factor", "processor_family"):
        df[coluna] = extra[coluna].to_numpy()
    return df


def conferir_precos(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Compara uma amostra de preços da planilha com os preços publicados no lançamento."""
    c = pd.read_csv(AUX / "conferencia_precos.csv")
    c = c.merge(df[["company_name", "model_name", "price_usd"]], how="left",
                left_on=["marca", "aparelho"], right_on=["company_name", "model_name"], validate="one_to_many")
    c = c.rename(columns={"price_usd": "preco_planilha_usd"})
    if c["preco_planilha_usd"].isna().any() or c.duplicated(["marca", "aparelho"]).any():
        raise SystemExit("Há aparelho na conferência que não aparece uma única vez na planilha.")
    c["diferenca_pct"] = 100 * (c["preco_planilha_usd"] / c["preco_publicado_usd"] - 1)
    diferente = (c["preco_planilha_usd"] - c["preco_publicado_usd"]).abs() > 1.01
    c["confere"] = ~diferente
    erro = c.loc[diferente, "diferenca_pct"].abs()
    resumo = {
        "conferidos": len(c),
        "iguais": int((~diferente).sum()),
        "diferenca_mediana_dos_diferentes_pct": float(erro.median()),
        "maior_diferenca_pct": float(erro.max()),
    }
    colunas = ["marca", "aparelho", "preco_planilha_usd", "preco_publicado_usd", "diferenca_pct", "confere", "fonte"]
    return c[colunas], resumo


def com_precos_publicados(df: pd.DataFrame, conferencia: pd.DataFrame) -> pd.DataFrame:
    publicado = conferencia.set_index(["marca", "aparelho"])["preco_publicado_usd"].to_dict()
    d = df.copy()
    d["price_usd"] = [
        publicado.get((marca, nome), preco) for marca, nome, preco in zip(d["company_name"], d["model_name"], d["price_usd"])
    ]
    d["log_price"] = np.log(d["price_usd"])
    return d


def em_dolares_de_2025(df: pd.DataFrame) -> pd.DataFrame:
    cpi = pd.read_csv(AUX / "cpi_us_annual.csv").set_index("year")["cpi_u"]
    d = df.copy()
    d["log_price"] = np.log(d["price_usd"] * cpi[2025] / d["year"].map(cpi))
    if d["log_price"].isna().any():
        raise SystemExit("Há ano de lançamento sem CPI.")
    return d


def sensibilidade_premio(df: pd.DataFrame, conferencia: pd.DataFrame) -> pd.DataFrame:
    """Refaz o prêmio da marca mudando uma decisão da análise por vez."""
    celular = df[df["form_factor"] == "phone"]
    analises = {
        "principal": (df, FORMULA),
        "sem a RAM na ficha": (df, SEM_RAM),
        "sem a câmera frontal na ficha": (df, SEM_CAMERA),
        "comparando só lançamentos do mesmo ano": (df, FORMULA + " + C(year)"),
        "em dólares de 2025": (em_dolares_de_2025(df), FORMULA),
        "com os preços publicados conferidos": (com_precos_publicados(df, conferencia), FORMULA),
        "só celulares comuns": (celular, SEM_DOBRAVEL),
        "só celulares comuns de 2020 em diante": (celular[celular["year"] >= 2020], SEM_DOBRAVEL),
        "só processador topo de linha": (df[df["processor_tier"] == "flagship"], SEM_FAIXA),
        "uma versão por modelo": (df.drop_duplicates("cluster"), FORMULA),
    }
    linhas = []
    for nome, (dados, formula) in analises.items():
        m = ajustar(dados, formula)
        premio = premio_marca(dados, m).set_index("marca")["premio_pct"]
        linhas.append({
            "analise": nome,
            "versoes": len(dados),
            "topo_de_linha_pct": pct(m.params[FLAGSHIP]) if FLAGSHIP in m.params else np.nan,
            "dobrar_ram_pct": 100 * (2 ** m.params["log_ram"] - 1) if "log_ram" in m.params else np.nan,
            **premio,
        })
    return pd.DataFrame(linhas)


def chip_pela_numeracao_do_fabricante(df: pd.DataFrame) -> dict:
    """Só aparelhos com Snapdragon, em que a faixa é o primeiro número do nome dado pela Qualcomm."""
    d = df[df["processor_family"] == "Snapdragon"]
    m = ajustar(d)
    lo, hi = m.conf_int().loc[FLAGSHIP]
    return {"versoes": len(d), "topo_pct": pct(m.params[FLAGSHIP]), "ic95_lo": pct(lo), "ic95_hi": pct(hi)}


def armazenamento_no_mesmo_aparelho(df: pd.DataFrame) -> dict:
    """Compara versões do mesmo modelo, em que quase tudo é igual menos o armazenamento e, às vezes, a RAM."""
    d = df[df["storage_missing"] == 0].copy()
    d = d[d.groupby("cluster")["storage_gb"].transform("nunique") > 1]
    colunas = ["log_price", "storage_gb", "log_ram"]
    dentro = d[colunas] - d.groupby("cluster")[colunas].transform("mean")
    m = smf.ols("log_price ~ 0 + storage_gb + log_ram", data=dentro).fit(
        cov_type="cluster", cov_kwds={"groups": d["cluster"]})
    return {
        "modelos": int(d["cluster"].nunique()),
        "mais_128gb_pct": 100 * math.expm1(128 * m.params["storage_gb"]),
        "dobrar_ram_pct": 100 * (2 ** m.params["log_ram"] - 1),
    }


def sensibilidade_ram_dual(df: pd.DataFrame) -> pd.DataFrame:
    """As duas linhas com RAM "8GB / 12GB" lidas como 8, 10 e 12 GB."""
    linhas = []
    for ram in (8.0, 10.0, 12.0):
        d = df.copy()
        d.loc[d["ram_dual"].eq(1), "log_ram"] = math.log(ram)
        m = ajustar(d, SEM_RAM_DUAL)
        linhas.append({
            "ram_assumida_gb": ram, "r2_adj": m.rsquared_adj, "topo_de_linha_pct": pct(m.params[FLAGSHIP]),
            "dobravel_pct": pct(m.params["is_fold"]), "dobrar_ram_pct": 100 * (2 ** m.params["log_ram"] - 1),
        })
    return pd.DataFrame(linhas)


def sensibilidade_armazenamento_informado(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Só as linhas em que o nome do aparelho traz o armazenamento."""
    d = df[df["storage_missing"].eq(0)]
    m = ajustar(d, SEM_ARMAZENAMENTO_AUSENTE)
    efeitos = {
        "topo_de_linha": (FLAGSHIP, 1.0), "dobrar_ram": ("log_ram", math.log(2)),
        "mais_128gb": ("storage_gb", 128.0), "dobravel": ("is_fold", 1.0),
    }
    tabela = pd.DataFrame(
        [{"efeito": nome, "pct": 100 * math.expm1(m.params[t] * k), "p": m.pvalues[t]} for nome, (t, k) in efeitos.items()]
    )
    return tabela, {"versoes": int(m.nobs), "modelos": int(d["cluster"].nunique()), "r2_adj": float(m.rsquared_adj)}


def comparar_formas(df: pd.DataFrame) -> pd.DataFrame:
    """Compara a especificação principal com alternativas, por BIC e por erro em modelos não vistos."""
    ram, arm, camera = "log_ram", "storage_gb", "bs(front_mp, df=4, degree=3)"
    formas = {
        "principal": FORMULA,
        "câmera em log": FORMULA.replace(camera, "log_front_mp"),
        "câmera linear": FORMULA.replace(camera, "front_mp"),
        "RAM linear": FORMULA.replace(ram, "ram_gb"),
        "RAM em spline": FORMULA.replace(ram, "bs(ram_gb, df=4, degree=3, lower_bound=1, upper_bound=16)"),
        "armazenamento em log": FORMULA.replace(arm, "np.log1p(storage_gb)", 1),
        "armazenamento em spline": FORMULA.replace(arm, "bs(storage_gb, df=4, degree=3, lower_bound=0, upper_bound=2048)", 1),
    }
    folds = list(GroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED).split(df, groups=df["cluster"]))
    linhas = []
    for nome, formula in formas.items():
        m = smf.ols(formula, data=df).fit()
        previsto = np.empty(len(df))
        for tr, te in folds:
            previsto[te] = smf.ols(formula, data=df.iloc[tr]).fit().predict(df.iloc[te])
        linhas.append({
            "forma": nome, "k": int(m.df_model) + 1, "r2_adj": m.rsquared_adj, "bic": m.bic,
            "rmse_log_fora_da_amostra": float(np.sqrt(np.mean((df["log_price"] - previsto) ** 2))),
        })
    out = pd.DataFrame(linhas)
    out["bic_menos_principal"] = out["bic"] - out.loc[0, "bic"]
    return out.sort_values("bic").reset_index(drop=True)


def camera_spline(df: pd.DataFrame) -> pd.DataFrame:
    """Curva da câmera frontal em relação a 16 MP, com o resto da ficha igual."""
    m = ajustar(df)
    termos = [t for t in m.params.index if t.startswith("bs(front_mp")]
    mp = np.append(np.linspace(df["front_mp"].min(), df["front_mp"].max(), 150), 16.0)
    base = dmatrix("bs(front_mp, df=4, degree=3) - 1", df)
    X = np.asarray(build_design_matrices([base.design_info], {"front_mp": mp})[0])
    dif = X[:-1] - X[-1]
    efeito = dif @ m.params[termos].to_numpy()
    erro = np.sqrt(np.einsum("ij,jk,ik->i", dif, m.cov_params().loc[termos, termos].to_numpy(), dif))
    return pd.DataFrame({
        "front_mp": mp[:-1], "efeito_vs_16mp_pct": 100 * np.expm1(efeito),
        "ic95_lo": 100 * np.expm1(efeito - 1.96 * erro), "ic95_hi": 100 * np.expm1(efeito + 1.96 * erro),
    })


def main() -> None:
    df = carregar()
    conferencia, resumo_precos = conferir_precos(df)
    premio = sensibilidade_premio(df, conferencia)
    ram = sensibilidade_ram_dual(df)
    armazenamento, resumo_armazenamento = sensibilidade_armazenamento_informado(df)
    formas = comparar_formas(df)
    tabelas = {
        "conferencia_precos": conferencia, "sensibilidade_premio": premio, "sensibilidade_ram_dual": ram,
        "sensibilidade_storage_complete_case": armazenamento, "forma_funcional": formas,
        "efeito_camera_spline": camera_spline(df),
    }
    for nome, tabela in tabelas.items():
        tabela.to_csv(OUT / f"{nome}.csv", index=False)

    metricas = {
        "conferencia_precos": resumo_precos,
        "chip_so_snapdragon": chip_pela_numeracao_do_fabricante(df),
        "armazenamento_no_mesmo_aparelho": armazenamento_no_mesmo_aparelho(df),
        "armazenamento_informado": resumo_armazenamento,
    }
    (OUT / "metricas_complementares.json").write_text(
        json.dumps(metricas, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("OK: análises complementares gravadas.")
    print(json.dumps(metricas, indent=1, ensure_ascii=False))
    print(premio.set_index("analise").T.round(1).to_string())
    print(formas.round(3).to_string(index=False))
    print(ram.round(1).to_string(index=False))
    print(armazenamento.round(3).to_string(index=False))
    print(conferencia.loc[~conferencia["confere"]].drop(columns="fonte").round(1).to_string(index=False))


if __name__ == "__main__":
    main()
