// Painel de preços de celulares. Lê dados.json, gerado por scripts/gerar_painel.py.
const FAIXAS = ["Entrada", "Intermediário", "Intermediário alto", "Topo de linha"];
const FORMATOS = ["Celular", "Tablet", "Dobrável"];
const NS = "http://www.w3.org/2000/svg";
const $ = (id) => document.getElementById(id);
const cor = (nome) => getComputedStyle(document.documentElement).getPropertyValue(`--${nome}`).trim();

const dolar = (v) => `US$\u00a0${Math.round(v).toLocaleString("pt-BR")}`;
const pct = (v) => `${v > 0 ? "+" : ""}${Math.round(v * 100)}%`.replace("-", "−");
const mediana = (lista) => {
  if (!lista.length) return NaN;
  const o = [...lista].sort((a, b) => a - b);
  const m = o.length >> 1;
  return o.length % 2 ? o[m] : (o[m - 1] + o[m]) / 2;
};

function svg(pai, tag, atributos = {}, texto) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  if (texto !== undefined) e.textContent = texto;
  pai.append(e);
  return e;
}

function opcoes(select, itens, escolhido) {
  select.replaceChildren(...itens.map(([valor, nome]) => new Option(nome, valor, false, String(valor) === String(escolhido))));
}

function mostrarDica(evento, titulo, linhas) {
  const d = $("dica");
  const b = document.createElement("b");
  b.textContent = titulo;
  d.replaceChildren(b, ...linhas.flatMap((l) => [document.createTextNode(l), document.createElement("br")]));
  d.style.opacity = 1;
  const { width, height } = d.getBoundingClientRect();
  d.style.left = `${Math.max(8, Math.min(evento.clientX + 16, innerWidth - width - 8))}px`;
  d.style.top = `${Math.max(8, evento.clientY - height - 14)}px`;
}
const esconderDica = () => { $("dica").style.opacity = 0; };

fetch("dados.json").then((r) => r.json()).then(iniciar);

