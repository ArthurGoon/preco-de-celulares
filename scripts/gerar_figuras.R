# Figuras do Projeto 1 (LEA 2026/2).
#
#   Rscript scripts/gerar_figuras.R
#
# Lê dados/processados e dados/resultados; grava figuras/*.pdf e *.png.
#
# Sistema visual: uma tinta escura, uma rampa fria ordinal para a faixa do
# chip, dois acentos opostos (prêmio / desconto) e tipografia Lato. As figuras
# são gravadas na largura do texto do relatório (6,45 in) para entrarem sem
# reescala. Nada de legenda dentro da imagem: isso vive na legenda do LaTeX.

library(ggplot2)
library(dplyr)
library(scales)
library(grid)

args <- commandArgs(trailingOnly = FALSE)
file_arg <- grep("^--file=", args, value = TRUE)
root <- if (length(file_arg)) {
  normalizePath(file.path(dirname(sub("^--file=", "", file_arg)), ".."))
} else {
  normalizePath(".")
}
dir.create(file.path(root, "figuras"), showWarnings = FALSE)

# ---------------------------------------------------------------------------
# Tokens do sistema visual
# ---------------------------------------------------------------------------

TINTA   <- "#111820"   # títulos e o dado principal
GRAFITE <- "#59636D"   # texto de eixo
SUAVE   <- "#9BA5AE"   # anotações discretas
GRADE   <- "#EBEFF2"   # grades
BORDA   <- "#D6DDE3"   # molduras
AZUL    <- "#1B5079"   # cor principal
QUENTE  <- "#BF5B3F"   # prêmio / acima do esperado
FRIO    <- "#2E7D6C"   # desconto / abaixo do esperado

# Rampa ordinal fria: entrada -> flagship (perceptualmente ordenada e legível
# em pontos pequenos)
RAMPA <- c(
  "Entrada"            = "#9FC2D8",
  "Intermediário"      = "#6E9CBB",
  "Intermediário alto" = "#3F76A0",
  "Flagship"           = "#1B5079"
)

FONTE <- "Lato"
W     <- 6.45          # largura do texto do relatório, em polegadas

tema <- function(base = 9) {
  theme_minimal(base_size = base, base_family = FONTE) +
    theme(
      panel.grid.minor   = element_blank(),
      panel.grid.major   = element_line(colour = GRADE, linewidth = 0.25),
      axis.title         = element_text(colour = GRAFITE, size = base * 0.90,
                                        margin = margin(t = 5)),
      axis.text          = element_text(colour = GRAFITE, size = base * 0.86),
      axis.ticks         = element_blank(),
      axis.line          = element_blank(),
      plot.title         = element_text(colour = TINTA, face = "bold",
                                        size = base * 1.02,
                                        margin = margin(b = 1), hjust = 0),
      plot.subtitle      = element_text(colour = GRAFITE, size = base * 0.86,
                                        margin = margin(b = 6), hjust = 0),
      plot.caption       = element_text(colour = SUAVE, size = base * 0.76,
                                        hjust = 0, margin = margin(t = 5)),
      legend.position    = "none",
      plot.margin        = margin(6, 10, 4, 4),
      panel.background   = element_rect(fill = "white", colour = NA),
      plot.background    = element_rect(fill = "white", colour = NA)
    )
}

salvar <- function(p, nome, w = W, h = 4.4) {
  ggsave(file.path(root, "figuras", paste0(nome, ".pdf")), p,
         width = w, height = h, device = cairo_pdf)
  ggsave(file.path(root, "figuras", paste0(nome, ".png")), p,
         width = w, height = h, dpi = 300, bg = "white")
}

if (!isTRUE(capabilities("cairo"))) {
  salvar <- function(p, nome, w = W, h = 4.4) {
    ggsave(file.path(root, "figuras", paste0(nome, ".pdf")), p, width = w, height = h)
    ggsave(file.path(root, "figuras", paste0(nome, ".png")), p,
           width = w, height = h, dpi = 300, bg = "white")
  }
}

# painel composto por viewports; larguras/alturas em npc
painel <- function(..., widths = NULL, heights = NULL, ncol = 1, nrow = 1) {
  plots <- list(...)
  grid.newpage()
  pushViewport(viewport(layout = do.call(
    grid.layout,
    c(list(nrow = nrow, ncol = ncol),
      if (!is.null(widths))  list(widths  = unit(widths,  "npc")),
      if (!is.null(heights)) list(heights = unit(heights, "npc")))
  )))
  for (i in seq_along(plots)) {
    r <- ceiling(i / ncol)
    cc <- if (i %% ncol == 0) ncol else i %% ncol
    print(plots[[i]], vp = viewport(layout.pos.row = r, layout.pos.col = cc))
  }
}

moeda <- dollar_format(prefix = "US$ ", big.mark = ".", decimal.mark = ",",
                       accuracy = 1)
pct   <- function(x) paste0(formatC(x, format = "f", digits = 0, decimal.mark = ","), "%")
pct1  <- function(x) paste0(formatC(x, format = "f", digits = 1, decimal.mark = ","), "%")

