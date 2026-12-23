# O que define o preço de um celular: hardware ou marca?

[![CI](https://github.com/ArthurGoon/preco-de-celulares/actions/workflows/ci.yml/badge.svg)](https://github.com/ArthurGoon/preco-de-celulares/actions/workflows/ci.yml)

Análise de 915 versões de celulares (666 modelos, 2014 a 2025) com preço oficial de lançamento nos Estados Unidos.

**[Abrir o painel interativo](https://arthurgoon.github.io/preco-de-celulares/)**: filtre por marca, ano e faixa de processador, veja quem cobra acima do que o hardware sugere e monte um aparelho para estimar o preço.

[![Painel interativo com o preço cobrado e o preço que o hardware sugere](figuras/painel.png)](https://arthurgoon.github.io/preco-de-celulares/)

**Resultado principal.** Com o mesmo hardware, um Sony sai por cerca do dobro de um Oppo (+102%) e um Apple por quase isso (+96%). Já a posição de outras marcas muda quando se iguala RAM, armazenamento, processador, câmera e formato.

**O que mais pesa na previsão.** A faixa do processador, com folga: um chip de topo de linha está associado a um preço 76% maior que o de um intermediário.

**Qualidade do ajuste.** O modelo descreve 88% da variação do preço (em log). Fora da amostra, o Random Forest erra em média US$ 99 por aparelho, com validação que nunca separa versões do mesmo modelo entre treino e teste.

São associações, não efeitos causais.

![Ranking das marcas por preço observado e depois de igualar o hardware](figuras/fig07_marca_antes_depois.png)

**Métodos:** regressão em log com splines, erros padrão clusterizados, GroupKFold, Random Forest, SHAP fora da amostra e correção de Benjamini-Hochberg. **Ferramentas:** Python (pandas, statsmodels, scikit-learn), R (ggplot2) e JavaScript no painel.

Projeto da disciplina de Laboratório de Estatística Aplicada, UFSCar, 2026.

<details>
<summary>English summary</summary>

How much of a smartphone's launch price is hardware and how much is brand? 915 device versions, US launch prices, 2014 to 2025. With equal hardware, Sony and Apple are priced about twice as high as Oppo (+102% and +96%). Processor tier is the strongest price driver. The model describes 88% of the variation in log price, and a Random Forest has a mean out-of-sample error of US$ 99, validated with grouped folds. [Interactive dashboard](https://arthurgoon.github.io/preco-de-celulares/) (in Portuguese).

</details>

## Como foi feito

O projeto separa duas perguntas: quanto cada característica se associa ao preço, com sua incerteza, e quanto se erra ao prever um aparelho novo.

```text
log(preço) ~ marca (referência: Oppo)
           + faixa do processador (referência: intermediário)
           + log(RAM) + RAM informada como faixa
           + armazenamento (GB) + armazenamento não reportado
           + spline cúbica da câmera frontal (df = 4)
           + dobrável
```

- **Escala em log.** A assimetria do preço cai de 1,47 para 0,05 e os coeficientes viram diferenças percentuais.
- **Versões do mesmo aparelho.** Os erros padrão são clusterizados por modelo (666 grupos para 915 linhas) e a validação nunca põe a versão de 128 GB no treino e a de 256 GB no teste.
- **Marca sem o nome do chip.** Apple e Bionic andam sempre juntos, então entra a faixa do processador, e não a família.
- **Previsão.** O Random Forest serve de comparação. Os valores SHAP vêm de florestas que não viram nenhuma versão daquele modelo.

## O que foi testado

- 16 comparações de marca com correção de Benjamini-Hochberg;
- preços em dólares constantes de 2025 (CPI-U);
- só as linhas com armazenamento informado;
- duas linhas com RAM "8GB / 12GB" lidas como 8, 10 e 12 GB;
- outras formas funcionais, comparadas por BIC.

As conclusões principais não mudam. Os detalhes estão em [docs/modelo.md](docs/modelo.md), e cada decisão de tratamento, em [docs/preprocessamento.md](docs/preprocessamento.md).

## Rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
make tudo      # tratamento, modelos, robustez, SHAP, figuras e dados do painel
```

As figuras em R pedem `Rscript` com `ggplot2`. O arquivo `requirements-lock.txt` guarda as versões usadas. Para refazer só o painel, rode `python scripts/gerar_painel.py`.

## Estrutura

```text
dados/fonte/         planilha original, nunca editada
dados/processados/   tabelas geradas pelo tratamento
dados/resultados/    coeficientes, métricas, robustez e SHAP
scripts/             tratamento, modelos, explicabilidade e painel
tests/               conferem se o painel repete os números do modelo
docs/                painel interativo e documentação do método
figuras/             figuras em PDF e PNG
```
