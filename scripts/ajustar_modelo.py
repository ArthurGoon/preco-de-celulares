#!/usr/bin/env python3
"""Ajusta o modelo principal e grava coeficientes e diagnósticos.

Modelo principal:
  log(preço) ~ marca (ref. Oppo)
             + faixa do SoC (ref. intermediário)
             + log_ram + ram_dual
             + storage_gb + storage_missing
             + spline cúbica(front_mp, 4 gl) + is_fold

Inferência:
- OLS com erros-padrão clusterizados por company_name | model_base.
- HC3 como sensibilidade.
- 915 observações e 666 grupos no banco atual.

Validação:
- GroupKFold com o mesmo agrupamento usado na inferência.
- SKUs do mesmo modelo comercial nunca aparecem simultaneamente em treino e teste.
- A retransformação do OLS/RLM usa smearing estimado somente no treino de cada fold.

Uso:
    python scripts/ajustar_modelo.py
"""
from __future__ import annotations

import json
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from patsy import bs  # noqa: F401
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.model_selection import GroupKFold
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor

warnings.filterwarnings("ignore", category=FutureWarning)

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "dados" / "processados"
OUT = ROOT / "dados" / "resultados"

FORMULA = (
    "log_price ~ C(company_group, Treatment('Oppo'))"
    " + C(processor_tier, Treatment('intermediario'))"
    " + log_ram + ram_dual + storage_gb + storage_missing"
    " + bs(front_mp, df=4, degree=3) + is_fold"
)

FORMULA_CHEIA = (
    FORMULA
    + " + is_tablet + year_c + back_mp_main + back_n"
)

SEED = 42
N_SPLITS = 5


def pct(b: float) -> float:
    return 100.0 * (math.exp(b) - 1.0)


def load_modelo() -> pd.DataFrame:
    df = pd.read_csv(PROC / "celulares_modelo.csv")
    df["ram_gb"] = df["ram_gb"].fillna(10.0)
    df["storage_gb"] = df["storage_gb"].fillna(0.0)
    df["cluster"] = (
        df["company_name"].astype(str) + " | " + df["model_base"].astype(str)
    )
    df["processor_tier"] = pd.Categorical(
        df["processor_tier"],
        categories=["entrada", "intermediario", "intermediario_alto", "flagship"],
        ordered=True,
    )
    if len(df) != 915:
        raise SystemExit(f"esperado n=915, obtido {len(df)}")
    cols = ["log_price", "log_ram", "storage_gb", "front_mp"]
    if df[cols].isna().any().any():
        raise SystemExit("NA inesperado nas contínuas do modelo")
    return df


def load_tratados() -> pd.DataFrame:
    """Carrega as colunas extras usadas nas especificações de robustez."""
    t = pd.read_csv(PROC / "celulares_tratados.csv")
    t["ram_gb"] = t["ram_gb"].fillna(10.0)
    t["storage_gb"] = t["storage_gb"].fillna(0.0)
    t["log_ram"] = np.log(t["ram_gb"])
    t["log_front_mp"] = np.log(t["front_mp"])
    t["cluster"] = (
        t["company_name"].astype(str) + " | " + t["model_base"].astype(str)
    )
    t["processor_tier"] = pd.Categorical(
        t["processor_tier"],
        categories=["entrada", "intermediario", "intermediario_alto", "flagship"],
        ordered=True,
    )
    return t


def fit_ols_cluster(df: pd.DataFrame, formula: str = FORMULA):
    m = smf.ols(formula, data=df).fit(
        cov_type="cluster",
        cov_kwds={"groups": df["cluster"]},
    )
    m_hc3 = smf.ols(formula, data=df).fit(cov_type="HC3")
    return m, m_hc3


def usd_from_log(loghat: np.ndarray) -> np.ndarray:
    return np.exp(loghat)


def smearing_factor(y_log: np.ndarray, fitted_log: np.ndarray) -> float:
    """Estimador de Duan calculado exclusivamente na amostra fornecida."""
    return float(np.mean(np.exp(y_log - fitted_log)))