# deslocamento vertical proporcional à densidade local (sina strip)
sina <- function(x, largura = 0.34, seed = 11) {
  set.seed(seed)
  if (length(x) < 3) return(rep(0, length(x)))
  dd <- density(x, n = 512)
  dx <- approx(dd$x, dd$y, xout = x, rule = 2)$y
  dx <- dx / max(dx)
  largura * dx^0.55 * runif(length(x), -1, 1)
}

# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------

d <- read.csv(file.path(root, "dados/processados/celulares_modelo.csv"),
              stringsAsFactors = FALSE, fileEncoding = "UTF-8")
d$ram_gb[is.na(d$ram_gb)] <- 10
d$storage_gb[is.na(d$storage_gb)] <- 0
d$processor_tier <- factor(
  d$processor_tier,
  levels = c("entrada", "intermediario", "intermediario_alto", "flagship"),
  labels = c("Entrada", "Intermediário", "Intermediário alto", "Flagship")
)

cf <- read.csv(file.path(root, "dados/resultados/coefs_modelo_final.csv"),
               stringsAsFactors = FALSE, fileEncoding = "UTF-8")
trat <- read.csv(file.path(root, "dados/processados/celulares_tratados.csv"),
                 stringsAsFactors = FALSE, fileEncoding = "UTF-8")

# ===========================================================================
# Fig 1 — por que o modelo vive no logaritmo
# ===========================================================================

h1 <- hist(d$price_usd, breaks = 34, plot = FALSE)
h1d <- data.frame(xmin = head(h1$breaks, -1), xmax = h1$breaks[-1],
                  y = h1$counts)
h1d$meio <- (h1d$xmin + h1d$xmax) / 2

p1a <- ggplot(h1d, aes(xmin = xmin, xmax = xmax, ymin = 0, ymax = y)) +
  geom_rect(aes(fill = meio), colour = "white", linewidth = 0.18) +
  scale_fill_gradient(low = "#C9DEEB", high = AZUL, guide = "none") +
  annotate("segment", x = 449, xend = 449, y = 0, yend = max(h1d$y) * 0.97,
           colour = TINTA, linewidth = 0.45, linetype = "22") +
  annotate("text", x = 449, y = max(h1d$y) * 1.03, label = "mediana\nUS$ 449",
           colour = TINTA, size = 2.5, fontface = "bold", vjust = 0, lineheight = 0.95) +
  annotate("segment", x = 589, xend = 589, y = 0, yend = max(h1d$y) * 0.60,
           colour = QUENTE, linewidth = 0.45) +
  annotate("text", x = 640, y = max(h1d$y) * 0.62, label = "média\nUS$ 589",
           colour = QUENTE, size = 2.4, hjust = 0, vjust = 0, lineheight = 0.95) +
  annotate("text", x = 2400, y = max(h1d$y) * 0.30,
           label = "assimetria 1,47", colour = SUAVE, size = 2.6,
           fontface = "italic", hjust = 1) +
  scale_x_continuous(labels = moeda, expand = expansion(mult = c(0.01, 0.02))) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.14))) +
  labs(x = "Preço de lançamento (USD)", y = "Aparelhos",
       title = "A. Na escala original", subtitle = "cauda longa à direita") +
  tema() + theme(panel.grid.major.x = element_blank())

h2 <- hist(d$log_price, breaks = 34, plot = FALSE)
h2d <- data.frame(xmin = head(h2$breaks, -1), xmax = h2$breaks[-1],
                  y = h2$counts)
h2d$meio <- (h2d$xmin + h2d$xmax) / 2

p1b <- ggplot(h2d, aes(xmin = xmin, xmax = xmax, ymin = 0, ymax = y)) +
  geom_rect(aes(fill = meio), colour = "white", linewidth = 0.18) +
  scale_fill_gradient(low = "#C9DEEB", high = AZUL, guide = "none") +
  annotate("text", x = 7.9, y = max(h2d$y) * 0.92,
           label = "assimetria 0,05", colour = SUAVE, size = 2.6,
           fontface = "italic", hjust = 1) +
  scale_x_continuous(expand = expansion(mult = c(0.01, 0.02))) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.14))) +
  labs(x = "log(preço em USD)", y = NULL,
       title = "B. Na escala do modelo", subtitle = "quase simétrica") +
  tema() + theme(panel.grid.major.x = element_blank())

fig1 <- function() {
  grid.newpage()
  pushViewport(viewport(layout = grid.layout(
    1, 3, widths = unit(c(0.45, 0.10, 0.45), "npc"))))
  print(p1a, vp = viewport(layout.pos.col = 1))
  pushViewport(viewport(layout.pos.col = 2))
  grid.lines(x = unit(c(0.08, 0.80), "npc"), y = unit(c(0.5, 0.5), "npc"),
             arrow = arrow(length = unit(0.10, "npc"), type = "closed"),
             gp = gpar(col = GRAFITE, lwd = 1.1))
  grid.text("log", x = unit(0.44, "npc"), y = unit(0.60, "npc"),
            gp = gpar(col = TINTA, cex = 0.85, fontfamily = FONTE, fontface = "bold"))
  popViewport()
  print(p1b, vp = viewport(layout.pos.col = 3))
}
cairo_pdf(file.path(root, "figuras/fig01_distribuicao_preco.pdf"), width = W, height = 2.2)
fig1(); dev.off()
png(file.path(root, "figuras/fig01_distribuicao_preco.png"),
    width = W, height = 1.85, units = "in", res = 300, bg = "white")
