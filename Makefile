.PHONY: all tudo dados complementares shap figuras painel

PYTHON ?= python3
RSCRIPT ?= Rscript

# Reproduz a análise inteira: bancos derivados, modelo, robustez,
# explicabilidade, figuras e dados do painel.
all: dados complementares shap figuras painel

tudo: all

dados: dados/processados/celulares_modelo.csv dados/resultados/coefs_modelo_final.csv

dados/processados/celulares_modelo.csv: dados/fonte/Projeto_Celulares.xlsx scripts/preprocessar.py
	$(PYTHON) scripts/preprocessar.py

dados/resultados/coefs_modelo_final.csv: dados/processados/celulares_modelo.csv dados/processados/celulares_tratados.csv scripts/ajustar_modelo.py
	$(PYTHON) scripts/ajustar_modelo.py

complementares: dados/resultados/metricas_complementares.json

dados/resultados/metricas_complementares.json: dados/resultados/coefs_modelo_final.csv dados/auxiliares/cpi_us_annual.csv scripts/analises_complementares.py
	$(PYTHON) scripts/analises_complementares.py

shap: dados/resultados/shap_metricas.json

dados/resultados/shap_metricas.json: dados/resultados/coefs_modelo_final.csv scripts/explicar_rf.py
	$(PYTHON) scripts/explicar_rf.py

figuras: dados/resultados/coefs_modelo_final.csv dados/resultados/metricas_complementares.json dados/resultados/shap_metricas.json scripts/gerar_figuras.R scripts/gerar_figuras_revisao.py
	$(RSCRIPT) scripts/gerar_figuras.R
	$(PYTHON) scripts/gerar_figuras_revisao.py

painel: docs/dados.json

docs/dados.json: dados/resultados/coefs_modelo_final.csv scripts/gerar_painel.py
	$(PYTHON) scripts/gerar_painel.py