def fit_metrics(df: pd.DataFrame, m) -> dict:
    yhat_log = m.fittedvalues.to_numpy()
    y_usd = df["price_usd"].to_numpy()
    yhat_usd = usd_from_log(yhat_log)
    resid = df["log_price"].to_numpy() - yhat_log
    return {
        "n": int(m.nobs),
        "k": int(m.df_model) + 1,
        "n_clusters": int(df["cluster"].nunique()),
        "r2": float(m.rsquared),
        "r2_adj": float(m.rsquared_adj),
        "aic": float(m.aic),
        "bic": float(m.bic),
        "rmse_log": float(np.sqrt(np.mean(resid**2))),
        "mae_log": float(np.mean(np.abs(resid))),
        "rmse_usd": float(np.sqrt(np.mean((y_usd - yhat_usd) ** 2))),
        "mae_usd": float(np.mean(np.abs(y_usd - yhat_usd))),
        "mape": float(np.mean(np.abs(y_usd - yhat_usd) / y_usd) * 100),
        "yhat_usd_min": float(yhat_usd.min()),
        "n_neg_pred": int((yhat_usd < 0).sum()),
        "resid_skew": float(stats.skew(resid)),
        "shapiro_p": float(stats.shapiro(resid).pvalue),
    }


def design_rf(df: pd.DataFrame) -> pd.DataFrame:
    """Mesmas regressoras do OLS, em matriz numérica para a floresta."""
    cols = [
        "company_group",
        "processor_tier",
        "log_ram",
        "ram_dual",
        "storage_gb",
        "storage_missing",
        "log_front_mp",
        "is_fold",
    ]
    return pd.get_dummies(
        df[cols],
        columns=["company_group", "processor_tier"],
        dtype=float,
    )


def comparacao_modelos(df: pd.DataFrame, n_splits: int = N_SPLITS) -> dict:
    """Compara famílias nas mesmas divisões GroupKFold.

    O smearing do OLS e do RLM é estimado no treino de cada fold e aplicado
    apenas às previsões do respectivo teste.
    """
    cv = GroupKFold(
        n_splits=n_splits,
        shuffle=True,
        random_state=SEED,
    )
    groups = df["cluster"].to_numpy()
    f_nivel = FORMULA.replace("log_price", "price_usd")
    X = design_rf(df)

    nomes = [
        "ols_log",
        "ols_nivel",
        "glm_gamma",
        "rlm_huber",
        "random_forest",
    ]
    folds: dict[str, list[float]] = {k: [] for k in nomes}
    tamanhos = []

    for fold, (tr, te) in enumerate(
        cv.split(df, groups=groups),
        start=1,
    ):
        dtr = df.iloc[tr]
        dte = df.iloc[te]
        y_test = dte["price_usd"].to_numpy()

        if set(dtr["cluster"]).intersection(set(dte["cluster"])):
            raise RuntimeError(f"vazamento de grupo detectado no fold {fold}")

        m_ols = smf.ols(FORMULA, data=dtr).fit()
        smear_ols = smearing_factor(
            dtr["log_price"].to_numpy(),
            m_ols.fittedvalues.to_numpy(),
        )

        m_nivel = smf.ols(f_nivel, data=dtr).fit()

        m_gamma = smf.glm(
            f_nivel,
            data=dtr,
            family=sm.families.Gamma(sm.families.links.Log()),
        ).fit()

        m_rlm = sm.RLM.from_formula(
            FORMULA,
            data=dtr,
            M=sm.robust.norms.HuberT(),
        ).fit()
        smear_rlm = smearing_factor(
            dtr["log_price"].to_numpy(),
            m_rlm.fittedvalues.to_numpy(),
        )

        rf = RandomForestRegressor(
            n_estimators=500,
            random_state=SEED,
            n_jobs=1,
        )
        rf.fit(X.iloc[tr], dtr["price_usd"])

        pred = {
            "ols_log": np.exp(m_ols.predict(dte).to_numpy()) * smear_ols,
            "ols_nivel": m_nivel.predict(dte).to_numpy(),
            "glm_gamma": m_gamma.predict(dte).to_numpy(),
            "rlm_huber": np.exp(m_rlm.predict(dte).to_numpy()) * smear_rlm,
            "random_forest": rf.predict(X.iloc[te]),
        }

        for nome, p in pred.items():
            folds[nome].append(
                float(np.sqrt(np.mean((y_test - p) ** 2)))
            )

        tamanhos.append(
            {
                "fold": fold,
                "n_train": int(len(tr)),
                "n_test": int(len(te)),
                "groups_train": int(dtr["cluster"].nunique()),
                "groups_test": int(dte["cluster"].nunique()),
            }
        )

    out: dict[str, object] = {
        "metodo": "GroupKFold",
        "agrupamento": "company_name | model_base",
        "n_splits": n_splits,
        "fold_sizes": tamanhos,
    }
    for nome in nomes:
        arr = np.asarray(folds[nome])
        out[nome] = {
            "cv_rmse_mean": float(arr.mean()),
            "cv_rmse_sd": float(arr.std(ddof=1)),
            "folds": folds[nome],
        }
    return out