fig1(); dev.off()

# ===========================================================================
# Fig 2 — marca: a distribuição inteira, não só a mediana
# ===========================================================================

marca <- d %>%
  group_by(company_group) %>%
  summarise(n = n(),
            q1 = quantile(price_usd, 0.25),
            med = median(price_usd),
            q3 = quantile(price_usd, 0.75),
            .groups = "drop") %>%
  arrange(med) %>%
  mutate(company_group = factor(company_group, levels = company_group))

d2 <- d %>%
  mutate(company_group = factor(company_group, levels = levels(marca$company_group))) %>%
  group_by(company_group) %>%
  mutate(y = as.numeric(company_group) + sina(log10(price_usd))) %>%
  ungroup()
marca$y <- as.numeric(marca$company_group)

p2 <- ggplot() +
  annotate("segment", x = 449, xend = 449, y = 0.4, yend = nrow(marca) + 0.6,
           colour = BORDA, linewidth = 0.4, linetype = "22") +
  geom_point(data = d2, aes(x = price_usd, y = y),
             colour = AZUL, alpha = 0.40, size = 0.6, stroke = 0) +
  geom_segment(data = marca, aes(x = q1, xend = q3, y = y, yend = y),
               colour = GRAFITE, linewidth = 1.5, lineend = "round", alpha = 0.55) +
  geom_point(data = marca, aes(x = med, y = y), colour = TINTA, size = 1.9) +
  geom_text(data = marca, aes(x = 3050, y = y, label = paste0("n = ", n)),
            hjust = 0, size = 2.4, colour = SUAVE) +
  annotate("text", x = 449, y = nrow(marca) + 0.85, label = "mediana da amostra",
           colour = GRAFITE, size = 2.4, hjust = 0.5) +
  scale_x_log10(labels = moeda, breaks = c(100, 200, 400, 800, 1600, 2800),
                expand = expansion(mult = c(0.02, 0.18))) +
  scale_y_continuous(breaks = marca$y, labels = marca$company_group,
                     expand = expansion(mult = c(0.01, 0.05))) +
  labs(x = "Preço de lançamento (USD, escala logarítmica)", y = NULL,
       title = "Cada ponto é um aparelho; a barra escura, o intervalo interquartil",
       caption = "915 aparelhos. Ordenados pelo preço mediano.") +
  tema() + theme(panel.grid.major.y = element_blank(),
                 panel.grid.major.x = element_line(colour = GRADE, linewidth = 0.25))
salvar(p2, "fig02_mediana_marca", h = 4.6)

# ===========================================================================
# Fig 3 — a faixa do chip já ordena o preço cru
# ===========================================================================

d3 <- d %>%
  group_by(processor_tier) %>%
  mutate(y = as.numeric(processor_tier) + sina(log10(price_usd), largura = 0.30,
                                               seed = 7)) %>%
  ungroup()
t3 <- d %>%
  group_by(processor_tier) %>%
  summarise(n = n(), med = median(price_usd), .groups = "drop") %>%
  mutate(y = as.numeric(processor_tier))

p3 <- ggplot() +
  geom_point(data = d3, aes(x = price_usd, y = y, colour = processor_tier),
             alpha = 0.55, size = 0.55, stroke = 0) +
  geom_point(data = t3, aes(x = med, y = y), colour = TINTA, size = 2.3) +
  geom_text(data = t3, aes(x = med, y = y + 0.30, label = moeda(med)),
            size = 2.5, colour = TINTA, fontface = "bold") +
  geom_text(data = t3, aes(x = 2900, y = y, label = paste0("n = ", n)),
            hjust = 0, size = 2.3, colour = SUAVE) +
  scale_colour_manual(values = RAMPA) +
  scale_x_log10(labels = moeda, breaks = c(100, 200, 400, 800, 1600, 2800),
                expand = expansion(mult = c(0.02, 0.16))) +
  scale_y_continuous(breaks = t3$y, labels = t3$processor_tier,
                     expand = expansion(mult = c(0.03, 0.08))) +
  labs(x = "Preço de lançamento (USD, escala logarítmica)", y = NULL,
       title = "O preço sobe de forma monótona com a faixa do processador",
       caption = "O ponto escuro marca a mediana de cada faixa.") +
  tema() + theme(panel.grid.major.y = element_blank())
salvar(p3, "fig03_preco_faixa_soc", h = 2.9)

# ===========================================================================
# Fig 4 — floresta dos efeitos de hardware e formato
# ===========================================================================

