# Modelo principal — determinantes do preço de lançamento

Laboratório de Estatística Aplicada 2026/2 · Projeto 1

Este documento registra a especificação final após a revisão metodológica.

## 1. Especificação final

```text
log(preço_usd) = marca (ref. Oppo)
               + faixa_do_chip (ref. intermediário)
               + log_ram + ram_dual
               + storage_gb + storage_missing
               + spline_cúbica(front_mp, df=4)
               + is_fold
               + ε
```

A inferência usa OLS com erro-padrão clusterizado em
`company_name | model_base`.

A câmera frontal deixou de entrar como `log_front_mp`. Na revisão de forma
funcional, a spline cúbica com quatro graus de liberdade reduziu o BIC de
195,33 para 177,01, enquanto o RMSE de GroupKFold permaneceu praticamente
inalterado: 174,69 para 174,75 dólares. Flagship, RAM e dobrável também
permaneceram estáveis. Isso favorece a spline como controle de forma
funcional sem alterar a conclusão substantiva.

Os coeficientes individuais da base spline não têm interpretação econômica
isolada. A relação da câmera é apresentada graficamente.

## 2. Inferência

Há heterocedasticidade, portanto os erros-padrão clássicos não são usados
para a inferência principal.

O bloco adicional:

```text
is_tablet + year_c + back_mp_main + back_n
```

é avaliado por Wald conjunto com a mesma matriz de covariância clusterizada
do modelo principal, além do BIC como critério complementar.

O desenho é observacional. Os coeficientes representam associações
condicionais, não efeitos causais.

## 3. Validação

A validação usa:

```text
GroupKFold(n_splits=5)
groups = company_name | model_base
```

Nenhuma versão de armazenamento de um mesmo modelo comercial aparece em
treino e teste simultaneamente.

Nos modelos em log, o fator de smearing é estimado somente no conjunto de
treino de cada fold.

As mesmas partições são usadas para:

- OLS em log;
- OLS em nível;
- GLM Gamma com ligação log;
- RLM de Huber;
- Random Forest.

## 4. Múltiplas comparações

Os 16 contrastes de marca contra Oppo recebem correção
Benjamini–Hochberg a 5%.

A análise distingue:

- valor-p nominal de cada contraste;
- valor-p ajustado pela FDR.

## 5. Suporte das marcas

A regressão possui 666 clusters no total. Algumas marcas, porém, são
sustentadas por poucos modelos comerciais próprios. Isso é tratado como
problema de **suporte esparso**, e não como se toda a matriz cluster-robusta
tivesse apenas 7, 9 ou 10 clusters.

`clusters_por_marca.csv` contém uma sensibilidade descritiva. O
`p_t_sensibilidade` não é uma correção CRVE formal e não substitui a
inferência clusterizada principal.

## 6. Sensibilidades

A revisão inclui:

- CPI-U e preços constantes de 2025;
- RAM `8GB / 12GB` avaliada como 8, 10 e 12 GB;
- complete cases de armazenamento;
- formas funcionais alternativas;
- importância de permutação da Random Forest out-of-fold;
- SHAP out-of-fold.

A inflação não muda a direção das conclusões centrais, mas pode mudar a
magnitude de alguns coeficientes. Por isso a análise compara explicitamente
a elasticidade nominal e em dólares constantes.

## 7. Random Forest e SHAP

A Random Forest é benchmark preditivo, não modelo inferencial principal.

SHAP é calculado out-of-fold. Cada observação é explicada por uma floresta
que não viu nenhum SKU do mesmo modelo comercial.

A média dos RMSEs dos cinco folds e o RMSE agregado de todas as previsões
OOF não precisam ser idênticos; a análise identifica explicitamente qual
medida está sendo usada.

## 8. Linguagem

Preferir:

- “associa-se a”;
- “diferença condicional”;
- “diferencial residual de marca”;
- “mantidas as demais variáveis observadas”.

O R² é proporção da **variação do logaritmo do preço** explicada pela
especificação, não porcentagem do preço explicada.