def ols_nivel_diag(df: pd.DataFrame) -> dict:
    """Diagnóstico da mesma fórmula com resposta em dólares."""
    m = smf.ols(
        FORMULA.replace("log_price", "price_usd"),
        data=df,
    ).fit(
        cov_type="cluster",
        cov_kwds={"groups": df["cluster"]},
    )
    yhat = m.fittedvalues.to_numpy()
    y = df["price_usd"].to_numpy()

    def termo(chave: str) -> str:
        return next(t for t in m.params.index if chave in t)

    flag = termo("flagship")
    return {
        "n_neg_pred": int((yhat < 0).sum()),
        "yhat_min": float(yhat.min()),
        "mape": float(np.mean(np.abs(y - yhat) / y) * 100),
        "rmse_usd": float(np.sqrt(np.mean((y - yhat) ** 2))),
        "flagship_usd": float(m.params[flag]),
        "entrada_p": float(m.pvalues[termo("entrada")]),
    }


def vif_table(df: pd.DataFrame, m) -> pd.DataFrame:
    X = m.model.data.orig_exog
    if hasattr(X, "to_numpy"):
        names = list(X.columns)
        mat = X.to_numpy(dtype=float)
    else:
        names = list(m.params.index)
        mat = np.asarray(X, dtype=float)

    rows = []
    for i, name in enumerate(names):
        if name == "Intercept":
            continue
        try:
            valor = float(variance_inflation_factor(mat, i))
        except Exception:
            valor = float("nan")
        rows.append({"termo": name, "vif": valor})

    return pd.DataFrame(rows).sort_values(
        "vif",
        ascending=False,
    )


def cook_summary(m) -> dict:
    cook = m.get_influence().cooks_distance[0]
    lim = 4.0 / m.nobs
    return {
        "n_cook_gt_4n": int((cook > lim).sum()),
        "cook_max": float(np.max(cook)),
        "limiar_4n": float(lim),
    }


def coef_table(m_cluster, m_hc3, m_gamma, m_rlm) -> pd.DataFrame:
    ci = m_cluster.conf_int()
    rows = []

    for t in m_cluster.params.index:
        b = float(m_cluster.params[t])
        lo, hi = map(float, ci.loc[t])
        rows.append(
            {
                "termo": t,
                "coef_log": b,
                "se_cluster": float(m_cluster.bse[t]),
                "p": float(m_cluster.pvalues[t]),
                "ic95_lo": lo,
                "ic95_hi": hi,
                "pct": pct(b),
                "pct_lo": pct(lo),
                "pct_hi": pct(hi),
                "p_hc3": float(m_hc3.pvalues[t]),
                "pct_gamma": (
                    pct(float(m_gamma.params[t]))
                    if t in m_gamma.params.index
                    else np.nan
                ),
                "pct_rlm": (
                    pct(float(m_rlm.params[t]))
                    if t in m_rlm.params.index
                    else np.nan
                ),
            }
        )
    return pd.DataFrame(rows)


def nested_fits(df: pd.DataFrame) -> dict:
    specs = {
        "so_marca": "log_price ~ C(company_group, Treatment('Oppo'))",
        "sem_marca": (
            "log_price ~ C(processor_tier, Treatment('intermediario'))"
            " + log_ram + ram_dual + storage_gb + storage_missing"
            " + bs(front_mp, df=4, degree=3) + is_fold"
        ),
        "principal": FORMULA,
    }
    out = {}
    for nome, formula in specs.items():
        m = smf.ols(formula, data=df).fit()
        out[nome] = {
            "k": int(m.df_model) + 1,
            "r2": float(m.rsquared),
            "r2_adj": float(m.rsquared_adj),
            "aic": float(m.aic),
            "bic": float(m.bic),
        }
    return out


