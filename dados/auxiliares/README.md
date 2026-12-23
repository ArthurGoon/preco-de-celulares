# Dados auxiliares

## `conferencia_precos.csv`

Preços de lançamento publicados pelo fabricante ou pela imprensa para 46 aparelhos da base, com o endereço de cada fonte. A amostra foi escolhida, não sorteada: 39 aparelhos da Apple, 4 da Samsung, 2 do Google e 1 da Sony, marcas com preço oficial nos Estados Unidos. A comparação com a base está em `dados/resultados/conferencia_precos.csv`.

## `cpi_us_annual.csv`

Índice de preços ao consumidor dos Estados Unidos, usado só para testar o resultado em dólares de 2025.

- Série: Consumer Price Index for All Urban Consumers (CPI-U), All Items, U.S. city average.
- Média anual de 2014 a 2025, com 2013 = 100.
- Fonte: [U.S. Bureau of Labor Statistics](https://www.bls.gov/pir/spm/spm_chart_2025data.htm), tabela atualizada em 17/07/2026.

A conta é `preço em 2025 = preço * CPI de 2025 / CPI do ano`. Como só a razão entre os índices importa, o ano-base não muda o resultado.
