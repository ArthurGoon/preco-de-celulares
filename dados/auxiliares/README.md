# CPI-U dos Estados Unidos

Arquivo auxiliar usado somente na análise de sensibilidade dos preços em moeda constante.

- Série: Consumer Price Index for All Urban Consumers (CPI-U), All Items, U.S. city average.
- Frequência usada: média anual.
- Período: 2014 a 2025.
- Base nesta tabela: 2013 = 100.
- Fonte: U.S. Bureau of Labor Statistics (BLS), Price and Index Number Research, tabela anual atualizada em 17/07/2026.
- Página da fonte: https://www.bls.gov/pir/spm/spm_chart_2025data.htm

A transformação é:

`price_usd_2025 = price_usd * CPI_2025 / CPI_year`

Como apenas razões entre índices são usadas, a base do índice não altera os preços reais resultantes.
