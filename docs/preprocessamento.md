# Pré-processamento: determinantes do preço de lançamento de celulares

Este documento registra **cada decisão** do tratamento que gera a tabela usada no modelo. A planilha `dados/fonte/Projeto_Celulares.xlsx` é apenas lida, e as 915 linhas entram todas. A origem dela e as diferenças para a base pública estão em [dados/fonte](../dados/fonte/README.md).

Reprodução: `python3 scripts/preprocessar.py`

Arquivos gerados em `dados/processados/`:

| Arquivo | Conteúdo |
|---|---|
| `celulares_tratados.csv` | 915 linhas e 39 colunas: valores originais e variáveis derivadas |
| `celulares_modelo.csv` | 915 linhas, só colunas candidatas ao modelo |
| `mapeamento_processadores.csv` | As 217 strings de chip → família e faixa |
| `dicionario_variaveis.csv` | Código de cada coluna derivada |

---

## 1. Princípios (por que o tratamento é assim)

O objetivo do projeto é **entender o que acompanha o preço de lançamento em dólar**: ficha técnica e marca. O tratamento segue quatro regras:

1. **Não se descarta observação.** Tablet, dobrável, versões de 128/256/512 GB e erros de cadastro (ex.: iPhone 16 com A17) permanecem. O que muda de produto vira dummy ou fator, não filtro.
2. **Não se usa identificador como regressora.** `Model Name` tem 908 valores em 915 linhas. Dummy de modelo saturaria o ajuste. O nome é etiqueta; extraímos o que tem estrutura (storage, form factor).
3. **Cardinalidade alta vira mecanismo, não 200 dummies.** Processador (217 nomes, 55 com n = 1) e câmeras (91 grafias na traseira) são reduzidos ao que mais pesa no custo e no posicionamento de mercado (família/faixa do SoC; MP principal e número de módulos).
4. **Parse lê token com unidade, não “todo número da célula”.** Em `12MP / 4K`, o 4 não é um sensor de 4 MP. Extraímos apenas padrões `NMP`.

Nada disso é target encoding nem embedding: a análise precisa dizer *que item* da ficha acompanha o preço, com margem de erro.

---

## 2. O que explicitamente não foi feito

| Tentação | Motivo de recusar |
|---|---|
| Apagar tablets (101) ou dobráveis (38) | São parte do mercado das marcas. O formato entra como variável (`is_fold`), e a conta só com celulares comuns é um dos testes. |
| “Corrigir” iPhone 16 de A17 para A18 | Erro de cadastro da fonte. Documenta-se; não se reescreve o banco. |
| Imputar storage da Honor pela mediana | Missing 100% da marca = estrutural, não ao acaso. Dummy `storage_missing`. |
| Dummy das 217 strings de processador | 138 chips com n ≤ 3: o coeficiente estima ruído. |
| Dummy das 91 grafias de câmera traseira | Mesma lógica. |
| Dummy de `Model Name` | Quase um ID. |
| Z-score do preço | Padronizamos o *formato* (`USD 1,899` → 1899), não a escala da resposta. O modelo fala em dólar ou em log-dólar. |
| Converter polegadas para cm | Transformação linear (×2,54); só troca a unidade do coeficiente. Polegada é a unidade da indústria. |
| Converter mAh para Wh | Não há voltagem na base. |

---

## 3. Resposta: preço

**Decisão.** `price_usd` = valor numérico em dólares. `log_price` = ln(`price_usd`).

**Regra.** Remove-se o prefixo `USD`, a vírgula de milhar e interpreta-se ponto como decimal.

| Original | `price_usd` |
|---|---|
| `USD 799` | 799 |
| `USD 1,899` | 1899 |
| `USD 199.00` | 199 |
| `USD 374.90` | 374.90 |

**Por quê.** Três grafias na fonte; uma escala contínua. O log é a escala do modelo principal: preço é positivo e assimétrico (média 589, mediana 449, assimetria 1,47). No log a assimetria cai para 0,05 e o coeficiente lê-se como variação percentual aproximada. `price_usd` fica no arquivo para descritiva e para GLM Gamma na escala original, se for o caso.

