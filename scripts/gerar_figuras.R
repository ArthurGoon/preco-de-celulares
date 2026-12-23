# Figuras da análise em R (ggplot2). As duas figuras de SHAP saem de scripts/explicar_rf.py.
#
#   Rscript scripts/gerar_figuras.R
#
# Lê dados/processados e dados/resultados e grava figuras/*.png, com as mesmas cores do painel:
# laranja = acima da média, verde = abaixo.

library(ggplot2)
library(dplyr)
library(scales)
library(grid)

args <- commandArgs(trailingOnly = FALSE)
arquivo <- grep("^--file=", args, value = TRUE)
raiz <- if (length(arquivo)) {
  # o R troca espaços por "~+~" no caminho do script
  caminho <- gsub("~+~", " ", sub("^--file=", "", arquivo), fixed = TRUE)
  normalizePath(file.path(dirname(caminho), ".."))
} else {
  normalizePath(".")
}
dir.create(file.path(raiz, "figuras"), showWarnings = FALSE)

TINTA    <- "#1f2421"
LEVE     <- "#5d645f"
LINHA    <- "#dfe1db"
CONTEXTO <- "#8a9087"
ACIMA    <- "#d9622b"
ABAIXO   <- "#0f8f84"
FONTE    <- if (any(grepl("Lato", system("fc-list : family", intern = TRUE)))) "Lato" else "sans"

tema <- theme_minimal(base_size = 11, base_family = FONTE) +
  theme(
    text               = element_text(colour = TINTA),
    panel.grid.minor   = element_blank(),
    panel.grid.major   = element_line(colour = LINHA, linewidth = 0.3),
    axis.title         = element_text(colour = LEVE, size = 10),
    axis.text.x        = element_text(colour = LEVE, size = 10),
    axis.text.y        = element_text(colour = TINTA, size = 10.5),
    plot.title         = element_text(face = "bold", size = 13),
    plot.subtitle      = element_text(colour = LEVE, size = 10.5, margin = margin(b = 8)),
    plot.title.position = "plot",
    legend.position    = "none",
    plot.background    = element_rect(fill = "white", colour = NA)
  )
sem_linhas <- theme(panel.grid.major.y = element_blank())

gravar <- function(p, nome, altura, largura = 7.6) {
  ggsave(file.path(raiz, "figuras", paste0(nome, ".png")), p,
         width = largura, height = altura, dpi = 200, bg = "white")
}
ler <- function(...) read.csv(file.path(raiz, "dados", ...), stringsAsFactors = FALSE, fileEncoding = "UTF-8")
dolar <- label_dollar(prefix = "US$ ", big.mark = ".", decimal.mark = ",", accuracy = 1)
pct <- function(x) paste0(ifelse(round(x) > 0, "+", ifelse(round(x) < 0, "\u2212", "")), abs(round(x)), "%")

# espalha os pontos na vertical conforme a concentração de preços
espalhar <- function(x, largura = 0.33, semente = 11) {
  set.seed(semente)
  if (length(x) < 3) return(rep(0, length(x)))
  dens <- density(x, n = 512)
  peso <- approx(dens$x, dens$y, xout = x, rule = 2)$y
  largura * (peso / max(peso))^0.55 * runif(length(x), -1, 1)
}

d <- ler("processados", "celulares_modelo.csv")
nomes_faixa <- c("De entrada", "Intermediário", "Intermediário alto", "Topo de linha")
d$faixa <- factor(d$processor_tier,
                  levels = c("entrada", "intermediario", "intermediario_alto", "flagship"),
                  labels = nomes_faixa)
coefs <- ler("resultados", "coefs_modelo_final.csv")
premio <- ler("resultados", "premio_marca.csv")
escala_preco <- scale_x_log10(labels = dolar, breaks = c(100, 200, 400, 800, 1600),
                              expand = expansion(mult = c(0.02, 0.15)))

# 01: por que o modelo usa o logaritmo do preço ---------------------------------------------------
assimetria <- function(x) mean((x - mean(x))^3) / mean((x - mean(x))^2)^1.5
virgula <- function(x) format(round(x, 2), nsmall = 2, decimal.mark = ",")
histograma <- function(x, titulo, eixo, escala) {
  ggplot(data.frame(x = x), aes(x)) +
    geom_histogram(bins = 32, fill = ABAIXO, colour = "white", linewidth = 0.3) +
    escala + labs(title = titulo, subtitle = paste("assimetria de", virgula(assimetria(x))), x = eixo, y = "versões") +
    tema + theme(panel.grid.major.x = element_blank())
}
a <- histograma(d$price_usd, "Preço em dólares", "US$", scale_x_continuous(labels = label_number(big.mark = ".", decimal.mark = ",")))
b <- histograma(d$log_price, "Logaritmo do preço", "log(US$)", scale_x_continuous())
png(file.path(raiz, "figuras", "01_distribuicao_preco.png"), width = 7.6, height = 2.9, units = "in", res = 200)
grid.newpage()
pushViewport(viewport(layout = grid.layout(1, 2)))
print(a, vp = viewport(layout.pos.col = 1))
print(b, vp = viewport(layout.pos.col = 2))
invisible(dev.off())