def wald_bloco_excluido(trat: pd.DataFrame) -> dict:
    """Teste conjunto robusto do bloco retirado do modelo final."""
    m_red = smf.ols(FORMULA, data=trat).fit()
    m_full = smf.ols(FORMULA_CHEIA, data=trat).fit()
    m_full_cluster = smf.ols(
        FORMULA_CHEIA,
        data=trat,
    ).fit(
        cov_type="cluster",
        cov_kwds={"groups": trat["cluster"]},
    )

    hip = (
        "is_tablet = 0, year_c = 0, "
        "back_mp_main = 0, back_n = 0"
    )
    w = m_full_cluster.wald_test(
        hip,
        use_f=False,
        scalar=True,
    )

    return {
        "teste": "Wald chi2 com covariancia clusterizada",
        "chi2": float(w.statistic),
        "p": float(w.pvalue),
        "df": 4,
        "bic_cheio": float(m_full.bic),
        "bic_enxuto": float(m_red.bic),
        "aic_cheio": float(m_full.aic),
        "aic_enxuto": float(m_red.aic),
    }


def smearing_diag(df: pd.DataFrame, m) -> dict:
    resid = (
        df["log_price"].to_numpy()
        - m.fittedvalues.to_numpy()
    )
    fator = float(np.mean(np.exp(resid)))
    y = df["price_usd"].to_numpy()
    ingenuo = np.exp(m.fittedvalues.to_numpy())
    corrigido = ingenuo * fator

    return {
        "fator_smearing": fator,
        "rmse_usd_ingenuo": float(
            np.sqrt(np.mean((y - ingenuo) ** 2))
        ),
        "rmse_usd_smearing": float(
            np.sqrt(np.mean((y - corrigido) ** 2))
        ),
        "mae_usd_ingenuo": float(
            np.mean(np.abs(y - ingenuo))
        ),
        "mae_usd_smearing": float(
            np.mean(np.abs(y - corrigido))
        ),
        "mape_ingenuo": float(
            np.mean(np.abs(y - ingenuo) / y) * 100
        ),
        "mape_smearing": float(
            np.mean(np.abs(y - corrigido) / y) * 100
        ),
    }


def robustez_formatos() -> pd.DataFrame:
    d = load_tratados()
    chave = (
        "C(processor_tier, Treatment('intermediario'))"
        "[T.flagship]"
    )
    blocos = [
        ("principal", ""),
        ("+ tela", " + screen_in"),
        ("+ bateria", " + battery_mah"),
        ("+ peso", " + weight_g"),
        (
            "+ tela + bateria + peso",
            " + screen_in + battery_mah + weight_g",
        ),
        ("+ ano", " + year_c"),
        ("+ tablet", " + is_tablet"),
        (
            "+ câmeras traseiras",
            " + back_mp_main + back_n",
        ),
    ]

    linhas = []
    for nome, extra in blocos:
        mm = smf.ols(
            FORMULA + extra,
            data=d,
        ).fit(
            cov_type="cluster",
            cov_kwds={"groups": d["cluster"]},
        )
        lo, hi = mm.conf_int().loc[chave]
        linhas.append(
            {
                "especificacao": nome,
                "flagship_pct": pct(mm.params[chave]),
                "flagship_lo": pct(lo),
                "flagship_hi": pct(hi),
                "flagship_p": float(mm.pvalues[chave]),
                "ram_elast": float(mm.params["log_ram"]),
                "r2_adj": float(mm.rsquared_adj),
                "bic": float(mm.bic),
            }
        )

    return pd.DataFrame(linhas)


def clusters_por_marca(
    df: pd.DataFrame,
    m,
) -> pd.DataFrame:
    """Sensibilidade descritiva para marcas com pouco suporte.

    A inferência principal usa os 666 clusters do modelo. O p_t abaixo não é
    uma correção CRVE formal; é apenas uma sensibilidade conservadora que usa
    os clusters que sustentam cada dummy de marca.
    """
    cc = df.groupby("company_group")["cluster"].nunique()
    linhas = []

    for marca, g in cc.items():
        termos = [
            c for c in m.params.index
            if f"[T.{marca}]" in c
        ]
        if not termos:
            continue

        termo = termos[0]
        b = float(m.params[termo])
        se = float(m.bse[termo])
        estat = abs(b / se)

        linhas.append(
            {
                "marca": marca,
                "n": int(
                    (df["company_group"] == marca).sum()
                ),
                "clusters": int(g),
                "efeito_pct": pct(b),
                "se": se,
                "p_normal": float(
                    2 * (1 - stats.norm.cdf(estat))
                ),
                "p_t_sensibilidade": float(
                    2
                    * (
                        1
                        - stats.t.cdf(
                            estat,
                            max(g - 1, 1),
                        )
                    )
                ),
            }
        )

    return pd.DataFrame(linhas).sort_values(
        "efeito_pct",
        ascending=False,
    )


