.PHONY: tudo dados complementares shap figuras painel testes

PYTHON ?= python3
RSCRIPT ?= Rscript
RES := dados/resultados

# Refaz a análise inteira, da planilha ao painel.
tudo: dados complementares shap figuras painel

dados: $(RES)/metricas_modelo.json
complementares: $(RES)/metricas_complementares.json
shap: $(RES)/shap_metricas.json
painel: docs/dados.json

dados/processados/celulares_modelo.csv: dados/fonte/Projeto_Celulares.xlsx scripts/preprocessar.py
	$(PYTHON) scripts/preprocessar.py

$(RES)/metricas_modelo.json: dados/processados/celulares_modelo.csv scripts/ajustar_modelo.py
	$(PYTHON) scripts/ajustar_modelo.py

$(RES)/metricas_complementares.json: $(RES)/metricas_modelo.json dados/auxiliares/cpi_us_annual.csv dados/auxiliares/conferencia_precos.csv scripts/analises_complementares.py
	$(PYTHON) scripts/analises_complementares.py

$(RES)/shap_metricas.json: $(RES)/metricas_modelo.json scripts/explicar_rf.py
	$(PYTHON) scripts/explicar_rf.py

figuras: $(RES)/metricas_complementares.json $(RES)/shap_metricas.json
	$(RSCRIPT) scripts/gerar_figuras.R

docs/dados.json: $(RES)/metricas_modelo.json scripts/gerar_painel.py
	$(PYTHON) scripts/gerar_painel.py

testes:
	$(PYTHON) -m pytest -q tests
	node --test tests/test_pagina.mjs