# 02: preço por marca, sem ajuste ------------------------------------------------------------------
marca <- d %>%
  group_by(company_group) %>%
  summarise(n = n(), q1 = quantile(price_usd, 0.25), mediana = median(price_usd),
            q3 = quantile(price_usd, 0.75), .groups = "drop") %>%
  arrange(mediana) %>%
  mutate(y = row_number())
pontos <- d %>%
  inner_join(marca[, c("company_group", "y")], by = "company_group") %>%
  group_by(company_group) %>%
  mutate(y = y + espalhar(log10(price_usd))) %>%
  ungroup()
p <- ggplot() +
  geom_point(data = pontos, aes(price_usd, y), colour = ABAIXO, alpha = 0.4, size = 1.7, stroke = 0) +
  geom_segment(data = marca, aes(x = q1, xend = q3, y = y, yend = y), colour = LEVE, linewidth = 1.6, alpha = 0.6) +
  geom_point(data = marca, aes(mediana, y), colour = TINTA, size = 2.6) +
  geom_text(data = marca, aes(3100, y, label = n), hjust = 0, size = 3.4, colour = LEVE, family = FONTE) +
  annotate("text", x = 3100, y = nrow(marca) + 0.9, label = "versões", hjust = 0.2, size = 3.4, colour = LEVE, family = FONTE) +
  escala_preco +
  scale_y_continuous(breaks = marca$y, labels = marca$company_group, expand = expansion(mult = c(0.01, 0.06))) +
  labs(title = "Preço de lançamento por marca", x = "Preço (escala logarítmica)", y = NULL,
       subtitle = "Cada ponto é uma versão. O ponto escuro é a mediana e a barra vai do 1º ao 3º quartil.") +
  tema + sem_linhas
gravar(p, "02_preco_por_marca", 5.4)

# 03: preço por faixa de processador ---------------------------------------------------------------
faixa <- d %>% group_by(faixa) %>% summarise(n = n(), mediana = median(price_usd), .groups = "drop") %>%
  mutate(y = as.numeric(faixa))
pontos <- d %>% group_by(faixa) %>% mutate(y = as.numeric(faixa) + espalhar(log10(price_usd), 0.28, 7)) %>% ungroup()
p <- ggplot() +
  geom_point(data = pontos, aes(price_usd, y), colour = ABAIXO, alpha = 0.4, size = 1.7, stroke = 0) +
  geom_point(data = faixa, aes(mediana, y), colour = TINTA, size = 3) +
  geom_text(data = faixa, aes(mediana, y + 0.42, label = dolar(mediana)), size = 3.6, fontface = "bold",
            colour = TINTA, family = FONTE) +
  geom_text(data = faixa, aes(3100, y, label = n), hjust = 0, size = 3.4, colour = LEVE, family = FONTE) +
  annotate("text", x = 3100, y = 4.55, label = "versões", hjust = 0.2, size = 3.4, colour = LEVE, family = FONTE) +
  escala_preco +
  scale_y_continuous(breaks = faixa$y, labels = faixa$faixa, expand = expansion(mult = c(0.03, 0.08))) +
  labs(title = "O preço sobe com a faixa do processador", x = "Preço (escala logarítmica)", y = NULL,
       subtitle = "Cada ponto é uma versão. O ponto escuro é a mediana.") +
  tema + sem_linhas
gravar(p, "03_preco_por_processador", 3.5)

# 04: associação de cada característica com o preço ------------------------------------------------
faixa_termo <- function(x) sprintf("C(processor_tier, Treatment('intermediario'))[T.%s]", x)
hw <- data.frame(
  termo = c(faixa_termo("flagship"), "is_fold", "log_ram", faixa_termo("intermediario_alto"), "storage_gb", faixa_termo("entrada")),
  rotulo = c("Processador topo de linha\n(contra intermediário)", "Dobrável\n(contra comum)", "Dobro de RAM",
             "Processador intermediário alto\n(contra intermediário)", "Mais 128 GB\nde armazenamento",
             "Processador de entrada\n(contra intermediário)"),
  mult = c(1, 1, log(2), 1, 128, 1)
) %>%
  inner_join(coefs, by = "termo") %>%
  mutate(est = 100 * expm1(coef_log * mult), lo = 100 * expm1(ic95_lo * mult), hi = 100 * expm1(ic95_hi * mult),
         rotulo = reorder(rotulo, est), cor = ifelse(est > 0, ACIMA, ABAIXO))