def importancia_rf(
    df: pd.DataFrame,
    n_splits: int = N_SPLITS,
) -> pd.DataFrame:
    """Importância de permutação calculada somente em folds não vistos."""
    X = design_rf(df)
    y = df["price_usd"].to_numpy()
    groups = df["cluster"].to_numpy()
    cv = GroupKFold(
        n_splits=n_splits,
        shuffle=True,
        random_state=SEED,
    )

    imps = []
    for tr, te in cv.split(
        X,
        y,
        groups=groups,
    ):
        rf = RandomForestRegressor(
            n_estimators=500,
            random_state=SEED,
            n_jobs=1,
        )
        rf.fit(X.iloc[tr], y[tr])

        imp = permutation_importance(
            rf,
            X.iloc[te],
            y[te],
            n_repeats=10,
            random_state=SEED,
            scoring="neg_root_mean_squared_error",
            n_jobs=1,
        )
        imps.append(imp.importances_mean)

    mat = np.vstack(imps)
    return (
        pd.DataFrame(
            {
                "variavel": list(X.columns),
                # `importancia` é mantida por compatibilidade com o script R.
                # O conteúdo agora é totalmente out-of-fold e medido na
                # escala do scoring de RMSE.
                "importancia": mat.mean(axis=0),
                "importancia_rmse_oof": mat.mean(axis=0),
                "sd_entre_folds": mat.std(axis=0, ddof=1),
            }
        )
        .sort_values(
            "importancia_rmse_oof",
            ascending=False,
        )
        .reset_index(drop=True)
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = load_modelo()
    trat = load_tratados()

    m, m_hc3 = fit_ols_cluster(df)
    m_ols_plain = smf.ols(
        FORMULA,
        data=df,
    ).fit()

    f_gamma = FORMULA.replace(
        "log_price",
        "price_usd",
    )
    m_gamma = smf.glm(
        f_gamma,
        data=df,
        family=sm.families.Gamma(
            sm.families.links.Log()
        ),
    ).fit()

    m_rlm = sm.RLM.from_formula(
        FORMULA,
        data=df,
        M=sm.robust.norms.HuberT(),
    ).fit()

    bp_stat, bp_p, _, _ = het_breuschpagan(
        m_ols_plain.resid,
        m_ols_plain.model.exog,
    )

    mets = fit_metrics(df, m)
    mets["breusch_pagan_p"] = float(bp_p)
    mets["breusch_pagan_stat"] = float(bp_stat)

    cook = cook_summary(m_ols_plain)
    mets["cook_n_gt_4n"] = cook["n_cook_gt_4n"]
    mets["cook_max"] = cook["cook_max"]
    mets["cook_limiar_4n"] = cook["limiar_4n"]

    mets["aninhados"] = nested_fits(df)
    mets["comparacao"] = comparacao_modelos(df)
    mets["cv"] = {
        "metodo": mets["comparacao"]["metodo"],
        "agrupamento": mets["comparacao"]["agrupamento"],
        "n_splits": mets["comparacao"]["n_splits"],
        "rmse_mean": mets["comparacao"]["ols_log"]["cv_rmse_mean"],
        "rmse_sd": mets["comparacao"]["ols_log"]["cv_rmse_sd"],
        "folds": mets["comparacao"]["ols_log"]["folds"],
    }
    mets["wald_bloco_excluido"] = wald_bloco_excluido(
        trat
    )
    mets["ols_nivel"] = ols_nivel_diag(df)

    y = df["price_usd"].to_numpy()
    rlm_usd = np.exp(
        m_rlm.fittedvalues.to_numpy()
    )
    mets["rmse_usd_gamma"] = float(
        np.sqrt(
            np.mean(
                (
                    y
                    - m_gamma.fittedvalues.to_numpy()
                )
                ** 2
            )
        )
    )
    mets["rmse_usd_rlm"] = float(
        np.sqrt(np.mean((y - rlm_usd) ** 2))
    )

    coefs = coef_table(
        m,
        m_hc3,
        m_gamma,
        m_rlm,
    )
    vif = vif_table(df, m_ols_plain)
    # Bases de spline são colineares por construção e seus VIFs isolados
    # não têm interpretação substantiva. O resumo exclui apenas essas bases;
    # o CSV completo continua preservado para auditoria.
    vif_interpretavel = vif.loc[
        ~vif["termo"].str.contains(r"bs\(front_mp", regex=True)
    ].copy()
    mets["vif_max"] = float(vif_interpretavel["vif"].max())
    mets["vif_max_termo"] = str(
        vif_interpretavel.iloc[0]["termo"]
    )

    coefs.to_csv(
        OUT / "coefs_modelo_final.csv",
        index=False,
    )
    vif.to_csv(
        OUT / "vif.csv",
        index=False,
    )

    pd.DataFrame(
        {
            "fitted_log": m.fittedvalues.to_numpy(),
            "resid_log": (
                df["log_price"].to_numpy()
                - m.fittedvalues.to_numpy()
            ),
            "price_usd": y,
            "yhat_usd": np.exp(
                m.fittedvalues.to_numpy()
            ),
            "cook": m_ols_plain.get_influence()
            .cooks_distance[0],
        }
    ).to_csv(
        OUT / "residuos_modelo.csv",
        index=False,
    )

    mets["smearing"] = smearing_diag(df, m)

    rob = robustez_formatos()
    clu = clusters_por_marca(df, m)
    imp = importancia_rf(df)

    rob.to_csv(
        OUT / "robustez_formatos.csv",
        index=False,
    )
    clu.to_csv(
        OUT / "clusters_por_marca.csv",
        index=False,
    )
    imp.to_csv(
        OUT / "importancia_rf.csv",
        index=False,
    )

    (OUT / "metricas_modelo.json").write_text(
        json.dumps(
            mets,
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    assert mets["n"] == 915
    assert mets["n_clusters"] == 666
    assert mets["n_neg_pred"] == 0
    assert mets["cv"]["metodo"] == "GroupKFold"
    assert 0.86 < mets["r2_adj"] < 0.89

    flag = coefs.loc[
        coefs["termo"].str.contains(
            r"processor_tier.*flagship",
            regex=True,
        ),
        "pct",
    ].iloc[0]
    assert 70 < flag < 85, flag

    print("OK — modelo principal gravado.")
    print(
        f"  n={mets['n']}  k={mets['k']}  "
        f"clusters={mets['n_clusters']}"
    )
    print(
        f"  R²={mets['r2']:.3f}  "
        f"R²aj={mets['r2_adj']:.3f}  "
        f"MAPE={mets['mape']:.1f}%"
    )
    print(
        f"  CV GroupKFold OLS: "
        f"{mets['cv']['rmse_mean']:.1f} "
        f"(±{mets['cv']['rmse_sd']:.1f})"
    )
    print(
        f"  VIF máx={mets['vif_max']:.1f} "
        f"({mets['vif_max_termo']})"
    )
    print(
        f"  Breusch-Pagan "
        f"p={mets['breusch_pagan_p']:.2e}"
    )

    w = mets["wald_bloco_excluido"]
    print(
        "  Wald cluster-robusto do bloco: "
        f"chi2={w['chi2']:.2f}, "
        f"p={w['p']:.3f}"
    )

    print("  CV RMSE (USD) por família:")
    for nome in [
        "ols_log",
        "ols_nivel",
        "glm_gamma",
        "rlm_huber",
        "random_forest",
    ]:
        v = mets["comparacao"][nome]
        print(
            f"    {nome:<14} "
            f"{v['cv_rmse_mean']:7.1f} "
            f"(±{v['cv_rmse_sd']:.1f})"
        )

    print(
        "  OLS em nível: "
        f"{mets['ols_nivel']['n_neg_pred']} "
        "previsões negativas, "
        f"mínimo={mets['ols_nivel']['yhat_min']:.1f}, "
        f"MAPE={mets['ols_nivel']['mape']:.1f}%"
    )

    s = mets["smearing"]
    print(
        f"  Smearing in-sample: fator "
        f"{s['fator_smearing']:.4f} | "
        f"RMSE {s['rmse_usd_ingenuo']:.1f} "
        f"-> {s['rmse_usd_smearing']:.1f}"
    )

    print(
        "  Artefatos em "
        f"{OUT.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