rot <- c(
  "C(processor_tier, Treatment('intermediario'))[T.flagship]"            = "Chip flagship",
  "C(processor_tier, Treatment('intermediario'))[T.intermediario_alto]"  = "Chip intermediário alto",
  "C(processor_tier, Treatment('intermediario'))[T.entrada]"             = "Chip de entrada",
  "is_fold"      = "Dobrável",
  "log_ram"      = "RAM (dobrar)",
  "storage_gb"   = "Armazenamento",
  "storage_missing" = "Armazenamento não reportado",
  "log_front_mp" = "Câmera frontal (dobrar)",
  "ram_dual"     = "RAM informada como faixa"
)
# escalas legíveis: RAM por GB, storage por 128 GB, frontal por 10 MP
esc <- c(ram_gb = 1, storage_gb = 128, storage_missing = 1, front_mp = 10,
         is_fold = 1, storage_128 = 1)
st <- cf[cf$termo == "storage_gb", ]

hw <- data.frame(
  termo = names(rot),
  stringsAsFactors = FALSE
)
hw$rotulo <- rot[hw$termo]
# escalas legíveis: storage por 128 GB; as duas contínuas em log, por dobra
hw$mult <- ifelse(hw$termo == "storage_gb", 128,
           ifelse(hw$termo %in% c("log_ram", "log_front_mp"), log(2), 1))
hw$unid <- c("vs. intermediário", "vs. intermediário", "vs. intermediário",
             "vs. não dobrável", "por dobra", "por 128 GB",
             "nome sem GB/TB", "por dobra", "duas linhas Huawei")
hw <- merge(hw, cf[, c("termo", "coef_log", "ic95_lo", "ic95_hi", "p")],
            by = "termo", sort = FALSE)
hw$pct    <- 100 * (exp(hw$coef_log * hw$mult) - 1)
hw$pct_lo <- 100 * (exp(hw$ic95_lo * hw$mult) - 1)
hw$pct_hi <- 100 * (exp(hw$ic95_hi * hw$mult) - 1)

cor_hw <- c("Chip flagship" = "#1B5079",
            "Chip intermediário alto" = "#3F76A0",
            "Chip de entrada" = "#6E9CBB",
            "Dobrável" = QUENTE)
hw$cor <- ifelse(hw$rotulo %in% names(cor_hw), cor_hw[hw$rotulo], AZUL)
hw$rotulo <- factor(hw$rotulo, levels = hw$rotulo[order(hw$pct)])

p4 <- ggplot(hw, aes(x = pct, y = rotulo)) +
  annotate("rect", xmin = -30, xmax = 0, ymin = -Inf, ymax = Inf,
           fill = "#F2F6F9") +
  geom_vline(xintercept = 0, colour = GRAFITE, linewidth = 0.4) +
  geom_segment(aes(x = pct_lo, xend = pct_hi, y = rotulo, yend = rotulo),
               colour = hw$cor, linewidth = 1.0, lineend = "round", alpha = 0.45) +
  geom_point(colour = hw$cor, size = 2.6) +
  geom_text(aes(label = pct(x = pct)), x = 108, hjust = 0, size = 2.9,
            colour = TINTA, fontface = "bold") +
  scale_x_continuous(labels = function(x) pct(x), limits = c(-30, 132),
                     breaks = c(-25, 0, 25, 50, 75)) +
  labs(x = "Variação percentual no preço, com IC de 95%", y = NULL,
       title = "Hardware e formato: o que move o preço",
       subtitle = "Cada barra é um intervalo de confiança; o ponto, a estimativa") +
  tema() + theme(panel.grid.major.y = element_blank())
salvar(p4, "fig04_forest_hardware", h = 2.2)

# ===========================================================================
# Fig 5 — o prêmio de marca que sobra depois do hardware (lollipop divergente)
# ===========================================================================

mb <- cf[grepl("company_group", cf$termo), ]
mb$rotulo <- gsub(".*\\[T\\.", "", mb$termo)
mb$rotulo <- gsub("\\]", "", mb$rotulo)
mb <- rbind(mb[, c("rotulo", "pct", "pct_lo", "pct_hi", "p")],
            data.frame(rotulo = "Oppo", pct = 0, pct_lo = NA, pct_hi = NA, p = NA))
mb <- merge(mb, marca[, c("company_group", "n")],
            by.x = "rotulo", by.y = "company_group", all.x = TRUE)
mb$sig <- ifelse(is.na(mb$p), "ref", ifelse(mb$p < 0.05, "sim", "nao"))
mb$cor <- ifelse(mb$rotulo == "Oppo", SUAVE,
          ifelse(mb$pct > 0, QUENTE, FRIO))
mb$rotulo <- factor(mb$rotulo, levels = mb$rotulo[order(mb$pct)])

