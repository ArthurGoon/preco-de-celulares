"""O painel e os textos precisam mostrar os mesmos números do modelo."""
import itertools
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from ajustar_modelo import OUT, fit_ols_cluster, load_modelo, premio_marca
from gerar_painel import FAIXAS, FORMATOS, erros_fora_da_amostra, sugerido_pela_ficha

DOBRAVEL = FORMATOS.index("foldable")


@pytest.fixture(scope="module")
def dados():
    return load_modelo()


@pytest.fixture(scope="module")
def modelo(dados):
    return fit_ols_cluster(dados)[0]


@pytest.fixture(scope="module")
def premio(dados, modelo):
    return premio_marca(dados, modelo).set_index("marca")


@pytest.fixture(scope="module")
def painel():
    return json.loads((ROOT / "docs" / "dados.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def aparelhos(painel):
    a = pd.DataFrame(painel["aparelhos"], columns=painel["colunas"])
    a["marca"] = [painel["marcas"][i] for i in a["marca"]]
    return a


def estimar(c, marca, faixa, formato, ram, armazenamento, camera):
    """Mesma conta de docs/js/modelo.js, em log."""
    memoria = c["log_ram"] * np.log(ram / 8)
    if armazenamento is None:
        memoria += c["sem_armazenamento"] - 128 * c["armazenamento_gb"]
    else:
        memoria += c["armazenamento_gb"] * (armazenamento - 128)
    return (c["base"] + c["marca"][marca] + c["faixa"][FAIXAS[faixa]] + c["camera"][f"{camera:g}"]
            + memoria + (c["dobravel"] if formato == DOBRAVEL else 0))


def test_precos_e_modelos_sao_os_da_base(aparelhos, dados):
    assert np.abs(aparelhos["preco"] - dados["price_usd"]).max() <= 0.5
    assert aparelhos["modelo"].nunique() == dados["cluster"].nunique()


def test_sugerido_e_o_do_modelo(aparelhos, dados, modelo, premio):
    sugerido = sugerido_pela_ficha(dados, modelo, premio.reset_index())
    assert np.abs(aparelhos["sugerido"] - sugerido).max() <= 0.051


def test_media_das_diferencas_e_o_premio_da_marca(aparelhos, painel, premio):
    diferenca = np.log(aparelhos["preco"] / aparelhos["sugerido"]).groupby(aparelhos["marca"]).mean()
    assert np.allclose(100 * np.expm1(diferenca), premio["premio_pct"].loc[diferenca.index], atol=0.2)
    no_painel = pd.Series({marca: v["pct"] for marca, v in painel["premio"].items()})
    assert np.allclose(no_painel, premio["premio_pct"].loc[no_painel.index])


def test_premio_nao_depende_da_marca_de_referencia(dados, premio):
    outra = fit_ols_cluster(dados.assign(company_group=dados["company_group"].replace({"Oppo": "Z", "Sony": "Oppo"})))[0]
    trocado = premio_marca(dados.assign(company_group=dados["company_group"].replace({"Oppo": "Z", "Sony": "Oppo"})), outra)
    trocado = trocado.set_index("marca").rename({"Oppo": "Sony", "Z": "Oppo"})
    for coluna in ["premio_pct", "ic95_lo", "ic95_hi"]:
        assert np.allclose(trocado[coluna].loc[premio.index], premio[coluna])


def test_calculadora_repete_o_modelo(painel, aparelhos, modelo):
    c = painel["calculadora"]
    completos = aparelhos[aparelhos["ram"].notna()]
    calculado = [
        estimar(c, a.marca, a.faixa, a.formato, a.ram, None if np.isnan(a.armazenamento) else a.armazenamento, a.camera)
        for a in completos.itertuples()
    ]
    assert len(completos) == 913
    assert np.allclose(calculado, modelo.fittedvalues.loc[completos.index])


def test_calculadora_nao_da_preco_absurdo(painel, aparelhos):
    """Todas as combinações que a tela permite, comparadas com os preços reais do mesmo tipo de aparelho."""
    c = painel["calculadora"]
    total = 0
    for (marca, faixa, formato), tipo in aparelhos.groupby(["marca", "faixa", "formato"]):
        rams = tipo["ram"].dropna().unique()
        armazenamentos = [None if np.isnan(v) else v for v in tipo["armazenamento"].unique()]
        contagem = tipo["camera"].value_counts()
        camera = contagem[contagem == contagem.max()].index.min()
        for ram, armazenamento in itertools.product(rams, armazenamentos):
            preco = np.exp(estimar(c, marca, faixa, formato, ram, armazenamento, camera))
            assert 0.5 * tipo["preco"].min() < preco < 1.5 * tipo["preco"].max(), (marca, faixa, formato, ram, armazenamento)
            total += 1
    assert total == 571


def test_faixa_de_erro_cobre_8_em_10_na_base_e_menos_na_oppo(painel, dados):
    folga, dobravel = painel["calculadora"]["folga"], dados["is_fold"].eq(1)
    baixo, alto = (np.where(dobravel, folga["dobravel"][i], folga["comum"][i]) for i in (0, 1))
    erro = erros_fora_da_amostra(dados)
    dentro = pd.Series((erro >= baixo) & (erro <= alto))
    assert dentro.mean() == pytest.approx(0.8, abs=0.01)
    assert dentro.groupby(dados["company_group"].to_numpy()).mean()["Oppo"] < 0.65


def numeros_dos_textos():
    """Frases do README e do painel montadas a partir dos resultados gravados."""
    m = json.loads((OUT / "metricas_modelo.json").read_text(encoding="utf-8"))
    extra = json.loads((OUT / "metricas_complementares.json").read_text(encoding="utf-8"))
    premio = pd.read_csv(OUT / "premio_marca.csv").set_index("marca")
    cenarios = pd.read_csv(OUT / "sensibilidade_premio.csv").set_index("analise")
    ficha = {i["nome"]: i["pct"] for i in json.loads((ROOT / "docs" / "dados.json").read_text(encoding="utf-8"))["caracteristicas"]}
    r2 = {k: f"{100 * m['explicacao_fora_da_amostra'][k]:.0f}%" for k in ["hardware", "marca", "hardware_e_marca"]}
    pct = {marca: f"{abs(v):.0f}%" for marca, v in premio["premio_pct"].items()}
    bruto = premio["sem_ajuste_pct"]
    sem_ram = cenarios.loc["sem a RAM na ficha"]
    precos = extra["conferencia_precos"]
    floresta, tempo = m["comparacao"]["random_forest"], m["previsao_no_tempo"]

    def linha(rotulo, analise):
        return f"| {rotulo} | +{cenarios.loc[analise, 'Apple']:.0f}% | +{cenarios.loc[analise, 'Sony']:.0f}% |"

    readme = [
        f"explica {r2['hardware']} da variação de preço", f"A marca sozinha explica {r2['marca']}", f"as duas juntas, {r2['hardware_e_marca']}",
        f"Sony custa {pct['Sony']} e Apple {pct['Apple']} acima da média", f"Realme e Infinix custam {pct['Realme']} e {pct['Infinix']} abaixo",
        f"custa {ficha['Processador topo de linha']:.0f}% mais que um intermediário", f"dobrável, {ficha['Dobrável']:.0f}% mais",
        f"dobro de RAM, {ficha['Dobro de RAM']:.0f}% mais",
        f"Huawei passa de {bruto['Huawei']:.0f}% para {pct['Huawei']} acima",
        f"erra US$ {floresta['mae_usd']:.0f} em média", f"erro mediano de {floresta['erro_mediano_pct']:.0f}%",
        f"o erro médio sobe para US$ {tempo['mae_usd']:.0f}",
        linha("Conta principal", "principal"), linha("Em dólares de 2025", "em dólares de 2025"),
        linha("Só celulares comuns", "só celulares comuns"),
        linha("Só celulares comuns, de 2020 em diante", "só celulares comuns de 2020 em diante"),
        linha("Só processador topo de linha", "só processador topo de linha"), linha("Sem a RAM na conta", "sem a RAM na ficha"),
        f"{int(premio['significativo_bh_5pct'].sum())} das 17 marcas",
        f"{precos['conferidos']} preços", f"{precos['iguais']} eram iguais", f"{precos['diferenca_mediana_dos_diferentes_pct']:.0f}% na mediana",
    ]
    painel = [
        f"explica {r2['hardware']} da variação de preço entre {m['n']} versões", f"um Apple custa {pct['Apple']} acima da média",
        f"um Infinix, {pct['Infinix']} abaixo", f"cai de {pct['Apple']} para {sem_ram['Apple']:.0f}%", f"{m['n_clusters']} modelos",
        f"acompanha {ficha['Processador topo de linha']:.0f}% a mais no preço do que um intermediário",
        f"Sem igualar a ficha, a diferença seria de {bruto['Huawei']:.0f}%",
        f"{precos['conferidos']} preços", f"{precos['iguais']} eram iguais", f"{precos['diferenca_mediana_dos_diferentes_pct']:.0f}% na mediana",
    ]
    return [("README.md", t) for t in readme] + [("docs/index.html", t) for t in painel]


@pytest.mark.parametrize("arquivo,trecho", numeros_dos_textos())
def test_textos_trazem_os_numeros_dos_resultados(arquivo, trecho):
    texto = (ROOT / arquivo).read_text(encoding="utf-8").replace("**", "")
    if arquivo.endswith(".html"):
        texto = re.sub(r"<[^>]+>", "", texto)
    texto = " ".join(texto.split())
    assert trecho in texto
