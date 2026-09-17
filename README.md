# Quanto do preço de um celular é hardware e quanto é marca?

Análise de 915 versões de celulares (666 modelos, 2014 a 2025) com preço oficial de lançamento nos Estados Unidos.

![Ranking das marcas por preço observado e depois de igualar o hardware](figuras/fig07_marca_antes_depois.png)

**Resultado principal.** Com o mesmo hardware, um Sony sai por cerca do dobro de um Oppo (+102%) e um Apple por quase isso (+96%). Já a posição de outras marcas muda quando se iguala RAM, armazenamento, processador, câmera e formato.

**O que mais pesa na previsão.** A faixa do processador, com folga: um chip de topo de linha está associado a um preço 76% maior que o de um intermediário.

**Qualidade do ajuste.** O modelo descreve 88% da variação do preço (em log). Fora da amostra, o Random Forest erra em média US$ 99 por aparelho, com validação que nunca separa versões do mesmo modelo entre treino e teste.

São associações condicionais ao modelo, não efeitos causais.

Trabalho da disciplina de Laboratório de Estatística Aplicada, UFSCar, 2026.

**Métodos:** regressão em log com splines, erros padrão clusterizados, GroupKFold, Random Forest, SHAP fora da amostra e correção de Benjamini-Hochberg. **Ferramentas:** Python (pandas, statsmodels, scikit-learn) e R (ggplot2).

<details>
<summary>English summary</summary>

How much of a smartphone's launch price is hardware and how much is brand? 915 device versions, US launch prices, 2014 to 2025. With equal hardware, Sony and Apple are priced about twice as high as Oppo (+102% and +96%). Processor tier is the strongest price driver. The model describes 88% of the variation in log price, and a Random Forest has a mean out-of-sample error of US$ 99, validated with grouped folds. Team of two, UFSCar.

</details>

## Pergunta

Quanto do preço oficial de lançamento de um celular é descrito pelos atributos de hardware
declarados, e quais diferenças entre fabricantes permanecem depois de igualar esse hardware?

São duas perguntas estatísticas distintas, e o projeto responde às duas com instrumentos
diferentes: **inferência** (magnitude, direção e incerteza das associações) e **previsão**
(erro em aparelhos fora da amostra).

## Dados

Planilha única e imutável em `dados/fonte/Projeto_Celulares.xlsx`: **915 versões de aparelhos**,
**666 modelos comerciais**, **18 fabricantes originais**, lançamentos de 2014 a 2025, preço
oficial de lançamento nos Estados Unidos.

A planilha original nunca é editada. Todo tratamento, ajuste, análise de robustez e figura é
produzido por código.

## Modelo principal

```text
log(preço) ~ marca (referência: Oppo)
           + faixa do processador (referência: intermediário)
           + log(RAM) + RAM informada como faixa
           + armazenamento (GB) + armazenamento não reportado
           + spline cúbica da câmera frontal (df = 4)
           + dobrável
```

A família nominal do chip não entra junto com a marca porque Apple e Bionic são perfeitamente
colineares. A inferência usa **erros padrão clusterizados** por `company_name | model_base`
(666 grupos para 915 linhas), porque versões do mesmo aparelho compartilham choques.

A escala logarítmica não é preferência estética: a assimetria do preço cai de 1,47 para 0,05, e
os coeficientes passam a ser lidos como diferenças percentuais.

## Validação

A validação cruzada é **GroupKFold com 5 pastas**, usando o mesmo agrupamento
`company_name | model_base`. Isso impede que a versão de 128 GB de um aparelho fique no treino
enquanto a de 256 GB do mesmo modelo fica no teste.

Para os modelos em log, a correção de *smearing* de Duan é estimada somente no treino de cada
pasta.

O **Random Forest** entra como benchmark preditivo, não como modelo principal. Os valores
**SHAP são calculados out-of-fold**: cada observação é explicada por uma floresta treinada sem
qualquer versão do mesmo modelo comercial.

## Robustez

- Benjamini–Hochberg para as 16 comparações de marca;
- preços convertidos para dólares constantes de 2025 pelo CPI-U;
- sensibilidade das duas linhas cuja RAM aparece como `8GB / 12GB`;
- análise restrita às linhas com armazenamento observado;
- comparação de formas funcionais por BIC;
- importância de permutação da Random Forest avaliada fora da amostra;
- SHAP out-of-fold.

SHAP descreve a função **preditiva** da floresta. Não é interpretado como efeito causal e não
substitui os coeficientes do modelo principal. O projeto é observacional: as expressões de
"efeito" são lidas como **associação condicional no modelo**, mantidas as demais
variáveis observadas.

## Reprodução

O que este repositório reproduz por código: os bancos derivados, as métricas e coeficientes, as
análises de robustez, a explicabilidade e todas as figuras.

### Ambiente

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

O arquivo `requirements-lock.txt` registra as versões efetivamente usadas na execução validada.
As figuras em R exigem `Rscript` com `ggplot2`.

### Pipeline completo

```bash
make tudo
```

Etapas separadas:

```bash
python scripts/preprocessar.py
python scripts/ajustar_modelo.py
python scripts/analises_complementares.py
python scripts/explicar_rf.py
Rscript scripts/gerar_figuras.R
python scripts/gerar_figuras_revisao.py
```

No Windows, sem `make`, execute os comandos acima em sequência dentro do ambiente virtual.

Cada etapa grava seus artefatos e pode ser reexecutada isoladamente, desde que a anterior já
tenha rodado.

## Estrutura

```text
dados/fonte/          planilha original, somente leitura
dados/processados/    bancos derivados do pré-processamento
dados/auxiliares/     séries auxiliares versionadas, como o CPI-U
dados/resultados/     coeficientes, métricas, robustez, FDR, SHAP
scripts/              tratamento, modelagem, robustez, explicabilidade
docs/                 documentação metodológica do pipeline
figuras/              figuras geradas em R e Python (PDF vetorial e PNG 300 dpi)
```

## O que dá para reproduzir

- o tratamento que transforma texto em variáveis analisáveis, a partir da planilha original;
- o ajuste do modelo principal e dos modelos de comparação;
- as métricas, os coeficientes e os intervalos;
- as análises de sensibilidade e o controle de múltiplas comparações;
- a explicabilidade preditiva;
- as figuras, em vetorial e em 300 dpi.