Checagem: mínimo 79, máximo 2799, 915 valores finitos e positivos.

---

## 4. Contínuas “sujas”: peso, bateria, tela, RAM, ano

### 4.1 Peso: `weight_g`

Remove-se o sufixo `g` (`174g` → 174; `178.8g` → 178,8). Unidade: grama.

**Uso no modelo.** Derivada e disponível, mas **não entra junto** com tela, bateria e dummy de tablet. Peso × tela tem Pearson 0,98 (VIF da tela ≈ 32): as quatro medem o mesmo form factor. O controle de tamanho fica em `is_tablet` / `is_fold` (e, se necessário, *uma* das contínuas).

### 4.2 Bateria: `battery_mah`

Remove-se `mAh` e a vírgula de milhar (`3,600mAh` e `4400mAh` → 3600 e 4400). Mesma ressalva de colinearidade.

### 4.3 Tela: `screen_in`

**Decisão.** Primeiro número da string, em polegadas.

| Original | `screen_in` | Motivo |
|---|---|---|
| `6.7 inches` | 6,7 | Caso padrão |
| `6.7 inches (main), 2.7 inches (external)` | 6,7 | Tela útil / interna do dobrável |
| `7.8 inches (unfolded)` | 7,8 | Área aberta, a que o mercado cita |

Não se converte para cm (só reescala o coeficiente). Não se cria segunda coluna com a tela de capa: n pequeno e outro construto (capa ≠ painel principal).

### 4.4 RAM: `ram_gb` e `ram_dual`

A maior parte é `NGB`. Duas linhas Huawei (`P60 Pro`, `P60 Art`) vêm como `8GB / 12GB`.

**Decisão.** Se há `/`: `ram_gb` = missing e `ram_dual` = 1. Caso contrário, o número em GB (`1.5GB` → 1,5).

**Por quê.** Não há base para escolher 8 ou 12, nem para inventar 10 sem declarar. São 2/915. No modelo: RAM contínua + dummy de faixa, ou exclusão só dessa covariável nessas duas linhas (a observação em si permanece).

### 4.5 Ano: `year` e `year_c`

Inteiro 2014 a 2025. `year_c = year − 2024`.

**Por quê contínuo e não 11 dummies.** Os anos de cauda têm n minúsculo (2014: 2; 2016: 5; 2017: 9; 2015 não aparece na base); dummy nesses anos é instável. O papel do ano é **tendência de mix de mercado**, não “cada ano é um tipo de celular”. Centrar em 2024 deixa o intercepto interpretável (preço esperado no ano mais frequente da amostra).

---

## 5. `Model Name`: não entra no modelo

908 nomes distintos. Colocar o nome como fator seria um intercepto por aparelho.

**O que se extrai do nome (e só isso):**

### 5.1 Armazenamento: `storage_gb` e `storage_missing`

Sufixo `NGB` ou `NTB` no final do nome. 1 TB = 1024 GB (`iPad Pro 13-inch 2TB` → 2048).

- 763 linhas com storage parseável.
- **152 missing** (16,6%): Honor 91/91 (100%), Huawei 34/42, Infinix 23/55, OnePlus 3, Nokia 1.

**Por quê dummy de missing, e não imputação.** Na Honor a ausência é de *todas* as linhas da marca. Imputar pela mediana da amostra atribuiria storage de outras marcas a um fabricante que simplesmente não registrou o campo no nome. Missing estrutural entra como dummy; `storage_gb` fica vazio nessas linhas. O modelo pode usar as duas juntas (efeito do GB quando observado + deslocamento das marcas/linhas sem GB).

### 5.2 `model_base`

Nome sem o sufixo de storage. Serve para **agrupar versões** (iPhone 16 128/256/512 GB = o mesmo aparelho). 466 linhas pertencem a modelos com mais de um storage (210 modelos-base); são 459 se o agrupamento incluir a marca. Na modelagem: erro padrão clusterizado em `company_name + model_base`. Não é regressora de interesse.