p <- ggplot(hw, aes(est, rotulo)) +
  geom_vline(xintercept = 0, colour = TINTA, linewidth = 0.4) +
  geom_segment(aes(x = lo, xend = hi, yend = rotulo), colour = hw$cor, linewidth = 1.4, alpha = 0.45) +
  geom_point(colour = hw$cor, size = 3.4) +
  geom_text(aes(x = ifelse(est > 0, hi + 3, lo - 3), label = pct(est), hjust = ifelse(est > 0, 0, 1)), size = 3.7, fontface = "bold", colour = TINTA, family = FONTE) +
  scale_x_continuous(labels = pct, breaks = c(-25, 0, 25, 50, 75), limits = c(-36, 102), expand = expansion(mult = 0.01)) +
  labs(title = "Diferença de preço ligada a cada característica", y = NULL,
       x = "Diferença de preço com o resto da ficha e a marca iguais",
       subtitle = "Ponto: estimativa. Faixa: intervalo de confiança de 95%.") +
  tema + sem_linhas
gravar(p, "04_caracteristicas", 3.9)

# 05: diferença de cada marca antes e depois de igualar a ficha técnica ----------------------------
pr <- premio %>%
  mutate(marca = reorder(marca, premio_pct),
         cor = ifelse(significativo_bh_5pct == "True", ifelse(premio_pct > 0, ACIMA, ABAIXO), CONTEXTO))
p <- ggplot(pr, aes(y = marca)) +
  geom_vline(xintercept = 0, colour = TINTA, linewidth = 0.4) +
  geom_segment(aes(x = ic95_lo, xend = ic95_hi, yend = marca), colour = pr$cor, linewidth = 1.6, alpha = 0.4) +
  geom_point(aes(x = sem_ajuste_pct), colour = CONTEXTO, fill = "white", shape = 21, size = 2.6, stroke = 0.9) +
  geom_point(aes(x = premio_pct), colour = pr$cor, size = 3.2) +
  geom_text(aes(x = 158, label = pct(premio_pct)), hjust = 1, size = 3.7, fontface = "bold", colour = TINTA, family = FONTE) +
  scale_x_continuous(labels = pct, breaks = c(-50, 0, 50, 100), limits = c(-66, 160), expand = expansion(mult = 0.01)) +
  labs(title = "Quanto cada marca cobra em relação à média das marcas", y = NULL,
       x = "Diferença para a média das 17 marcas",
       subtitle = paste("Círculo vazio: preço como está na tabela. Ponto cheio: aparelhos com a mesma ficha técnica,",
                        "com intervalo de confiança de 95%. Em cinza, diferenças que podem ser só acaso.", sep = "\n")) +
  tema + sem_linhas
gravar(p, "05_premio_por_marca", 5.6)

# 06: curva da câmera frontal ----------------------------------------------------------------------
cam <- ler("resultados", "efeito_camera_spline.csv")
p <- ggplot(cam, aes(front_mp, efeito_vs_16mp_pct)) +
  geom_hline(yintercept = 0, colour = TINTA, linewidth = 0.4) +
  geom_ribbon(aes(ymin = ic95_lo, ymax = ic95_hi), fill = ABAIXO, alpha = 0.18) +
  geom_line(colour = ABAIXO, linewidth = 1) +
  geom_rug(data = d, aes(x = front_mp), inherit.aes = FALSE, sides = "b", colour = LEVE, alpha = 0.25) +
  scale_y_continuous(labels = pct) +
  labs(title = "Câmera frontal e preço", x = "Resolução da câmera frontal (megapixels)",
       y = "Diferença para 16 MP",
       subtitle = "Curva do modelo com intervalo de 95%. Os traços embaixo mostram onde há aparelhos.") +
  tema
gravar(p, "06_camera_frontal", 3.4)

# 07: diagnóstico dos resíduos ---------------------------------------------------------------------
rs <- ler("resultados", "residuos_modelo.csv")
a <- ggplot(rs, aes(fitted_log, resid_log)) +
  geom_hline(yintercept = 0, colour = TINTA, linewidth = 0.4) +
  geom_point(colour = ABAIXO, alpha = 0.3, size = 1, stroke = 0) +
  geom_smooth(method = "loess", formula = y ~ x, se = FALSE, colour = ACIMA, linewidth = 0.8) +
  scale_y_continuous(labels = label_number(decimal.mark = ",")) +
  labs(title = "Resíduo e valor ajustado", x = "log(preço) ajustado", y = "resíduo") + tema
b <- ggplot(rs, aes(sample = resid_log)) +
  stat_qq(colour = ABAIXO, alpha = 0.35, size = 1) + stat_qq_line(colour = ACIMA, linewidth = 0.8) +
  scale_y_continuous(labels = label_number(decimal.mark = ",")) +
  labs(title = "Comparação com a normal", x = "quantil teórico", y = "quantil do resíduo") + tema
png(file.path(raiz, "figuras", "07_diagnostico.png"), width = 7.6, height = 3.1, units = "in", res = 200)
grid.newpage()
pushViewport(viewport(layout = grid.layout(1, 2)))
print(a, vp = viewport(layout.pos.col = 1))
print(b, vp = viewport(layout.pos.col = 2))
invisible(dev.off())

cat("OK: figuras 01 a 07 gravadas em figuras/\n")