p5 <- ggplot(mb, aes(x = pct, y = rotulo)) +
  annotate("rect", xmin = -Inf, xmax = 0, ymin = -Inf, ymax = Inf,
           fill = GRADE, alpha = 0.45) +
  geom_vline(xintercept = 0, colour = GRAFITE, linewidth = 0.4) +
  geom_segment(aes(x = 0, xend = pct, y = rotulo, yend = rotulo),
               colour = mb$cor, linewidth = 0.85, lineend = "round", alpha = 0.5) +
  geom_point(aes(shape = sig), colour = mb$cor, size = 2.4, fill = "white",
             stroke = 1.0) +
  geom_text(aes(label = paste0(ifelse(pct > 0, "+", ""), pct(x = pct))),
            x = 128, hjust = 0, size = 2.7, colour = TINTA, fontface = "bold") +
  geom_text(aes(label = paste0("n = ", n)), x = 158, hjust = 0, size = 2.3,
            colour = SUAVE, na.rm = TRUE) +
  scale_shape_manual(values = c(ref = 16, sim = 16, nao = 1)) +
  scale_x_continuous(labels = function(x) pct(x), limits = c(-40, 200),
                     breaks = c(-25, 0, 25, 50, 75, 100)) +
  labs(x = "Prêmio percentual sobre a Oppo, com IC de 95%", y = NULL,
       title = "Depois de igualar o hardware, ainda sobra marca",
       subtitle = "Ponto cheio: significativo a 5%. Círculo vazio: não distinguível de zero.") +
  tema() + theme(panel.grid.major.y = element_blank())
salvar(p5, "fig05_forest_marca", h = 4.0)

# ===========================================================================
# Fig 6 — o modelo traduzido em dólares (escada de preços)
# ===========================================================================

getb <- function(term) cf$coef_log[cf$termo == term]
# A Figura 6 final é sobrescrita por gerar_figuras_revisao.py.
# Aqui neutralizamos o termo antigo para manter este script executável.
base <- getb("Intercept") + getb("log_ram") * log(8) + getb("storage_gb") * 128

tiers <- data.frame(
  eixo = c("Entrada", "Intermediário", "Intermediário alto", "Flagship"),
  add = c(getb("C(processor_tier, Treatment('intermediario'))[T.entrada]"), 0,
          getb("C(processor_tier, Treatment('intermediario'))[T.intermediario_alto]"),
          getb("C(processor_tier, Treatment('intermediario'))[T.flagship]")),
  grupo = "Faixa do processador", stringsAsFactors = FALSE
)
tiers$preco <- exp(base + tiers$add)
# degrau composto: flagship + dobrável
fold_row <- data.frame(eixo = "Flagship + dobrável",
                       add = getb("C(processor_tier, Treatment('intermediario'))[T.flagship]") +
                             getb("is_fold"),
                       grupo = "Faixa do processador", stringsAsFactors = FALSE)
fold_row$preco <- exp(base + fold_row$add)
tiers <- rbind(tiers, fold_row)
tiers$eixo <- factor(tiers$eixo, levels = tiers$eixo)

marcas_n <- c("Infinix", "Realme", "Xiaomi", "Oppo", "Samsung", "Apple", "Sony")
add_m <- sapply(marcas_n, function(m) {
  if (m == "Oppo") return(0)
  getb(paste0("C(company_group, Treatment('Oppo'))[T.", m, "]"))
})
mar <- data.frame(eixo = marcas_n, add = as.numeric(add_m),
                  grupo = "Marca (mesmo hardware)", stringsAsFactors = FALSE)
mar$preco <- exp(base + mar$add)
mar <- mar[order(mar$preco), ]
mar$eixo <- factor(mar$eixo, levels = mar$eixo)

escada <- function(dd, titulo = "", legenda = "") {
  dd$y <- as.numeric(dd$eixo)
  dd$ymin <- dd$y - 0.28
  dd$ymax <- dd$y + 0.28
  p <- ggplot(dd)
  if (nrow(dd) > 1) {
    seg <- data.frame(x = head(dd$preco, -1), xend = dd$preco[-1],
                      y = head(dd$y, -1) + 0.28, yend = dd$y[-1] - 0.28)
    p <- p + geom_segment(data = seg, aes(x = x, xend = xend, y = y, yend = yend),
                          colour = SUAVE, linewidth = 0.3, linetype = "22",
                          inherit.aes = FALSE)
  }
  p +
    geom_rect(aes(xmin = 0, xmax = preco, ymin = ymin, ymax = ymax, fill = preco),
              colour = NA) +
    scale_fill_gradient(low = "#DCE9F1", high = AZUL, guide = "none") +
    geom_text(aes(x = preco, y = y, label = moeda(preco)), hjust = -0.06,
              size = 2.7, colour = TINTA, fontface = "bold") +
    scale_x_continuous(labels = moeda, expand = expansion(mult = c(0, 0.28))) +
    scale_y_continuous(breaks = dd$y, labels = dd$eixo,
                       expand = expansion(mult = c(0.09, 0.09))) +
    labs(x = "Preço previsto de lançamento (USD)", y = NULL,
         title = titulo, caption = legenda) +
    tema() + theme(panel.grid.major.y = element_blank())
}

p6a <- escada(tiers, titulo = "Faixa do processador",
              legenda = "Aparelho-tipo: 8 GB de RAM, 128 GB, 16 MP, marca Oppo.")
p6b <- escada(mar, titulo = "Marca, com o hardware igualado")

fig6 <- function() {
  grid.newpage()
  pushViewport(viewport(layout = grid.layout(
    2, 1, heights = unit(c(0.55, 0.45), "npc"))))
  print(p6a, vp = viewport(layout.pos.row = 1))
  print(p6b, vp = viewport(layout.pos.row = 2))
}
cairo_pdf(file.path(root, "figuras/fig06_cenario_ceteris_paribus.pdf"), width = W, height = 3.7)
fig6(); dev.off()
png(file.path(root, "figuras/fig06_cenario_ceteris_paribus.png"),
    width = W, height = 3.7, units = "in", res = 300, bg = "white")