### 5.3 “5G” no nome

**Não extraído para o modelo.** 143 linhas com “5G” no nome têm mediana de preço *menor* (US$ 340 vs 499): é sinal de faixa de entrada, não de premium. Incluir enviesaria o sinal.

---

## 6. Marca: `company_name` e `company_group`

18 marcas. Dummy/one-hot é o encoding correto nesta cardinalidade (não é caso de target encoding).

**Decisão extra.** `company_group` agrega **iQOO → Vivo** (3 linhas, todos tablets). iQOO é submarca da Vivo; n = 3 não sustenta dummy próprio.

A referência no ajuste é a Oppo, a mais frequente (n = 115). O prêmio de cada marca é medido contra a média das 17 marcas e não depende dessa escolha.

`company_name` original permanece para auditoria.

---

## 7. Processador: 217 strings → família + faixa

Dummy de 217 níveis é inválido: 55 chips aparecem uma vez; 138 têm n ≤ 3. Target encoding reciclaria o próprio preço e não diria *qual* hardware encarece.

**Decisão.** Duas derivadas, as duas com regra explícita (tabela completa em `mapeamento_processadores.csv`):

1. **`processor_family`**: fornecedor/linha do SoC (8 níveis).
2. **`processor_tier`**: faixa de mercado do componente (4 níveis).

Prefixos `Qualcomm` e `MediaTek` são o mesmo chip (`Snapdragon 8 Gen 2` = `Qualcomm Snapdragon 8 Gen 2`). `processor_norm` guarda a string já unificada, só para auditoria.

### 7.1 Família

| Família | n | Regra |
|---|---|---|
| Snapdragon | 364 | `Snapdragon` ou `MSM` |
| Dimensity | 209 | `Dimensity` (antes de Helio, para não cair em “MediaTek”) |
| Helio | 120 | Helio, `MediaTek Gxx`, `MediaTek MTxxxx` |
| Bionic | 97 | `Bionic` ou `A11` a `A17` / `A17 Pro` |
| Exynos | 47 | `Exynos` |
| Unisoc | 34 | Unisoc ou Spreadtrum |
| Kirin | 31 | `Kirin` |
| Tensor | 13 | `Tensor` |

`A17 Pro` não traz a palavra Bionic; a regra do prefixo `A1x` cobre. Nenhum chip ficou em “Outro”.

### 7.2 Faixa (`processor_tier`)

As linhas 8 / 7 / 6 / 4 da Qualcomm (e as equivalentes de MediaTek, Samsung e Huawei) são a divisão de mercado do próprio fabricante do chip. A regra olha só o nome da linha, **nunca o preço do aparelho**. Como as faixas de cada fabricante não são iguais, o topo de linha foi testado só com Snapdragon e o resultado se mantém ([modelo.md](modelo.md), seção 7).

| Faixa | n | Regra resumida |
|---|---|---|
| `flagship` | 364 | Bionic, Tensor; Snapdragon 8-series / 8 Elite / 8xx ≥ 835; Dimensity ≥ 9000; Exynos 2400/2200/990/9825/9810; Kirin 9000/9010/990 |
| `intermediario_alto` | 167 | Snapdragon 7-series (7 Gen, 7+, 7s, 7xx); Dimensity 8000 a 8999 e 1000 a 1999 (exceto 1080); Kirin 985/820 |
| `intermediario` | 198 | Snapdragon 6-series; Dimensity 6000 a 7999, 700 a 999 e **1080** (rebrand de intermediário, não de flagship 1xxx); Exynos 1380/1280 |
| `entrada` | 186 | Helio; Unisoc; Snapdragon 4-series / MSM; Exynos 850/9609/7570/7870; Kirin 710 |

**Exceção documentada:** Dimensity 1080 não segue a regra “1xxx = alto”. É intermediário conhecido (rebrand do 930); forçar 1080 para `intermediario_alto` seria erro de mecanismo.

Helio G90T/G99 ficam em `entrada`: são a linha de custo da MediaTek, mesmo quando “gamer” no marketing. Unisoc idem.

