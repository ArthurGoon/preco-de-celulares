"""O painel precisa mostrar os mesmos números do modelo."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from ajustar_modelo import FORMULA, load_modelo
from gerar_painel import previsto_pelo_hardware


@pytest.fixture(scope="module")
def painel():
    return json.loads((ROOT / "docs" / "dados.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def aparelhos():
    return load_modelo()


def test_precos_sao_os_da_base(painel, aparelhos):
    precos = [linha[painel["colunas"].index("preco")] for linha in painel["aparelhos"]]
    assert precos == aparelhos["price_usd"].astype(int).tolist()


def test_previsao_pelo_hardware_e_a_do_modelo(painel, aparelhos):
    previstos = [linha[painel["colunas"].index("previsto")] for linha in painel["aparelhos"]]
    assert np.abs(np.array(previstos) - previsto_pelo_hardware(aparelhos)).max() <= 1


def test_calculadora_repete_o_modelo(painel, aparelhos):
    c = painel["calculadora"]
    completos = (aparelhos.ram_dual == 0) & (aparelhos.storage_missing == 0)
    d = aparelhos[completos & aparelhos.front_mp.isin([float(k) for k in c["camera"]])]

    def efeito(coluna, tabela):
        return d[coluna].astype(str).map(tabela).astype(float)

    calculado = (
        c["base"] + efeito("company_group", c["marca"]) + efeito("processor_tier", c["faixa"])
        + d.front_mp.astype(int).astype(str).map(c["camera"]).astype(float)
        + c["log_ram"] * (d.log_ram - np.log(8)) + c["armazenamento_gb"] * (d.storage_gb - 128) + c["dobravel"] * d.is_fold
    )
    modelo = smf.ols(FORMULA, data=aparelhos).fit().predict(d)
    assert len(d) > 700
    assert np.allclose(calculado, modelo)