fig6(); dev.off()

# ===========================================================================
# Fig 7 — a marca antes e depois de igualar o hardware (slope chart)
# ===========================================================================

sl <- mb[mb$rotulo != "Oppo", ]
sl$rotulo <- as.character(sl$rotulo)
op <- marca[marca$company_group == "Oppo", ]
sl <- merge(sl, marca[, c("company_group", "med")],
            by.x = "rotulo", by.y = "company_group")
sl <- rbind(sl, data.frame(rotulo = "Oppo", pct = 0, pct_lo = NA, pct_hi = NA,
                           p = NA, n = op$n, sig = "ref", cor = SUAVE,
                           med = op$med))

# Posição no ranking: 1 = mais caro (esquerda) / maior prêmio (direita).
# O ranking evita rótulos sobrepostos, que a escala contínua produzia.
sl$r_antes  <- rank(-sl$med, ties.method = "first")
sl$r_depois <- rank(-sl$pct, ties.method = "first")
# Mesma semântica de cor da fig05: terracota = prêmio, verde = desconto.
# O reordenamento aparece na inclinação das linhas, não na cor.
sl$cor7 <- ifelse(sl$pct > 5, QUENTE, ifelse(sl$pct < -5, FRIO, SUAVE))
n_b <- nrow(sl)

p7 <- ggplot(sl) +
  annotate("segment", x = 0, xend = 0, y = 0.7, yend = n_b + 0.3,
           colour = BORDA, linewidth = 0.5) +
  annotate("segment", x = 1, xend = 1, y = 0.7, yend = n_b + 0.3,
           colour = BORDA, linewidth = 0.5) +
  geom_segment(aes(x = 0, xend = 1, y = r_antes, yend = r_depois),
               colour = sl$cor7, linewidth = 0.8, alpha = 0.85) +
  geom_point(aes(x = 0, y = r_antes), colour = GRAFITE, size = 1.7) +
  geom_point(aes(x = 1, y = r_depois), colour = sl$cor7, size = 2.0) +
  geom_text(aes(x = -0.05, y = r_antes, label = rotulo),
            hjust = 1, size = 2.4, colour = GRAFITE) +
  geom_text(aes(x = 1.05, y = r_depois,
                label = paste0(ifelse(pct > 0, "+", ""), pct(x = pct))),
            hjust = 0, size = 2.4, colour = sl$cor7, fontface = "bold") +
  annotate("text", x = 0, y = -0.55, label = "Preço mediano observado",
           size = 2.7, colour = TINTA, fontface = "bold") +
  annotate("text", x = 1, y = -0.55, label = "Prêmio depois do hardware",
           size = 2.7, colour = TINTA, fontface = "bold") +
  scale_x_continuous(limits = c(-0.44, 1.26), expand = c(0, 0)) +
  scale_y_reverse(limits = c(n_b + 1.0, -1.0), expand = c(0, 0)) +
  labs(title = "Controlar o hardware reordena as marcas",
       caption = "Cada linha liga a posição da marca no ranking de preço bruto e no ranking de prêmio depois de igualar RAM, armazenamento, chip, câmera e formato.") +
  theme_void(base_family = FONTE) +
  theme(plot.title = element_text(colour = TINTA, face = "bold", size = 9.5,
                                  hjust = 0, margin = margin(b = 8)),
        plot.caption = element_text(colour = SUAVE, size = 6.9, hjust = 0,
                                    margin = margin(t = 8)),
        plot.margin = margin(12, 14, 6, 6),
        plot.background = element_rect(fill = "white", colour = NA))
salvar(p7, "fig07_marca_antes_depois", h = 2.8)

# ===========================================================================
# Fig 8 (apêndice) — diagnóstico dos resíduos
# ===========================================================================

