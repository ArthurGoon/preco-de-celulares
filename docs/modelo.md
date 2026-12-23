# Modelo: o que acompanha o preço de lançamento

Este documento explica as escolhas do modelo e os testes feitos. O resumo dos resultados está no [README](../README.md).

## 1. A conta

```text
log(preço) ~ marca
           + faixa do processador (entrada, intermediário, intermediário alto, topo de linha)
           + log(RAM) + RAM informada como faixa
           + armazenamento (GB) + armazenamento não informado
           + curva da câmera frontal (spline cúbica, 4 graus de liberdade)
           + dobrável
```

- **Logaritmo do preço.** Poucos aparelhos muito caros puxam a média (589 contra mediana de 449 dólares). No log, a assimetria cai de 1,47 para 0,05 e cada coeficiente vira uma diferença percentual. A mesma conta em dólares daria 7 preços negativos.
- **Faixa do processador, não o nome do chip.** São 217 nomes, e todo Apple usa chip próprio. A faixa vem da linha do fabricante, nunca do preço. As regras estão em [preprocessamento.md](preprocessamento.md).
- **Curva da câmera frontal.** Spline é uma curva suave, que pode subir e descer. O BIC, medida que equilibra ajuste e número de parâmetros (menor é melhor), é 17,6 pontos menor com ela do que com o log dos megapixels. Os coeficientes da curva não têm leitura isolada: ela aparece em `figuras/06_camera_frontal.png`.

O modelo descreve 88% da variação do log do preço nos dados em que foi ajustado.

## 2. Prêmio da marca

O prêmio é a distância entre a marca e a média das 17 marcas, com a mesma ficha técnica. Cada marca tem o mesmo peso nessa média, então o resultado não depende da marca usada como referência no ajuste nem de quantos aparelhos cada uma tem.

O preço sugerido no painel é o preço ajustado para uma marca média. Por isso a média (geométrica) de cobrado dividido por sugerido, dentro de uma marca, é o prêmio dela.

Um caminho mais simples seria ajustar o preço só pela ficha e olhar a sobra de cada marca. Ele subestima o prêmio: como todo Apple é topo de linha, parte do preço da Apple seria atribuída ao processador.

## 3. Margem de erro

- **Erro agrupado por modelo.** As versões de 128 GB e 256 GB do mesmo aparelho são parecidas. O erro-padrão é agrupado por marca e modelo (666 grupos em 915 linhas), o que também cobre a variância desigual dos resíduos.
- **Marcas pequenas.** O intervalo de cada marca usa a distribuição t com o número de modelos dela menos um. Nokia tem 7 modelos, Sony 9, Lenovo 10 e Xiaomi 12.
- **Várias comparações.** Os 17 testes passam pela correção de Benjamini-Hochberg a 5%, que limita a proporção de achados falsos. Ficam 11 marcas diferentes da média.

## 4. Quanto cada parte explica

O R² diz que parte da variação do log do preço o modelo explica. Aqui ele é medido em modelos de aparelho que ficaram fora do ajuste, na média de 10 divisões dos dados:

| Variáveis | R² fora da amostra |
|---|---:|
| Só a ficha técnica | 0,80 |
| Só a marca | 0,35 |
| As duas | 0,87 |

As partes não somam 100% porque ficha e marca andam juntas: algumas marcas só vendem aparelhos caros.

## 5. Previsão

Cinco famílias de modelo foram comparadas nas mesmas cinco divisões, sem separar versões do mesmo aparelho entre treino e teste.

| Modelo | Erro médio (US$) | Erro mediano |
|---|---:|---:|
| Random Forest | 100 | 12% |
| Regressão em log | 115 | 16% |
| Gama com ligação log | 115 | 16% |
| Regressão robusta (Huber) | 116 | 16% |
| Regressão em dólares | 135 | 23% |

A Random Forest é a melhor para prever, e a regressão, para explicar com margem de erro. Treinada com 612 versões lançadas até 2023 e testada nas 303 de 2024 e 2025, a floresta erra US$ 137 em média, com erro mediano de 21%.

## 6. O que a floresta usa para prever (SHAP)

SHAP divide cada previsão entre as variáveis. Cada aparelho é explicado por uma floresta que não viu nenhuma versão dele.

A faixa do processador move a previsão em US$ 266 na média. Depois vêm câmera frontal (58), RAM (44), dobrável (41), armazenamento (39) e marca (34).

A marca aparece baixa aqui porque a floresta reconhece marcas por outros caminhos. A câmera frontal de 12 MP, por exemplo, está em 75% dos aparelhos da Apple e em 67% dos da Sony. SHAP mostra o que o modelo usa, não o efeito de cada item. Para o efeito da marca vale a seção 2.

## 7. Testes de robustez

**Prêmio da marca.** Os cenários estão em `dados/resultados/sensibilidade_premio.csv`: sem RAM, sem câmera, em dólares de 2025, comparando só lançamentos do mesmo ano, só celulares comuns, só topo de linha, uma versão por modelo e com os preços conferidos em anúncios. Sony e Apple são as duas primeiras em todos. O prêmio da Apple vai de 37% (sem RAM) a 93% (só topo de linha).

**RAM.** Dobrar a RAM acompanha 38% a mais no preço entre aparelhos, mas só 13% entre versões do mesmo modelo. A RAM também marca a categoria do aparelho, então o número maior não é o custo da memória. No armazenamento a diferença é menor: 128 GB a mais acompanham 6% entre aparelhos e 5% dentro do mesmo modelo.

**Processador.** Só com chips Snapdragon (364 versões), o topo de linha custa 91% mais que o intermediário, com intervalo de 71% a 113%.

**Dados incompletos.** Duas versões da Huawei têm RAM "8GB / 12GB". Ler como 8, 10 ou 12 GB quase não muda nada. Só com as 763 versões que informam o armazenamento, o topo de linha custa 71% mais e o dobrável, 57%.

**Outras variáveis.** Tablet, ano, megapixels e número de câmeras traseiras não melhoram o modelo juntos (p = 0,41). Tela, bateria e peso medem quase a mesma coisa e também não mudam os resultados (`robustez_formatos.csv`).

**Forma das variáveis.** Log ou curva no armazenamento e curva na RAM têm BIC pior e erro igual (`forma_funcional.csv`).

## 8. Limites

- O desenho é observacional: os números são associações, não efeitos causais.
- O prêmio da marca inclui tudo o que a base não mede, como qualidade da tela e das câmeras, material, sistema e anos de atualização.
- Os preços vêm da base. A comparação com anúncios cobre 46 aparelhos, quase todos da Apple. Nos 13 que não bateram, a diferença mediana foi de 9%, e a maior, de 21%.
