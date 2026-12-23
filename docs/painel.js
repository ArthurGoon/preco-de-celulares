// Painel de preços de celulares. Lê dados.json, gerado por scripts/gerar_painel.py.
const FAIXAS = ["Entrada", "Intermediário", "Intermediário alto", "Topo de linha"];
const CHAVES_FAIXA = ["entrada", "intermediario", "intermediario_alto", "flagship"];
const FORMATOS = ["Celular", "Tablet", "Dobrável"];
const DOBRAVEL = 2;
const MINIMO_MODELOS = 3;
const POUCOS_MODELOS = 15;
const NS = "http://www.w3.org/2000/svg";
const $ = (id) => document.getElementById(id);
const cor = (nome) => getComputedStyle(document.documentElement).getPropertyValue(`--${nome}`).trim();

const numero = (v) => Math.round(v).toLocaleString("pt-BR");
const dolar = (v) => `US$\u00a0${numero(v)}`;
const pct = (v) => {
  const p = Math.round(v * 100);
  return `${p > 0 ? "+" : p < 0 ? "−" : ""}${Math.abs(p)}%`;
};
const gigas = (v) => (v === null ? "Não informado" : v >= 1024 ? `${v / 1024} TB` : `${v} GB`);
const unicos = (lista) => [...new Set(lista)];
const mediana = (lista) => {
  if (!lista.length) return NaN;
  const o = [...lista].sort((a, b) => a - b);
  const m = o.length >> 1;
  return o.length % 2 ? o[m] : (o[m - 1] + o[m]) / 2;
};
// Média geométrica de cobrado/sugerido. Sem filtro, é o prêmio da marca no modelo.
const diferencaMedia = (lista) => Math.exp(lista.reduce((s, a) => s + Math.log(a.preco / a.sugerido), 0) / lista.length) - 1;
const maisComum = (lista) => {
  const n = new Map();
  for (const v of lista) n.set(v, (n.get(v) ?? 0) + 1);
  return [...n].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0][0];
};

function svg(pai, tag, atributos = {}, texto) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  if (texto !== undefined) e.textContent = texto;
  pai.append(e);
  return e;
}

// O desenho usa a largura real da tela, para o texto não encolher no celular.
function tela(id, altura) {
  const s = $(id);
  const largura = Math.max(260, Math.round(s.getBoundingClientRect().width));
  s.replaceChildren();
  s.setAttribute("viewBox", `0 0 ${largura} ${altura}`);
  s.setAttribute("height", altura);
  return [s, largura];
}

function opcoes(select, itens, escolhido) {
  select.replaceChildren(...itens.map(([valor, nome]) => new Option(nome, valor, false, String(valor) === String(escolhido))));
}

function mostrarDica(evento, titulo, linhas) {
  const d = $("dica");
  const b = document.createElement("b");
  b.textContent = titulo;
  d.replaceChildren(b, ...linhas.filter(Boolean).flatMap((l) => [document.createTextNode(l), document.createElement("br")]));
  d.style.opacity = 1;
  const { width, height } = d.getBoundingClientRect();
  d.style.left = `${Math.max(8, Math.min(evento.clientX + 16, innerWidth - width - 8))}px`;
  d.style.top = `${Math.max(8, evento.clientY - height - 14)}px`;
}
const esconderDica = () => { $("dica").style.opacity = 0; };

function comDica(elemento, titulo, linhas) {
  for (const tipo of ["pointermove", "pointerdown"]) elemento.addEventListener(tipo, (e) => mostrarDica(e, titulo, linhas));
  elemento.addEventListener("pointerleave", esconderDica);
}

fetch("dados.json")
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.status))))
  .then((json) => { $("painel").hidden = false; iniciar(json); })
  .catch((erro) => { $("painel").hidden = true; $("falha").hidden = false; console.error(erro); });