**Uso no modelo.** Só a faixa entra. A família se confunde com a marca (todo Apple é Bionic).

---

## 8. Câmeras

Não se criam 91 dummies. Também não se criam `cam1`…`cam4` com todo número da célula.

### 8.1 Regra geral de extração

Só entram tokens do tipo `NMP` ou `N.NMP`. `4K`, abertura (`f/1.8`) e `AF` não são megapixel.

### 8.2 Frontal: `front_mp`, `front_n` (e `front_4k` só para auditoria)

Quase sempre um sensor (901/915 com `front_n` = 1; 14 com 2).

| Original | `front_mp` | `front_n` | `front_4k` | Comentário |
|---|---|---|---|---|
| `12MP` | 12 | 1 | 0 | Padrão |
| `12MP / 4K` | 12 | 1 | 1 | 4K é vídeo, **não** segunda câmera. 36 iPhones. Parse ingênuo de dígitos leria 12 e 4. |
| `Dual 32MP` | 32 | 2 | 0 | Um token MP, mas `Dual` marca dois sensores. |
| `10MP, 4MP (UDC)` | 10 | 2 | 0 | UDC = segundo sensor (sob o display). Principal = maior MP. |
| `60MP + 8MP` | 60 | 2 | 0 | Dois módulos; principal = 60. |

**Por quê não `front_cam_1` e `front_cam_2`.** Só 14 duais. Uma contagem `front_n` basta. **`front_4k` não entra no modelo principal:** é quase um dummy de iPhone Pro; marca + família Bionic já cobrem.

### 8.3 Traseira: `back_mp_main` e `back_n`

Aqui “várias câmeras” faz sentido (1 a 4 módulos). O `+` separa sensores. O que determina custo é o **principal** e **quantos módulos ópticos de verdade** existem, não o 2 MP de profundidade/macro (142 linhas trazem um módulo de 2 MP, 166 tokens ao todo; a substring `2MP` aparece em 292 linhas, mas quase metade delas é `12MP`; item barato de marketing).

**Regras.**

1. Lista de todos os `NMP`.
2. `back_mp_main` = o **maior** MP (em `50MP + 2MP` o principal é 50).
3. `back_n_raw` = todos os tokens (diagnóstico).
4. `back_n` = tokens com **MP > 2**. Esse é o que entra no modelo.

| Original | `back_mp_main` | `back_n` | `back_n_raw` |
|---|---|---|---|
| `50MP` | 50 | 1 | 1 |
| `50MP + 2MP` | 50 | 1 | 2 |
| `64MP + 8MP + 2MP + 2MP` | 64 | 2 | 4 |
| `50MP (Main) + 50MP (Ultra-wide) + 50MP (Telephoto)` | 50 | 3 | 3 |
| `13MP (f/1.8, AF)` | 13 | 1 | 1 |

Distribuição de `back_n`: 1 → 597; 2 → 239; 3 → 79. (A crua era 513 / 259 / 125 / 18.)

**Dummies opcionais, cobertura baixa:** `back_has_telephoto` e `back_has_ultrawide` só valem 1 quando o *texto* cita o módulo (15 linhas com label de telephoto; 35 com ultra-wide). Sem label não inventamos ultrawide vs telephoto. **Não são o núcleo do modelo;** `back_mp_main` + `back_n` são.

Não se monta coluna “segunda câmera = 2 MP”: esse 2 MP não é o mesmo item que um telephoto de 48 MP.

---

## 9. Form factor: `is_fold`, `is_tablet`, `form_factor`

A base mistura celular, tablet e dobrável. Peso 135 a 732 g e tela 5 a 14,6" não são o mesmo mercado. A solução é **controlar**, não apagar.

**Prioridade:** dobrável > tablet > phone. Um Mate X2 de 8" unfolded **não** é tablet.

### 9.1 Dobrável: dicionário, não só a palavra “fold”

Procurar só `fold` ou `flip` no nome deixaria de fora aparelhos caros, como Mate XT e Magic V. A lista cobre:

- Samsung Z Fold / Z Flip (inclusive `Fold6` sem espaço)
- Motorola Razr
- Oppo Find N / Find N Flip
- Huawei P50 Pocket, Mate X2 / Xs 2 / X3 / X6 / XT
- Honor Magic V / Vs / V2 / V3 (não pega Magic5 nem MagicPad)
- Google Pixel 9 Pro Fold
- Tecno Phantom V Fold/Flip
- Infinix Zero Flip
- OnePlus Open
- Samsung W21 e W22, as versões chinesas do Z Fold2 e do Z Fold3
- a palavra `unfold` na tela

**Checagens.** Mate XT → foldable; MatePad → tablet (não casa com `Mate X`); Mate X2 (8,0" unfolded) → foldable, não tablet; iPad Mini 7,9" → tablet pelo nome.

Resultado: **38 dobráveis**, **101 tablets**, **776 celulares comuns**.

### 9.2 Tablet

Nome com iPad / Pad / Tab / Tablet / Xpad / Megapad / MagicPad / MatePad, **ou** tela ≥ 8" **desde que não seja fold**.

---

## 10. O que entra no modelo (arquivo `celulares_modelo.csv`)

```text
log_price ~ company_group + processor_tier
            + log_ram + ram_dual
            + storage_gb + storage_missing
            + spline(front_mp, 4 graus de liberdade) + is_fold
```

O erro-padrão é agrupado por `company_name + model_base` (666 grupos). As duas colunas estão no arquivo só para isso. As variáveis que não entram continuam em `celulares_tratados.csv`.

| Ficou fora | Motivo |
|---|---|
| `processor_family` (Bionic, Snapdragon e outras) | Repete a marca: os 97 Apple são os 97 Bionic. |
| `is_tablet` | Sem efeito além das outras variáveis (p = 0,37). A mediana de preço é igual à dos celulares comuns, US$ 429. |
| `year_c` | Sem tendência depois da ficha (p = 0,94). |
| `back_mp_main`, `back_n` | Sem efeito além da faixa do processador (p = 0,62 e 0,28). |
| `front_n`, `front_4k` | Só 14 aparelhos têm duas câmeras frontais, e o 4K quase só marca iPhone Pro. |
| `weight_g`, `screen_in`, `battery_mah` | Medem quase a mesma coisa. O que sobra de tamanho está em `is_fold`. |
| Preço sem log | A conta em dólares gera 7 preços negativos (mínimo de −US$ 165) e erro percentual médio de 28%, contra 19%. |

O BIC (menor é melhor) piora ao tirar qualquer bloco: 378 pontos sem a faixa do processador, 345 sem a marca, 156 sem a RAM, 120 sem o dobrável, 35 sem a câmera frontal e 29 sem o armazenamento. A exceção é `ram_dual`, que marca só as duas linhas da Huawei com RAM em faixa.

O maior VIF, medida de sobreposição entre variáveis, é 6,3, em `storage_missing`. Ele vem da Honor, que nunca informa o armazenamento.

---

## 11. Checagens automáticas (`scripts/preprocessar.py`)

O script recusa gravar o CSV se alguma falhar:

- 915 linhas (zero descarte)
- todo processador com família e faixa (`nao_classificado` = 0)
- 36 linhas `12MP / 4K` com `front_n = 1` e `front_mp = 12`
- `Dual 32MP` / `Dual 60MP` com `front_n = 2`
- Mate XT foldable; MatePad tablet; iPad Mini tablet; Z Fold, Mate X2, OnePlus Open, W21 e W22 dobráveis e não tablets
- preço min 79 / max 2799
- exatamente 2 linhas `ram_dual`


---

## 12. Limitação que o tratamento não resolve

O iPhone 16 permanece com A17 Bionic / A17 Pro na fonte. A família Bionic e a faixa flagship estão corretas *dado o cadastro*; o modelo de geração (A17 vs A18) não foi corrigido. Como a faixa seria a mesma, o resultado não muda.