res_f <- file.path(root, "dados/resultados/residuos_modelo.csv")
if (file.exists(res_f)) {
  rs <- read.csv(res_f, stringsAsFactors = FALSE)

  p8a <- ggplot(rs, aes(x = fitted_log, y = resid_log)) +
    geom_hline(yintercept = 0, colour = GRAFITE, linewidth = 0.4) +
    geom_point(colour = AZUL, alpha = 0.25, size = 0.7, stroke = 0) +
    geom_smooth(method = "loess", formula = y ~ x, se = FALSE,
                colour = QUENTE, linewidth = 0.6) +
    labs(x = "Valor ajustado, log(preço)", y = "Resíduo",
         title = "A. Resíduo contra ajustado") +
    tema()

  p8b <- ggplot(rs, aes(sample = resid_log)) +
    stat_qq(colour = AZUL, alpha = 0.35, size = 0.75) +
    stat_qq_line(colour = QUENTE, linewidth = 0.5) +
    labs(x = "Quantil teórico", y = "Quantil do resíduo",
         title = "B. Quantis normais") +
    tema()

  p8c <- ggplot(rs, aes(x = resid_log)) +
    geom_histogram(aes(y = after_stat(density)), bins = 36,
                   fill = "#C9DEEB", colour = "white", linewidth = 0.15) +
    stat_function(fun = dnorm, args = list(mean = mean(rs$resid_log),
                                           sd = sd(rs$resid_log)),
                  colour = QUENTE, linewidth = 0.6) +
    labs(x = "Resíduo", y = "Densidade",
         title = "C. Forma do resíduo") +
    tema() + theme(panel.grid.major.x = element_blank())

  fig8 <- function() {
    grid.newpage()
    pushViewport(viewport(layout = grid.layout(1, 3)))
    for (i in 1:3) {
      print(list(p8a, p8b, p8c)[[i]], vp = viewport(layout.pos.col = i))
    }
  }
  cairo_pdf(file.path(root, "figuras/fig08_diagnostico.pdf"), width = W, height = 1.85)
  fig8(); dev.off()
  png(file.path(root, "figuras/fig08_diagnostico.png"),
      width = W, height = 1.85, units = "in", res = 300, bg = "white")
  fig8(); dev.off()
} else {
  cat("Aviso: residuos_modelo.csv ausente; rode scripts/ajustar_modelo.py\n")
}

# ===========================================================================
# Fig A (apêndice) — a escada descritiva da RAM
# ===========================================================================

ram_tab <- d %>%
  mutate(ram_f = factor(ram_gb)) %>%
  group_by(ram_f) %>%
  summarise(n = n(), med = median(price_usd), .groups = "drop") %>%
  filter(n >= 6) %>%
  mutate(x = as.numeric(ram_f))

pA <- ggplot(ram_tab, aes(x = x, y = med)) +
  geom_line(colour = BORDA, linewidth = 0.7) +
  geom_segment(aes(x = x, xend = x, y = 0, yend = med),
               colour = "#C9DEEB", linewidth = 2.2, lineend = "round") +
  geom_point(colour = AZUL, size = 2.4) +
  geom_text(aes(label = moeda(med)), vjust = -1.0, size = 2.5,
            colour = TINTA, fontface = "bold") +
  geom_text(aes(label = paste0("n = ", n)), vjust = 1.9, size = 2.2,
            colour = SUAVE) +
  scale_x_continuous(breaks = ram_tab$x,
                     labels = paste0(ram_tab$ram_f, " GB")) +
  scale_y_continuous(labels = moeda, expand = expansion(mult = c(0, 0.16))) +
  labs(x = "RAM", y = "Preço mediano (USD)",
       title = "Cada gigabyte de RAM acompanha um degrau de preço",
       caption = "Faixas com menos de 6 aparelhos foram omitidas.") +
  tema() + theme(panel.grid.major.x = element_blank())
salvar(pA, "figA_mediana_ram", h = 2.5)

# ===========================================================================
# Fig 9 — robustez: o efeito do chip não é tamanho disfarçado
# ===========================================================================

rob_f <- file.path(root, "dados/resultados/robustez_formatos.csv")
if (file.exists(rob_f)) {
  rb <- read.csv(rob_f, stringsAsFactors = FALSE, fileEncoding = "UTF-8")
  rb$especificacao <- factor(rb$especificacao, levels = rev(rb$especificacao))
  rb$base <- rb$especificacao == "principal"

  p9 <- ggplot(rb, aes(x = flagship_pct, y = especificacao)) +
    annotate("rect", xmin = 73.6, xmax = 75.9, ymin = -Inf, ymax = Inf,
             fill = "#EAF1F6", alpha = 0.9) +
    geom_segment(aes(x = flagship_lo, xend = flagship_hi,
                     y = especificacao, yend = especificacao),
                 colour = ifelse(rb$base, TINTA, SUAVE), linewidth = 0.9,
                 alpha = 0.45, lineend = "round") +
    geom_point(colour = ifelse(rb$base, TINTA, AZUL),
               size = ifelse(rb$base, 2.8, 2.2)) +
    geom_text(aes(label = pct1(flagship_pct)), x = 95, hjust = 0, size = 2.7,
              colour = TINTA, fontface = "bold") +
    scale_x_continuous(labels = function(x) pct(x), limits = c(55, 104),
                       breaks = c(60, 70, 80, 90)) +
    labs(x = "Efeito do chip flagship, com IC de 95%", y = NULL,
         title = "O efeito do processador não é tamanho disfarçado",
         subtitle = "Cada linha reajusta o modelo acrescentando um bloco de formato que ficou fora",
         caption = "A faixa clara marca a amplitude de 73,6% a 75,9%. O ponto cheio é o modelo do relatório.") +
    tema() + theme(panel.grid.major.y = element_blank())
  salvar(p9, "fig09_robustez_formatos", h = 2.2)
}

# ===========================================================================
# Fig 10 — contraprovas: o que cada família entrega
# ===========================================================================

