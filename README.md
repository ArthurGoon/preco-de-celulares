# O que define o preço de um celular: hardware ou marca?

[![CI](https://github.com/ArthurGoon/preco-de-celulares/actions/workflows/ci.yml/badge.svg)](https://github.com/ArthurGoon/preco-de-celulares/actions/workflows/ci.yml)

Dois celulares com ficha técnica parecida podem ter preços muito diferentes. Este projeto separa quanto do preço acompanha o hardware e quanto acompanha a marca, em 915 versões de aparelhos lançadas entre 2014 e 2025.

Para quem compara aparelhos ou planeja um lançamento, a conta mostra quanto o mercado costuma pagar por cada melhoria na ficha e em que marcas o preço passa disso.

**[Abrir o painel interativo](https://arthurgoon.github.io/preco-de-celulares/)**: filtre por marca, ano e processador, veja quem cobra acima do que a ficha sugere e monte um aparelho para estimar o preço.

[![Painel com a diferença de preço de cada marca para a mesma ficha técnica e a comparação entre preço cobrado e sugerido](figuras/painel.png)](https://arthurgoon.github.io/preco-de-celulares/)

## Resultado

- **O hardware pesa mais.** A ficha técnica (processador, memória RAM, armazenamento, câmera frontal e se o aparelho dobra) explica 80% da variação de preço em modelos que a conta não tinha visto. A marca sozinha explica 35%, e as duas juntas, 87%.
- **A marca também conta.** Com a mesma ficha, Sony custa 85% e Apple 79% acima da média das 17 marcas. Na outra ponta, Realme e Infinix custam 31% e 32% abaixo.
- **O processador é o item mais caro da ficha.** Um aparelho com chip topo de linha custa 77% mais que um intermediário. Um dobrável, 65% mais. Com o dobro de RAM, 38% mais.
- **Algumas marcas são caras por causa da ficha técnica.** A Huawei passa de 118% para 24% acima da média quando se comparam aparelhos iguais.

![Diferença de preço de cada marca para a média, antes e depois de igualar a ficha técnica](figuras/05_premio_por_marca.png)

Para prever o preço de um aparelho novo, uma Random Forest (média de centenas de árvores de decisão) erra US$ 100 em média, com erro mediano de 12%. Treinada só com aparelhos lançados até 2023 e testada nos de 2024 e 2025, o erro médio sobe para US$ 137.

## Como foi feito

1. **Dados.** Base pública [Mobiles Dataset (2025)](https://www.kaggle.com/datasets/abdulmalik1518/mobiles-dataset-2025), de Abdul Malik, com ficha técnica e preço de lançamento em dólar. Os 217 nomes de processador viraram quatro faixas, definidas pela linha do fabricante (Snapdragon 8 é topo de linha, Snapdragon 4 é entrada), sem olhar o preço.
2. **Modelo.** Uma regressão no logaritmo do preço, em que cada efeito vira uma porcentagem. Ela estima o peso de cada item com o resto da ficha e a marca iguais.
3. **Medida da marca.** É a distância até a média das 17 marcas, todas com o mesmo peso. O resultado não muda com a marca escolhida como referência.
4. **Versões do mesmo aparelho.** As 915 versões vêm de 666 modelos, e um iPhone de 128 GB e o mesmo de 256 GB não são duas informações independentes. A margem de erro é calculada por modelo, e a validação nunca separa versões do mesmo modelo entre treino e teste.
5. **Muitas comparações.** Testar 17 marcas de uma vez aumenta a chance de achar diferença por acaso. Com a correção de Benjamini-Hochberg, 11 das 17 marcas ficam acima ou abaixo da média.

Os detalhes estão em [docs/modelo.md](docs/modelo.md), e as decisões de tratamento dos dados, em [docs/preprocessamento.md](docs/preprocessamento.md).

## O que muda se a conta mudar

| Diferença para a média das marcas | Apple | Sony |
|---|---:|---:|
| Conta principal | +79% | +85% |
| Em dólares de 2025 | +83% | +81% |
| Só celulares comuns | +70% | +83% |
| Só celulares comuns, de 2020 em diante | +63% | +84% |
| Só processador topo de linha | +93% | +91% |
| Sem a RAM na conta | +37% | +95% |

As duas marcas ficam no topo em todos os testes, mas o tamanho da diferença da Apple depende da RAM. Os aparelhos da Apple têm em média 5,3 GB, contra 10,6 GB dos outros topo de linha. Quem considera que eles precisam de menos memória para o mesmo desempenho deve olhar a última linha.

## Limites

- São associações, não efeitos causais. Qualidade da tela e das câmeras, material, sistema e anos de atualização não estão na base e entram na diferença de cada marca.
- Os preços são os informados na base. Em 46 preços comparados com anúncios da época, 33 eram iguais e os outros diferiam 9% na mediana. Várias marcas chinesas não vendem oficialmente nos Estados Unidos, então o preço em dólar delas é uma referência, não um preço de loja.
- Sony (9 modelos), Nokia (7), Lenovo (10) e Xiaomi (12) têm poucos aparelhos. Os da Sony são três linhas em três gerações.
- Em 152 versões a base não informa o armazenamento, incluindo todas as da Honor.

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
make            # tratamento, modelos, testes de robustez, SHAP, figuras e dados do painel
make testes     # confere se o painel e este texto repetem os números do modelo
```

As figuras em R pedem `Rscript` com `ggplot2`, `dplyr` e `scales`. As versões usadas estão em `requirements-lock.txt`. Para abrir o painel localmente, rode `python -m http.server -d docs` e acesse `http://localhost:8000`.

```text
dados/        planilha de entrada, tabelas tratadas e resultados
scripts/      tratamento, modelos, explicação da previsão, figuras e painel
tests/        comparam painel e textos com o modelo
docs/         painel interativo e documentação do método
figuras/      figuras em PNG
```

**Ferramentas:** Python (pandas, statsmodels, scikit-learn, SHAP), R (ggplot2) e JavaScript no painel.

Os dados têm licença Apache 2.0, descrita em [dados/fonte](dados/fonte/README.md). Projeto da disciplina de Laboratório de Estatística Aplicada, UFSCar, 2026.

<details>
<summary>English summary</summary>

How much of a phone's launch price follows the hardware, and how much follows the brand? The data covers 915 device versions (666 models) released from 2014 to 2025.

- The spec sheet alone explains 80% of the price variation (log scale) in models the regression had not seen. Brand alone explains 35%, and both together 87%.
- With the same specs, Sony is priced 85% and Apple 79% above the average of the 17 brands. Realme and Infinix are 31% and 32% below.
- Apple's figure depends on RAM: without RAM in the model it drops to 37%.
- A Random Forest has a mean out-of-sample error of US$ 100, and US$ 137 when trained up to 2023 and tested on 2024 and 2025 releases.

Standard errors are clustered by model, validation folds never split versions of the same model, and brand comparisons use the Benjamini-Hochberg correction. These are associations, not causal effects. [Interactive dashboard](https://arthurgoon.github.io/preco-de-celulares/) (in Portuguese).

</details>