function iniciar({ colunas, marcas, aparelhos, premio, caracteristicas, calculadora: c }) {
  const dados = aparelhos.map((linha) => {
    const a = Object.fromEntries(colunas.map((nome, i) => [nome, linha[i]]));
    a.diferenca = a.preco / a.sugerido - 1;
    a.titulo = a.nome.startsWith(marcas[a.marca]) ? a.nome : `${marcas[a.marca]} ${a.nome}`;
    return a;
  });
  const anos = unicos(dados.map((a) => a.ano)).sort();
  const maiorPreco = Math.max(...dados.map((a) => Math.max(a.preco, a.sugerido))) * 1.08;
  let ordem = 1;

  opcoes($("de"), anos.map((a) => [a, a]), anos[0]);
  opcoes($("ate"), anos.map((a) => [a, a]), anos.at(-1));
  opcoes($("marca"), [["", "Todas"], ...marcas.map((m, i) => [i, m])], "");
  opcoes($("faixa"), [["", "Todos"], ...FAIXAS.map((f, i) => [i, f])], "");
  opcoes($("formato"), [["", "Todos"], ...FORMATOS.map((f, i) => [i, f])], "");

  ["de", "ate", "marca", "faixa", "formato"].forEach((id) => $(id).addEventListener("change", atualizar));
  $("limpar").addEventListener("click", () => {
    $("de").value = anos[0];
    $("ate").value = anos.at(-1);
    ["marca", "faixa", "formato"].forEach((id) => { $(id).value = ""; });
    atualizar();
  });
  const abas = document.querySelectorAll("[data-ordem]");
  abas.forEach((b) => b.addEventListener("click", () => {
    ordem = Number(b.dataset.ordem);
    abas.forEach((o) => o.setAttribute("aria-pressed", o === b));
    atualizar();
  }));

  function atualizar() {
    const [de, ate] = [Number($("de").value), Number($("ate").value)].sort();
    const passa = (id, valor) => $(id).value === "" || Number($(id).value) === valor;
    const semMarca = dados.filter((a) => a.ano >= de && a.ano <= ate && passa("faixa", a.faixa) && passa("formato", a.formato));
    const filtrados = semMarca.filter((a) => passa("marca", a.marca));
    const ou = (v, f) => (Number.isFinite(v) ? f(v) : "sem dados");
    $("n1").textContent = numero(filtrados.length);
    $("n2").textContent = ou(mediana(filtrados.map((a) => a.preco)), dolar);
    $("n3").textContent = ou(mediana(filtrados.map((a) => a.sugerido)), dolar);
    $("n4").textContent = ou(diferencaMedia(filtrados), pct);
    desenharMarcas(semMarca);
    desenharPontos(semMarca, filtrados);
    preencherTabela(filtrados);
  }

  function desenharMarcas(lista) {
    const inteira = lista.length === dados.length;
    const linhas = marcas.map((nome, i) => {
      const da = lista.filter((a) => a.marca === i);
      const { lo, hi } = premio[nome];
      const modelos = unicos(da.map((a) => a.modelo)).length;
      return { nome, i, n: da.length, modelos, valor: da.length ? diferencaMedia(da) : NaN, lo: lo / 100, hi: hi / 100 };
    }).filter((l) => l.modelos >= MINIMO_MODELOS).sort((a, b) => b.valor - a.valor);
    const passo = 28;
    const [s, largura] = tela("marcas", Math.max(40, linhas.length * passo + 4));
    $("marcas-nota").textContent = inteira
      ? "O traço é a margem de erro (intervalo de 95% de confiança). Barra clara: a diferença pode ser acaso. * Menos de 15 modelos."
      : `Médias dos aparelhos do filtro. Só aparecem marcas com pelo menos ${MINIMO_MODELOS} modelos. * Menos de 15 modelos.`;
    if (!linhas.length) return svg(s, "text", { x: 0, y: 24 }, "Nenhuma marca tem 3 modelos neste filtro.");
    const maior = Math.max(0.1, ...linhas.map((l) => (inteira ? l.hi : l.valor)));
    const menor = Math.min(-0.1, ...linhas.map((l) => (inteira ? l.lo : l.valor)));
    const [a, b] = [92, largura - 58];
    const x = (v) => a + ((v - menor) / (maior - menor)) * (b - a);
    const marcada = $("marca").value;
    linhas.forEach((l, k) => {
      const y = k * passo + 2;
      const ativa = marcada === "" || Number(marcada) === l.i;
      const incerta = inteira && l.lo < 0 && l.hi > 0;
      const g = svg(s, "g", { class: "barra", tabindex: 0, role: "button", "aria-pressed": marcada !== "" && ativa, "aria-label": `${l.nome}: ${pct(l.valor)}, ${l.modelos} modelos`, opacity: ativa ? 1 : 0.55 });
      svg(g, "rect", { class: "alvo", x: 0, y, width: largura, height: passo - 2, rx: 5, fill: "transparent" });
      const peso = marcada !== "" && ativa ? 700 : 400;
      svg(g, "text", { x: 4, y: y + 18, "font-weight": peso }, l.nome + (l.modelos < POUCOS_MODELOS ? "*" : ""));
      svg(g, "rect", { x: Math.min(x(0), x(l.valor)), y: y + 5, width: Math.max(2, Math.abs(x(l.valor) - x(0))), height: 16, rx: 3, "fill-opacity": incerta ? 0.4 : 1, fill: cor(l.valor >= 0 ? "acima" : "abaixo") });
      if (inteira) svg(g, "line", { x1: x(l.lo), x2: x(l.hi), y1: y + 13, y2: y + 13, stroke: cor("tinta"), "stroke-width": 1.5 });
      svg(g, "text", { x: largura - 4, y: y + 18, "text-anchor": "end", "font-weight": peso }, pct(l.valor));
      const escolher = () => { $("marca").value = marcada === String(l.i) ? "" : l.i; atualizar(); };
      g.addEventListener("click", escolher);
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); escolher(); } });
      comDica(g, l.nome, [`${pct(l.valor)} com a mesma ficha`, inteira && `Margem: ${pct(l.lo)} a ${pct(l.hi)}`, `${l.n} versões de ${l.modelos} modelos`]);
    });
    svg(s, "line", { x1: x(0), x2: x(0), y1: 0, y2: linhas.length * passo, stroke: cor("tinta") });
  }

  function desenharPontos(fundo, frente) {
    const altura = innerWidth <= 820 ? 360 : 450;
    const [s, largura] = tela("pontos", altura);
    const [x0, x1, y0, y1, min] = [46, largura - 6, altura - 50, 26, 70];
    const escala = (v, a, b) => a + (Math.log(v / min) / Math.log(maiorPreco / min)) * (b - a);
    const x = (v) => escala(v, x0, x1);
    const y = (v) => escala(v, y0, y1);
    for (const t of [100, 200, 500, 1000, 2000]) {
      svg(s, "line", { x1: x0, x2: x1, y1: y(t), y2: y(t), stroke: cor("linha") });
      svg(s, "text", { x: x0 - 8, y: y(t) + 5, "text-anchor": "end", class: "eixo" }, numero(t));
      svg(s, "text", { x: x(t), y: y0 + 20, "text-anchor": "middle", class: "eixo" }, numero(t));
    }
    svg(s, "text", { x: x1, y: y0 + 43, "text-anchor": "end", class: "eixo" }, "Sugerido pela ficha (US$)");
    svg(s, "text", { x: 0, y: 14, class: "eixo" }, "Cobrado (US$)");
    svg(s, "line", { x1: x(min), y1: y(min), x2: x(maiorPreco), y2: y(maiorPreco), stroke: cor("tinta"), "stroke-width": 1.5, "stroke-dasharray": "5 5" });
    const escolhidos = new Set(frente);
    for (const a of fundo) if (!escolhidos.has(a)) svg(s, "circle", { cx: x(a.sugerido), cy: y(a.preco), r: 3.2, fill: cor("contexto"), opacity: 0.55 });
    const raio = largura < 420 ? 3.4 : 4.4;
    for (const a of frente) svg(s, "circle", { cx: x(a.sugerido), cy: y(a.preco), r: raio, fill: cor(a.diferenca >= 0 ? "acima" : "abaixo"), "fill-opacity": 0.72, stroke: "#fff", "stroke-width": 0.8 });
    if (!frente.length) svg(s, "text", { x: x0 + 12, y: y1 + 20 }, "Nenhum aparelho neste filtro.");
    const foco = svg(s, "circle", { r: 8, fill: "none", stroke: cor("tinta"), "stroke-width": 2, opacity: 0 });
    s.onpointermove = s.onpointerdown = (e) => {
      const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(s.getScreenCTM().inverse());
      let perto = null;
      let menor = 24 ** 2;
      for (const a of frente) {
        const d = (x(a.sugerido) - p.x) ** 2 + (y(a.preco) - p.y) ** 2;
        if (d < menor) [menor, perto] = [d, a];
      }
      if (!perto) { foco.setAttribute("opacity", 0); return esconderDica(); }
      foco.setAttribute("cx", x(perto.sugerido));
      foco.setAttribute("cy", y(perto.preco));
      foco.setAttribute("opacity", 1);
      const memoria = [perto.ram && `${perto.ram} GB de RAM`, perto.armazenamento && gigas(perto.armazenamento)].filter(Boolean).join(", ");
      mostrarDica(e, perto.titulo, [
        `Cobrado ${dolar(perto.preco)}, sugerido ${dolar(perto.sugerido)} (${pct(perto.diferenca)})`,
        `${FORMATOS[perto.formato]}, processador ${FAIXAS[perto.faixa].toLowerCase()}, ${perto.ano}`, memoria]);
    };
    s.onpointerleave = () => { foco.setAttribute("opacity", 0); esconderDica(); };
  }

  function desenharFicha() {
    const passo = 58;
    const [s, largura] = tela("ficha", caracteristicas.length * passo);
    const maior = Math.max(...caracteristicas.map((f) => f.hi));
    const menor = Math.min(0, ...caracteristicas.map((f) => f.lo));
    const x = (v) => 8 + ((v - menor) / (maior - menor)) * (largura - 76);
    caracteristicas.forEach((f, k) => {
      const y = k * passo;
      const nome = svg(s, "text", { x: 0, y: y + 16 }, `${f.nome} `);
      svg(nome, "tspan", { class: "eixo" }, f.detalhe);
      const g = svg(s, "g");
      svg(g, "rect", { x: 0, y, width: largura, height: passo, fill: "transparent" });
      const tom = cor(f.pct >= 0 ? "acima" : "abaixo");
      svg(g, "line", { x1: x(0), x2: x(f.pct), y1: y + 36, y2: y + 36, stroke: tom, "stroke-width": 8 });
      svg(g, "line", { x1: x(0), x2: x(0), y1: y + 26, y2: y + 46, stroke: cor("tinta") });
      svg(g, "line", { x1: x(f.lo), x2: x(f.hi), y1: y + 36, y2: y + 36, stroke: cor("tinta"), "stroke-width": 1.5 });
      svg(g, "text", { x: largura, y: y + 41, "text-anchor": "end" }, pct(f.pct / 100));
      comDica(g, f.nome, [`${pct(f.pct / 100)} ${f.detalhe}`, `Margem: ${pct(f.lo / 100)} a ${pct(f.hi / 100)}`]);
    });
  }

  function preencherTabela(lista) {
    const vistos = new Set();
    const escolhidos = lista.filter((a) => ordem * a.diferenca > 0).sort((a, b) => ordem * (b.diferenca - a.diferenca))
      .filter((a) => !vistos.has(a.modelo) && vistos.add(a.modelo)).slice(0, 8);
    const linha = (celulas) => {
      const tr = document.createElement("tr");
      for (const [texto, classe] of celulas) {
        const td = document.createElement("td");
        td.textContent = texto;
        if (classe) td.className = classe;
        tr.append(td);
      }
      return tr;
    };
    $("tabela").replaceChildren(...escolhidos.map((a) => linha([
      [`${a.titulo} (${a.ano})`], [dolar(a.preco), "n"], [dolar(a.sugerido), "n"], [pct(a.diferenca), "n"]])));
    if (!escolhidos.length) {
      $("tabela").append(linha([["Nenhum aparelho neste filtro."]]));
      $("tabela").querySelector("td").colSpan = 4;
    }
  }

  // Calculadora: soma os efeitos do modelo na escala log, só com opções que a marca tem na base.
  const escolha = {};
  const crescente = (a, b) => (a === null) - (b === null) || a - b;

  function montarCampos() {
    const comMarca = dados.filter((a) => a.marca === escolha.marca);
    const campo = (chave, id, lista, nome) => {
      const valores = unicos(lista.map((a) => a[chave])).sort(crescente);
      if (!valores.includes(escolha[chave])) escolha[chave] = maisComum(lista.map((a) => a[chave]));
      opcoes($(id), valores.map((v) => [String(v), nome(v)]), String(escolha[chave]));
    };
    campo("faixa", "c-faixa", comMarca, (v) => FAIXAS[v]);
    const comFaixa = comMarca.filter((a) => a.faixa === escolha.faixa);
    campo("formato", "c-formato", comFaixa, (v) => FORMATOS[v]);
    const tipo = comFaixa.filter((a) => a.formato === escolha.formato);
    const comRam = tipo.filter((a) => a.ram !== null);
    campo("ram", "c-ram", comRam, gigas);
    campo("armazenamento", "c-arm", tipo, gigas);
    escolha.camera = maisComum(tipo.map((a) => a.camera));
    const precos = tipo.map((a) => a.preco);
    const [menor, maior] = [Math.min(...precos), Math.max(...precos)];
    $("c-reais").textContent = tipo.length === 1 ? `A base só tem uma versão assim dessa marca, a ${dolar(menor)}.`
      : `Na base, as ${tipo.length} versões desse tipo da marca custaram de ${dolar(menor)} a ${dolar(maior)}.`;
    return comRam;
  }

  const memoria = (f) => c.log_ram * Math.log(f.ram / 8)
    + (f.armazenamento === null ? c.sem_armazenamento - c.armazenamento_gb * 128 : c.armazenamento_gb * (f.armazenamento - 128));
  const estimar = (marca) => Math.exp(c.base + c.marca[marcas[marca]] + c.faixa[CHAVES_FAIXA[escolha.faixa]] + c.camera[escolha.camera]
    + memoria(escolha) + (escolha.formato === DOBRAVEL ? c.dobravel : 0));
  const arredondar = (v) => dolar(Math.round(v / 10) * 10);

  function calcular() {
    const tipo = montarCampos();
    const valor = estimar(escolha.marca);
    const [baixo, alto] = c.folga[escolha.formato === DOBRAVEL ? "dobravel" : "comum"];
    $("c-preco").textContent = arredondar(valor);
    $("c-folga").textContent = `Em 8 de cada 10 aparelhos, o preço real fica entre ${arredondar(valor * Math.exp(baixo))} e ${arredondar(valor * Math.exp(alto))}.`;
    $("c-camera").textContent = `Com câmera frontal de ${String(escolha.camera).replace(".", ",")} MP, a mais comum da marca nesse tipo de aparelho.`;

    const distancia = (a) => Math.abs(memoria(a) - memoria(escolha));
    const vistos = new Set();
    const parecidos = [...tipo].sort((a, b) => distancia(a) - distancia(b) || b.ano - a.ano || a.preco - b.preco)
      .filter((a) => !vistos.has(a.modelo) && vistos.add(a.modelo)).slice(0, 3);
    const iguais = tipo.some((a) => a.ram === escolha.ram && a.armazenamento === escolha.armazenamento);
    $("c-titulo").textContent = iguais ? "Aparelhos reais com ficha igual ou parecida" : "Nenhum tem essa ficha exata. Os mais parecidos:";
    $("c-parecidos").replaceChildren(...parecidos.map((a) => {
      const li = document.createElement("li");
      const ficha = [`${a.ram} GB`, a.armazenamento && gigas(a.armazenamento)].filter(Boolean).join(" + ");
      for (const texto of [`${a.titulo} (${a.ano}, ${ficha})`, dolar(a.preco)]) li.append(Object.assign(document.createElement("span"), { textContent: texto }));
      return li;
    }));
    desenharMesmaFicha();
  }

  function desenharMesmaFicha() {
    const tem = new Set(dados.filter((a) => a.faixa === escolha.faixa && a.formato === escolha.formato).map((a) => a.marca));
    const linhas = [...tem].map((i) => ({ i, nome: marcas[i], valor: estimar(i) })).sort((a, b) => b.valor - a.valor);
    const passo = 24;
    const [s, largura] = tela("c-marcas", linhas.length * passo);
    const maior = Math.max(...linhas.map((l) => l.valor));
    linhas.forEach((l, k) => {
      const y = k * passo;
      const ativa = l.i === escolha.marca;
      const peso = ativa ? 700 : 400;
      svg(s, "text", { x: 0, y: y + 16, "font-weight": peso }, l.nome);
      const fim = 84 + (l.valor / maior) * (largura - 84 - 82);
      svg(s, "rect", { x: 84, y: y + 4, width: fim - 84, height: 15, rx: 3, fill: cor(ativa ? "acima" : "contexto") });
      svg(s, "text", { x: fim + 8, y: y + 16, "font-weight": peso }, arredondar(l.valor));
    });
  }

  opcoes($("c-marca"), marcas.map((m, i) => [i, m]), marcas.indexOf("Samsung"));
  const lerNumero = (id) => ($(id).value === "null" ? null : Number($(id).value));
  Object.assign(escolha, { marca: marcas.indexOf("Samsung"), faixa: 3, formato: 0, ram: 8, armazenamento: 256 });
  for (const [chave, id] of [["marca", "c-marca"], ["faixa", "c-faixa"], ["formato", "c-formato"], ["ram", "c-ram"], ["armazenamento", "c-arm"]]) {
    $(id).addEventListener("change", () => { escolha[chave] = lerNumero(id); calcular(); });
  }

  const desenharTudo = () => { atualizar(); desenharFicha(); calcular(); };
  let larguraAnterior = 0;
  new ResizeObserver(([painel]) => {
    const largura = Math.round(painel.contentRect.width);
    if (largura === larguraAnterior) return;
    larguraAnterior = largura;
    requestAnimationFrame(desenharTudo);
  }).observe($("painel"));
  addEventListener("scroll", esconderDica, { passive: true });
}