mt_f <- file.path(root, "dados/resultados/metricas_modelo.json")
if (file.exists(mt_f)) {
  mt <- jsonlite::fromJSON(mt_f)
  cmp <- mt$comparacao
  fam <- data.frame(
    familia = c("ols_log", "glm_gamma", "rlm_huber", "ols_nivel", "random_forest"),
    rotulo = c("OLS no log\n(modelo do relatório)", "GLM gama, ligação log",
               "Regressão robusta de Huber", "OLS no preço em dólares",
               "Floresta aleatória"),
    entrega = c("efeito com IC", "efeito com IC", "efeito com IC",
                "efeito com IC", "só previsão"),
    stringsAsFactors = FALSE
  )
  fam$rmse <- sapply(fam$familia, function(f) cmp[[f]]$cv_rmse_mean)
  fam$sd   <- sapply(fam$familia, function(f) cmp[[f]]$cv_rmse_sd)
  fam$cor  <- ifelse(fam$familia == "ols_log", TINTA,
              ifelse(fam$familia == "random_forest", SUAVE, AZUL))
  fam$rotulo <- factor(fam$rotulo, levels = fam$rotulo[order(fam$rmse)])

  p10 <- ggplot(fam, aes(x = rmse, y = rotulo)) +
    geom_segment(aes(x = rmse - sd, xend = rmse + sd, y = rotulo, yend = rotulo),
                 colour = fam$cor, linewidth = 0.9, alpha = 0.4, lineend = "round") +
    geom_point(colour = fam$cor, size = 2.6) +
    geom_text(aes(label = moeda(rmse)), x = 205, hjust = 0, size = 2.7,
              colour = TINTA, fontface = "bold") +
    scale_x_continuous(labels = moeda, limits = c(130, 232),
                       breaks = c(140, 160, 180, 200)) +
    labs(x = "RMSE em dólares na validação cruzada de 5 pastas", y = NULL,
         title = "Trocar a família não muda a história",
         subtitle = "Mesmas regressoras, mesmas cinco pastas",
         caption = "Barras: ±1 desvio entre as pastas. A floresta prevê melhor, mas não estima efeito com incerteza.") +
    tema() + theme(panel.grid.major.y = element_blank())
  salvar(p10, "fig10_comparacao_modelos", h = 2.8)
}

# ===========================================================================
# Fig 11 — importância de permuta da floresta (contraprova preditiva)
# ===========================================================================

imp_f <- file.path(root, "dados/resultados/importancia_rf.csv")
if (file.exists(imp_f)) {
  imp <- read.csv(imp_f, stringsAsFactors = FALSE, fileEncoding = "UTF-8")
  bonito <- c(
    processor_tier_flagship = "Chip flagship",
    processor_tier_intermediario_alto = "Chip intermediário alto",
    processor_tier_intermediario = "Chip intermediário",
    processor_tier_entrada = "Chip de entrada",
    log_ram = "RAM (log)", ram_dual = "RAM como faixa",
    storage_gb = "Armazenamento (GB)",
    storage_missing = "Armazenamento ausente", log_front_mp = "Câmera frontal (log)",
    is_fold = "Dobrável",
    company_group_Apple = "Marca: Apple", company_group_Sony = "Marca: Sony",
    company_group_Samsung = "Marca: Samsung", company_group_Google = "Marca: Google",
    company_group_Huawei = "Marca: Huawei", company_group_Honor = "Marca: Honor",
    company_group_Xiaomi = "Marca: Xiaomi", company_group_Infinix = "Marca: Infinix",
    company_group_Realme = "Marca: Realme", company_group_Motorola = "Marca: Motorola",
    company_group_OnePlus = "Marca: OnePlus", company_group_POCO = "Marca: POCO",
    company_group_Tecno = "Marca: Tecno", company_group_Lenovo = "Marca: Lenovo",
    company_group_Nokia = "Marca: Nokia", company_group_Vivo = "Marca: Vivo",
    company_group_Oppo = "Marca: Oppo"
  )
  imp$nome <- ifelse(imp$variavel %in% names(bonito), bonito[imp$variavel],
                     imp$variavel)
  imp <- head(imp[order(-imp$importancia), ], 10)
  imp$tipo <- ifelse(grepl("^Marca", imp$nome), "Marca", "Hardware")
  imp$nome <- factor(imp$nome, levels = imp$nome[order(imp$importancia)])

  p11 <- ggplot(imp, aes(x = importancia, y = nome)) +
    geom_col(aes(fill = tipo), width = 0.62) +
    scale_fill_manual(values = c(Hardware = AZUL, Marca = QUENTE)) +
    geom_text(aes(label = formatC(importancia, format = "f", digits = 2,
                                  decimal.mark = ",")),
              hjust = -0.20, size = 2.5, colour = GRAFITE) +
    scale_x_continuous(expand = expansion(mult = c(0, 0.18))) +
    labs(x = "Queda no R² da floresta ao permutar a variável", y = NULL,
       title = "A floresta confirma o mesmo ranking do modelo",
       subtitle = "Dez variáveis mais importantes, por importância de permuta",
       caption = "Azul: hardware. Terracota: marca. O chip flagship lidera nas duas leituras.") +
    tema() + theme(panel.grid.major.y = element_blank())
  salvar(p11, "fig11_importancia_rf", h = 2.5)
}

cat("Figuras gravadas em figuras/\n")
print(list.files(file.path(root, "figuras")))