function iniciar({ colunas, marcas, aparelhos, calculadora }) {
  const dados = aparelhos.map((linha) => {
    const a = Object.fromEntries(colunas.map((c, i) => [c, linha[i]]));
    a.diferenca = a.preco / a.previsto - 1;
    a.titulo = a.nome.startsWith(marcas[a.marca]) ? a.nome : `${marcas[a.marca]} ${a.nome}`;
    return a;
  });
  const anos = [...new Set(dados.map((a) => a.ano))].sort();
  let ordem = 1;
  const limite = Math.max(...dados.map((a) => Math.max(a.preco, a.previsto))) * 1.08;

  opcoes($("de"), anos.map((a) => [a, a]), anos[0]);
  opcoes($("ate"), anos.map((a) => [a, a]), anos.at(-1));
  opcoes($("marca"), [["", "Todas"], ...marcas.map((m, i) => [i, m])], "");
  opcoes($("faixa"), [["", "Todos"], ...FAIXAS.map((f, i) => [i, f])], "");
  opcoes($("formato"), [["", "Todos"], ...FORMATOS.map((f, i) => [i, f])], "");

  const filtros = ["de", "ate", "marca", "faixa", "formato"].map($);
  filtros.forEach((f) => f.addEventListener("change", atualizar));
  $("limpar").addEventListener("click", () => {
    $("de").value = anos[0];
    $("ate").value = anos.at(-1);
    ["marca", "faixa", "formato"].forEach((id) => { $(id).value = ""; });
    atualizar();
  });
  document.querySelectorAll("[data-ordem]").forEach((b) => b.addEventListener("click", () => {
    ordem = Number(b.dataset.ordem);
    document.querySelectorAll("[data-ordem]").forEach((o) => o.setAttribute("aria-pressed", o === b));
    atualizar();
  }));

  function atualizar() {
    const [de, ate] = [Number($("de").value), Number($("ate").value)].sort();
    const passa = (id, valor) => $(id).value === "" || Number($(id).value) === valor;
    const semMarca = dados.filter((a) => a.ano >= de && a.ano <= ate && passa("faixa", a.faixa) && passa("formato", a.formato));
    const filtrados = semMarca.filter((a) => passa("marca", a.marca));
    const ou = (v, f) => (Number.isFinite(v) ? f(v) : "sem dados");
    $("n1").textContent = filtrados.length.toLocaleString("pt-BR");
    $("n2").textContent = ou(mediana(filtrados.map((a) => a.preco)), dolar);
    $("n3").textContent = ou(mediana(filtrados.map((a) => a.previsto)), dolar);
    $("n4").textContent = ou(mediana(filtrados.map((a) => a.diferenca)), pct);
    desenharPontos(semMarca, filtrados);
    desenharMarcas(semMarca);
    desenharAnos(filtrados);
    preencherTabela(filtrados);
  }

  function desenharPontos(fundo, frente) {
    const s = $("pontos");
    s.replaceChildren();
    const [x0, x1, y0, y1, min, max] = [58, 650, 420, 12, 70, limite];
    const escala = (v, a, b) => a + ((Math.log(v) - Math.log(min)) / (Math.log(max) - Math.log(min))) * (b - a);
    const x = (v) => escala(v, x0, x1);
    const y = (v) => escala(v, y0, y1);
    for (const t of [100, 200, 500, 1000, 2000]) {
      svg(s, "line", { x1: x0, x2: x1, y1: y(t), y2: y(t), stroke: cor("linha") });
      svg(s, "text", { x: x0 - 8, y: y(t) + 5, "text-anchor": "end", class: "eixo" }, t.toLocaleString("pt-BR"));
      svg(s, "text", { x: x(t), y: y0 + 20, "text-anchor": "middle", class: "eixo" }, t.toLocaleString("pt-BR"));
    }
    svg(s, "text", { x: x1, y: y0 + 42, "text-anchor": "end", class: "eixo" }, "Sugerido pelo hardware (US$)");
    svg(s, "text", { x: x0 - 44, y: y1 - 8 + 10, class: "eixo" }, "Cobrado (US$)");
    svg(s, "line", { x1: x(min), y1: y(min), x2: x(max), y2: y(max), stroke: cor("tinta"), "stroke-width": 1.5, "stroke-dasharray": "5 5" });
    const escolhidos = new Set(frente);
    if (frente.length < fundo.length) {
      for (const a of fundo) if (!escolhidos.has(a)) svg(s, "circle", { cx: x(a.previsto), cy: y(a.preco), r: 3.2, fill: cor("contexto"), opacity: 0.55 });
    }
    for (const a of frente) {
      svg(s, "circle", { cx: x(a.previsto), cy: y(a.preco), r: 4.4, fill: cor(a.diferenca >= 0 ? "acima" : "abaixo"), "fill-opacity": 0.72, stroke: "#fff", "stroke-width": 0.8 });
    }
    const foco = svg(s, "circle", { r: 8, fill: "none", stroke: cor("tinta"), "stroke-width": 2, opacity: 0 });
    s.onpointermove = (e) => {
      const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(s.getScreenCTM().inverse());
      let perto = null;
      let menor = 24 ** 2;
      for (const a of frente) {
        const d = (x(a.previsto) - p.x) ** 2 + (y(a.preco) - p.y) ** 2;
        if (d < menor) [menor, perto] = [d, a];
      }
      if (!perto) { foco.setAttribute("opacity", 0); return esconderDica(); }
      foco.setAttribute("cx", x(perto.previsto));
      foco.setAttribute("cy", y(perto.preco));
      foco.setAttribute("opacity", 1);
      const memoria = [perto.ram && `${perto.ram} GB de RAM`, perto.armazenamento && `${perto.armazenamento} GB`].filter(Boolean).join(", ");
      mostrarDica(e, perto.titulo, [
        `${dolar(perto.preco)}, sugerido ${dolar(perto.previsto)} (${pct(perto.diferenca)})`,
        `${FAIXAS[perto.faixa]}, ${perto.ano}`, memoria]);
    };
    s.onpointerleave = () => { foco.setAttribute("opacity", 0); esconderDica(); };
  }

  function desenharMarcas(lista) {
    const s = $("marcas");
    s.replaceChildren();
    const linhas = marcas.map((nome, i) => {
      const da = lista.filter((a) => a.marca === i);
      return { nome, i, n: da.length, valor: mediana(da.map((a) => a.diferenca)) };
    }).filter((l) => l.n >= 3).sort((a, b) => b.valor - a.valor);
    const altura = 30;
    s.setAttribute("viewBox", `0 0 440 ${Math.max(60, linhas.length * altura + 6)}`);
    if (!linhas.length) return svg(s, "text", { x: 0, y: 30 }, "Menos de 3 versões por marca neste filtro");
    const maior = Math.max(0.1, ...linhas.map((l) => l.valor));
    const menor = Math.min(-0.1, ...linhas.map((l) => l.valor));
    const [a, b] = [142, 384];
    const x = (v) => a + ((v - menor) / (maior - menor)) * (b - a);
    const marcada = $("marca").value;
    linhas.forEach((l, k) => {
      const y = k * altura + 3;
      const ativa = marcada === "" || Number(marcada) === l.i;
      const g = svg(s, "g", { class: "barra", tabindex: 0, role: "button", "aria-label": `${l.nome}: ${pct(l.valor)}, ${l.n} versões` });
      svg(g, "rect", { class: "alvo", x: 0, y, width: 440, height: altura - 2, rx: 5, fill: "transparent" });
      svg(g, "text", { x: 4, y: y + 19, opacity: ativa ? 1 : 0.5, "font-weight": marcada !== "" && ativa ? 700 : 400 }, l.nome);
      const largura = Math.max(2, Math.abs(x(l.valor) - x(0)));
      svg(g, "rect", { x: Math.min(x(0), x(l.valor)), y: y + 6, width: largura, height: 17, rx: 3, opacity: ativa ? 1 : 0.35, fill: cor(l.valor >= 0 ? "acima" : "abaixo") });
      svg(g, "text", { x: l.valor >= 0 ? x(l.valor) + 7 : x(l.valor) - 7, y: y + 19, "text-anchor": l.valor >= 0 ? "start" : "end", opacity: ativa ? 1 : 0.5 }, pct(l.valor));
      const escolher = () => { $("marca").value = marcada === String(l.i) ? "" : l.i; atualizar(); };
      g.addEventListener("click", escolher);
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); escolher(); } });
      g.addEventListener("pointermove", (e) => mostrarDica(e, l.nome, [`${pct(l.valor)} em relação ao hardware`, `${l.n} versões`]));
      g.addEventListener("pointerleave", esconderDica);
    });
    svg(s, "line", { x1: x(0), x2: x(0), y1: 0, y2: linhas.length * altura, stroke: cor("tinta") });
  }

  function desenharAnos(lista) {
    const s = $("anos");
    s.replaceChildren();
    const serie = anos.map((ano) => {
      const doAno = lista.filter((a) => a.ano === ano);
      return { ano, n: doAno.length, valor: mediana(doAno.map((a) => a.preco)) };
    }).filter((p) => p.n >= 10);
    if (serie.length < 2) return svg(s, "text", { x: 0, y: 30 }, "Poucos aparelhos neste filtro para ver a evolução");
    const topo = Math.max(...serie.map((p) => p.valor)) * 1.18;
    const passo = topo > 1500 ? 500 : topo > 700 ? 250 : 100;
    const x = (ano) => 48 + ((ano - serie[0].ano) / (serie.at(-1).ano - serie[0].ano)) * 370;
    const y = (v) => 285 - (v / topo) * 262;
    for (let t = 0; t < topo; t += passo) {
      svg(s, "line", { x1: 48, x2: 432, y1: y(t), y2: y(t), stroke: cor("linha") });
      svg(s, "text", { x: 40, y: y(t) + 5, "text-anchor": "end", class: "eixo" }, t.toLocaleString("pt-BR"));
    }
    svg(s, "path", { d: serie.map((p, i) => `${i ? "L" : "M"}${x(p.ano)} ${y(p.valor)}`).join(""), fill: "none", stroke: cor("abaixo"), "stroke-width": 2.5 });
    serie.forEach((p, i) => {
      svg(s, "text", { x: x(p.ano), y: 308, "text-anchor": "middle", class: "eixo" }, p.ano);
      const caindo = i > 0 && serie[i - 1].valor > p.valor;
      if (i === 0 || i === serie.length - 1) svg(s, "text", { x: x(p.ano) + (i ? 8 : 0), y: y(p.valor) + (caindo ? 26 : -14), "text-anchor": i ? "end" : "start", "font-weight": 700 }, dolar(p.valor));
      svg(s, "circle", { cx: x(p.ano), cy: y(p.valor), r: 5, fill: cor("abaixo"), stroke: "#fff", "stroke-width": 2 });
      const alvo = svg(s, "circle", { cx: x(p.ano), cy: y(p.valor), r: 20, fill: "transparent" });
      alvo.addEventListener("pointermove", (e) => mostrarDica(e, String(p.ano), [`${dolar(p.valor)} de mediana`, `${p.n} versões`]));
      alvo.addEventListener("pointerleave", esconderDica);
    });
  }

  function preencherTabela(lista) {
    const vistos = new Set();
    const melhores = [...lista].sort((a, b) => ordem * (b.diferenca - a.diferenca)).filter((a) => {
      const modelo = a.titulo.replace(/\s+\d+\s*(GB|TB)$/i, "");
      return vistos.has(modelo) ? false : vistos.add(modelo);
    }).slice(0, 8);
    $("tabela").replaceChildren(...melhores.map((a) => {
      const tr = document.createElement("tr");
      [[`${a.titulo} (${a.ano})`], [dolar(a.preco), "n"], [dolar(a.previsto), "n"], [pct(a.diferenca), "n"]].forEach(([texto, classe]) => {
        const td = document.createElement("td");
        td.textContent = texto;
        if (classe) td.className = classe;
        tr.append(td);
      });
      return tr;
    }));
  }

  // Calculadora: soma os efeitos do modelo principal na escala log.
  const c = calculadora;
  opcoes($("c-marca"), marcas.map((m) => [m, m]), "Samsung");
  opcoes($("c-faixa"), Object.keys(c.faixa).map((f, i) => [f, FAIXAS[i]]), "flagship");
  opcoes($("c-ram"), [2, 3, 4, 6, 8, 12, 16].map((v) => [v, `${v} GB`]), 8);
  opcoes($("c-arm"), [32, 64, 128, 256, 512, 1024].map((v) => [v, v === 1024 ? "1 TB" : `${v} GB`]), 256);
  opcoes($("c-camera"), Object.keys(c.camera).map((v) => [v, `${v} MP`]), 12);
  const estimar = (marca) => Math.exp(c.base + c.marca[marca] + c.faixa[$("c-faixa").value] + c.camera[$("c-camera").value]
    + c.log_ram * Math.log($("c-ram").value / 8) + c.armazenamento_gb * ($("c-arm").value - 128) + c.dobravel * $("c-fold").value);
  const calcular = () => {
    const marca = $("c-marca").value;
    const valor = estimar(marca);
    $("c-preco").textContent = dolar(valor);
    $("c-folga").textContent = `Em 8 de cada 10 aparelhos parecidos, entre ${dolar(valor * Math.exp(c.folga[0]))} e ${dolar(valor * Math.exp(c.folga[1]))}.`;
    const outra = marca === "Apple" ? "Oppo" : "Apple";
    $("c-troca").textContent = `Com a mesma ficha técnica, um ${outra} sairia por ${dolar(estimar(outra))}.`;
  };
  ["c-marca", "c-faixa", "c-ram", "c-arm", "c-camera", "c-fold"].forEach((id) => $(id).addEventListener("change", calcular));

  atualizar();
  calcular();
}
