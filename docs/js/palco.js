// O palco: 915 telinhas em canvas. Elas acendem, apagam e andam entre a vista por marca e a vista de ficha e preço.
import { MINIMO_MODELOS, POUCOS_MODELOS, DOBRAVEL, diferencaMedia, pct, unicos } from "./modelo.js";
import { chegada, el, limitar, semMovimento, suave } from "./util.js";

const COR = { acima: "#ec7426", abaixo: "#25a58f", fundo: "#1c1917", apagada: "#332d27", borda: "#5a5047", linha: "#3f3831", tinta: "#f5ece1", leve: "#b9ada0" };
const TABLET = 1;
const LIMITE = 1.03; // maior distância em log: de −64% a +180%
const MARCAS_X = [-0.5, 0, 0.5, 1, 1.5];
const PRECOS = [100, 200, 400, 800, 1600];
const TOPO = 34;
const dedo = matchMedia("(pointer: coarse)");

export function criarPalco({ raiz, canvas, rotulos, dados, aoEscolherMarca, aoEscolherAparelho, aoSelecionarArea, aoApontar }) {
  const ctx = canvas.getContext("2d");
  const { lista, marcas, premio } = dados;
  const pontos = lista.map((a) => ({ a, x: 0, y: 0, h: 10, luz: 1, de: null, para: null, atraso: 0 }));
  const prateleiras = marcas.map((nome, i) => {
    const botao = el("button", { type: "button", class: "rotulo", onclick: () => aoEscolherMarca(i) });
    const valor = el("span", { class: "valor", "aria-hidden": "true" });
    rotulos.append(botao, valor);
    return { i, nome, botao, valor, bx: 0, by: 0, bh: 30, y: 0, h: 30, media: 0, lo: 0, hi: 0, ic: 1, forca: 1, de: null, para: null };
  });
  let [W, H, x0, x1] = [0, 0, 0, 0];
  let nitidez = 1;
  let vista = "marcas";
  let mistura = 0; // 0 = por marca, 1 = ficha e preço
  let misturaDe = 0;
  let quadro = 0;
  let inicio = 0;
  let duracao = 0;
  let estado = null;
  let apontado = null;
  let escolhido = null;
  let retangulo = null;

  const xRazao = (r) => x0 + ((r + LIMITE) / (2 * LIMITE)) * (x1 - x0);
  const [LN0, LN1, LP0, LP1] = [Math.log(78), Math.log(2150), Math.log(70), Math.log(3100)];
  const fundoY = () => H - 44;
  // Na vista de ficha e preço as marcas viram uma faixa de botões em cima, e o gráfico usa a largura toda.
  let faixaDeMarcas = 0;
  const fx0 = () => (W < 500 ? 48 : 56);
  const xFicha = (v) => fx0() + 6 + ((Math.log(v) - LN0) / (LN1 - LN0)) * (W - fx0() - 18);
  const yPreco = (v) => fundoY() - ((Math.log(v) - LP0) / (LP1 - LP0)) * (fundoY() - faixaDeMarcas - 30);
  const largura = (a, h) => h * (a.formato === 0 ? 0.52 : a.formato === TABLET ? 0.76 : 0.98);

  // Cada aparelho fica na posição exata; quem se sobrepõe sobe um andar.
  function andaresDe(itens, h) {
    const andares = [];
    const niveis = [];
    for (const p of itens) {
      const x = xRazao(p.a.razao);
      const w = largura(p.a, h) + 2;
      let n = andares.findIndex((fim) => fim <= x - w / 2);
      if (n < 0) n = andares.push(0) - 1;
      andares[n] = x + w / 2;
      niveis.push([p, x, n]);
    }
    return [niveis, andares.length];
  }
  function empilhar(itens, tamanho, base, espaco, semCobrir) {
    itens.sort((p, q) => p.a.razao - q.a.razao);
    let h = tamanho;
    let [niveis, n] = andaresDe(itens, h);
    // Prateleira aberta: a peça diminui até ninguém cobrir ninguém.
    while (semCobrir && h > 8 && n * (h + 2) > espaco) [niveis, n] = andaresDe(itens, (h -= 1));
    const passo = n > 1 ? Math.min(h + 2, (espaco - h) / (n - 1)) : 0;
    for (const [p, x, k] of niveis) Object.assign(p.para, { x, y: base - h / 2 - k * passo, h });
  }

  function organizar() {
    const { acesos, porMarca, escolhidas, inteira } = estado;
    const linhas = prateleiras.map((s) => {
      const da = porMarca[s.i];
      const modelos = unicos(da.map((a) => a.modelo)).length;
      return { s, modelos, media: modelos >= MINIMO_MODELOS ? diferencaMedia(da) : NaN };
    }).sort((p, q) => (Number.isNaN(p.media) - Number.isNaN(q.media)) || q.media - p.media || p.s.i - q.s.i);
    const util = H - TOPO - 2;
    const abertas = escolhidas.size;
    const igual = util / marcas.length;
    const fechada = abertas && abertas < marcas.length ? Math.min(igual, dedo.matches ? 24.5 : 18.5) : igual;
    const aberta = abertas ? Math.min(210, (util - fechada * (marcas.length - abertas)) / abertas) : igual;
    let y = TOPO;
    for (const { s, media, modelos } of linhas) {
      const eleita = escolhidas.has(s.i);
      const h = eleita ? Math.max(aberta, igual) : fechada;
      const { lo, hi } = premio[s.nome];
      const incerta = lo < 0 && hi > 0;
      const semMedia = Number.isNaN(media);
      s.para = { bx: 0, by: y, bh: h, y, h, media: semMedia ? 0 : Math.log1p(media), lo: Math.log1p(lo / 100), hi: Math.log1p(hi / 100), ic: inteira ? 1 : 0, forca: abertas && !eleita ? 0.35 : inteira && incerta ? 0.5 : 1 };
      s.botao.textContent = s.nome + (premio[s.nome].modelos < POUCOS_MODELOS ? "*" : "");
      s.botao.setAttribute("aria-pressed", eleita);
      s.botao.setAttribute("aria-label", `${s.nome}: ${semMedia ? "menos de 3 modelos neste filtro" : `${pct(media)} em relação à ficha, ${modelos} modelos`}`);
      s.valor.textContent = semMedia ? (modelos ? "poucos" : "nenhum") : pct(media);
      s.valor.classList.toggle("fraco", semMedia || (abertas > 0 && !eleita));
      y += h;
      const base = s.para.y + h - 5;
      const tamanho = limitar(h * (W < 500 ? 0.33 : 0.4), 9, 27);
      const [acesas, apagadas] = [[], []];
      for (const p of pontos) if (p.a.marca === s.i) (acesos.has(p.a.id) ? acesas : apagadas).push(p);
      for (const p of acesas) p.para = { luz: 1 };
      for (const p of apagadas) p.para = { luz: 0 };
      if (vista === "marcas") {
        empilhar(acesas, tamanho, base, h - 9, eleita);
        empilhar(apagadas, Math.min(9, tamanho * 0.72), base, Math.min(24, h - 9));
      }
    }
    rotulos.classList.toggle("em-faixa", vista === "ficha");
    if (vista === "ficha") {
      const alto = dedo.matches ? 36 : 27;
      let [bx, by] = [8, 10];
      for (const s of prateleiras) {
        const w = s.botao.offsetWidth;
        if (bx + w > W - 4) [bx, by] = [8, by + alto + (W < 500 ? 5 : 3)];
        Object.assign(s.para, { bx, by, bh: alto });
        bx += w + 5;
      }
      faixaDeMarcas = by + alto + 7;
      const h = limitar(W / 58, 8.5, 13);
      for (const p of pontos) Object.assign(p.para, { x: xFicha(p.a.sugerido), y: yPreco(p.a.preco), h: p.para.luz ? h : h * 0.72 });
    }
  }

  const PONTO = ["x", "y", "h", "luz"];
  const LINHA = ["bx", "by", "bh", "y", "h", "media", "lo", "hi", "ic", "forca"];
  const guardar = (o, campos) => { o.de = Object.fromEntries(campos.map((c) => [c, o[c]])); };

  let atrasoLinhas = 0;
  let maiorAtraso = 0;
  function mover(ms, atraso = () => 0, linhas = 0) {
    atrasoLinhas = linhas;
    organizar();
    for (const p of pontos) { guardar(p, PONTO); p.atraso = atraso(p); }
    maiorAtraso = Math.max(...pontos.map((p) => p.atraso));
    for (const s of prateleiras) guardar(s, LINHA);
    misturaDe = mistura;
    duracao = semMovimento() ? 0 : ms;
    inicio = performance.now();
    if (!quadro) quadro = requestAnimationFrame(rodar);
  }

  function rodar(agora) {
    quadro = 0;
    let falta = false;
    const alvo = vista === "ficha" ? 1 : 0;
    const t = (atraso) => {
      const v = duracao ? limitar((agora - inicio - atraso) / duracao, 0, 1) : 1;
      if (v < 1) falta = true;
      return v;
    };
    for (const p of pontos) {
      const k = suave(t(p.atraso));
      for (const c of PONTO) p[c] = p.de[c] + (p.para[c] - p.de[c]) * k;
    }
    const k = chegada(t(atrasoLinhas));
    for (const s of prateleiras) {
      for (const c of LINHA) s[c] = s.de[c] + (s.para[c] - s.de[c]) * k;
      // A margem de erro só aparece quando a barra já chegou.
      if (s.para.ic > s.de.ic) s.ic = s.de.ic + (s.para.ic - s.de.ic) * k ** 9;
    }
    mistura = misturaDe + (alvo - misturaDe) * t(maiorAtraso);
    desenhar();
    if (falta) quadro = requestAnimationFrame(rodar);
  }

  // Cada desenho de telinha é feito uma vez por tamanho e depois só carimbado: são 915 por quadro.
  const carimbos = new Map();
  function carimbo(formato, acima, meio) {
    const chave = `${formato}${acima}${meio}`;
    if (carimbos.has(chave)) return carimbos.get(chave);
    const h = meio / 2;
    const w = largura({ formato }, h);
    const folha = document.createElement("canvas");
    folha.width = Math.ceil((w + 2) * nitidez);
    folha.height = Math.ceil((h + 2) * nitidez);
    const c = folha.getContext("2d");
    c.scale(nitidez, nitidez);
    const canto = h > 14 ? 2.5 : 1.2;
    const cheio = (cor, x, y, lw, lh, r) => { c.fillStyle = cor; c.beginPath(); c.roundRect(x, y, lw, lh, r); c.fill(); };
    cheio(COR.fundo, 0, 0, w + 2, h + 2, canto + 1);
    cheio(acima ? COR.acima : COR.abaixo, 1, 1, w, h, canto);
    cheio("rgba(255,240,220,.28)", 2, 2, w - 2, h * 0.34, 0);
    if (formato === DOBRAVEL) cheio(COR.fundo, 1 + w / 2 - 0.6, 1, 1.2, h, 0);
    const pronto = { folha, w: folha.width / nitidez, h: folha.height / nitidez, dx: w / 2 + 1, dy: h / 2 + 1 };
    carimbos.set(chave, pronto);
    return pronto;
  }
  function telinha({ x, y, h, luz, a }) {
    if (luz < 0.5) {
      const w = largura(a, h);
      ctx.fillStyle = COR.apagada;
      ctx.fillRect(x - w / 2, y - h / 2, w, h);
      return;
    }
    const c = carimbo(a.formato, a.razao >= 0, Math.round(h * 2));
    ctx.drawImage(c.folha, x - c.dx, y - c.dy, c.w, c.h);
  }

  function texto(t, x, y, cor = COR.leve, alinhar = "center", peso = 400) {
    ctx.fillStyle = cor;
    ctx.font = `${peso} 14px "Ubuntu Sans", sans-serif`;
    ctx.textAlign = alinhar;
    ctx.fillText(t, x, y);
  }

  function desenharPrateleiras(alfa) {
    ctx.globalAlpha = alfa;
    const estreito = x1 - x0 < 330;
    for (const v of MARCAS_X) {
      const x = xRazao(Math.log1p(v));
      if (v === 0 || (estreito && v === 0.5)) continue;
      ctx.fillStyle = "rgba(245,236,225,.06)";
      ctx.fillRect(x, TOPO - 6, 1, H - TOPO + 6);
      if (!(estreito && v === 1.5)) texto(pct(v), x, 20);
    }
    for (const s of prateleiras) {
      const base = s.y + s.h - 3;
      const luz = ctx.createLinearGradient(0, s.y, 0, base);
      luz.addColorStop(0, `rgba(255,222,184,${0.075 * s.forca})`);
      luz.addColorStop(1, "rgba(255,222,184,0)");
      ctx.fillStyle = luz;
      ctx.fillRect(x0, s.y, x1 - x0, s.h - 3);
      ctx.fillStyle = COR.linha;
      ctx.fillRect(x0, base, x1 - x0, 2);
      const [a, b] = [xRazao(0), xRazao(s.media)];
      ctx.globalAlpha = alfa * s.forca;
      ctx.fillStyle = s.media >= 0 ? COR.acima : COR.abaixo;
      ctx.fillRect(Math.min(a, b), base - 1, Math.abs(b - a), 4);
      if (s.ic > 0.02) {
        ctx.globalAlpha = alfa * s.ic * Math.max(0.6, s.forca);
        ctx.fillStyle = COR.tinta;
        ctx.fillRect(xRazao(s.lo), base + 0.4, xRazao(s.hi) - xRazao(s.lo), 1.2);
        ctx.fillRect(xRazao(s.lo), base - 1.5, 1.2, 5);
        ctx.fillRect(xRazao(s.hi), base - 1.5, 1.2, 5);
      }
      ctx.globalAlpha = alfa;
    }
    const zero = xRazao(0);
    ctx.fillStyle = COR.tinta;
    ctx.fillRect(zero - 0.75, TOPO - 8, 1.5, H - TOPO + 8);
    texto(estreito ? "ficha" : "preço da ficha", zero, 20, COR.tinta, "center", 600);
    ctx.globalAlpha = 1;
  }

  function desenharEixos(alfa) {
    ctx.globalAlpha = alfa;
    for (const v of PRECOS) {
      const [x, y] = [xFicha(v), yPreco(v)];
      ctx.fillStyle = "rgba(245,236,225,.07)";
      ctx.fillRect(x, faixaDeMarcas + 24, 1, fundoY() - faixaDeMarcas - 24);
      ctx.fillRect(fx0(), y, W - fx0(), 1);
      texto(v.toLocaleString("pt-BR"), x, fundoY() + 18);
      texto(v.toLocaleString("pt-BR"), fx0() - 8, y + 5, COR.leve, "right");
    }
    texto("Preço que a ficha sugere (US$)", (fx0() + W) / 2, fundoY() + 38, COR.tinta);
    texto("Preço cobrado (US$)", 10, faixaDeMarcas + 14, COR.tinta, "left");
    ctx.strokeStyle = COR.tinta;
    ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(xFicha(82), yPreco(82)); ctx.lineTo(xFicha(2100), yPreco(2100)); ctx.stroke();
    ctx.globalAlpha = 1;
  }

  function destacar(p, forte) {
    const w = largura(p.a, p.h);
    const alvo = mistura > 0.5 ? [p.x, yPreco(p.a.sugerido)] : [xRazao(0), p.y];
    ctx.strokeStyle = COR.tinta;
    ctx.lineWidth = 1.5;
    if (forte && (mistura < 0.02 || mistura > 0.98)) {
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(...alvo); ctx.lineTo(p.x, p.y); ctx.stroke();
      ctx.setLineDash([]);
    }
    telinha({ ...p, h: p.h * 1.25, luz: Math.max(p.luz, forte ? 1 : p.luz) });
    const folga = forte ? 3 : 0.5;
    ctx.lineWidth = forte ? 2 : 1.5;
    ctx.beginPath(); ctx.roundRect(p.x - w * 0.625 - folga, p.y - p.h * 0.625 - folga, w * 1.25 + folga * 2, p.h * 1.25 + folga * 2, forte ? 4 : 2); ctx.stroke();
  }

  function desenhar() {
    ctx.clearRect(0, 0, W, H);
    // A escala antiga some antes, e a nova só acende quando as telinhas estão chegando.
    const [velha, nova] = [limitar(1 - mistura / 0.3, 0, 1), limitar((mistura - 0.7) / 0.3, 0, 1)];
    if (velha > 0) desenharPrateleiras(velha);
    if (nova > 0) desenharEixos(nova);
    for (const p of pontos) if (p.luz < 0.5) telinha(p);
    for (const p of pontos) if (p.luz >= 0.5) telinha(p);
    if (escolhido !== null) destacar(pontos[escolhido], true);
    if (apontado !== null && apontado !== escolhido) destacar(pontos[apontado]);
    if (retangulo) {
      const { x, y, w, h } = caixa();
      ctx.fillStyle = "rgba(245,236,225,.1)";
      ctx.strokeStyle = COR.tinta;
      ctx.lineWidth = 1.5;
      ctx.fillRect(x, y, w, h);
      ctx.strokeRect(x, y, w, h);
    }
    for (const s of prateleiras) {
      s.botao.style.transform = `translate(${s.bx}px, ${s.by}px)`;
      s.botao.style.height = `${s.bh - 1}px`;
      s.valor.style.transform = `translateY(${s.y}px)`;
      s.valor.style.height = `${s.h - 1}px`;
      s.valor.style.opacity = velha;
    }
  }
  const redesenhar = () => { if (!quadro) desenhar(); };

  // Ponteiro: passar mostra a etiqueta, tocar abre o raio-x, arrastar seleciona uma área.
  const caixa = () => {
    const [a, b] = retangulo;
    return { x: Math.min(a[0], b[0]), y: Math.min(a[1], b[1]), w: Math.abs(a[0] - b[0]), h: Math.abs(a[1] - b[1]) };
  };
  const lugar = (e) => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  function maisPerto([x, y], raio) {
    let [achado, menor] = [null, raio ** 2];
    for (const p of pontos) {
      if (p.luz < 0.5) continue;
      const d = (p.x - x) ** 2 + (p.y - y) ** 2;
      if (d < menor) [achado, menor] = [p.a.id, d];
    }
    return achado;
  }
  let pressionado = null;
  canvas.addEventListener("pointerdown", (e) => {
    if (e.button) return;
    pressionado = lugar(e);
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", (e) => {
    const aqui = lugar(e);
    if (pressionado && (retangulo || Math.hypot(aqui[0] - pressionado[0], aqui[1] - pressionado[1]) > 6)) {
      const toque = e.pointerType === "touch" && mistura < 0.5;
      // No toque, a rolagem é vertical: a seleção pega a altura toda.
      retangulo = toque ? [[pressionado[0], TOPO], [aqui[0], H]] : [pressionado, aqui];
      apontado = null;
      aoApontar(null);
      return redesenhar();
    }
    const novo = maisPerto(aqui, 16);
    canvas.style.cursor = novo === null ? "crosshair" : "pointer";
    if (novo !== apontado) { apontado = novo; redesenhar(); }
    if (novo === null) return aoApontar(null);
    const r = canvas.getBoundingClientRect();
    const { x, y, h, a } = pontos[novo];
    const s = prateleiras[a.marca];
    const [topo, base] = vista === "marcas" ? [Math.min(s.y, y - h), s.y + s.h] : [y - h, y + h];
    aoApontar(a, e, { topo: r.top + topo, base: r.top + base, limite: r.top, direita: r.left + (vista === "marcas" ? x1 : W), x: r.left + x });
  });
  const soltar = (e) => {
    if (!pressionado) return;
    if (retangulo && e.type === "pointerup") {
      const { x, y, w, h } = caixa();
      const dentro = pontos.filter((p) => p.luz >= 0.5 && p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h).map((p) => p.a.id);
      retangulo = null;
      if (dentro.length) aoSelecionarArea(new Set(dentro)); else redesenhar();
    } else if (retangulo) {
      retangulo = null;
      redesenhar();
    } else if (e.type === "pointerup") {
      const id = maisPerto(lugar(e), e.pointerType === "touch" ? 26 : 16);
      if (id !== null) aoEscolherAparelho(lista[id], e);
    }
    pressionado = null;
  };
  canvas.addEventListener("pointerup", soltar);
  canvas.addEventListener("pointercancel", soltar);
  canvas.addEventListener("pointerleave", () => { if (apontado !== null) { apontado = null; redesenhar(); } aoApontar(null); });

  function medir() {
    W = raiz.clientWidth;
    H = raiz.clientHeight;
    nitidez = Math.min(2, devicePixelRatio || 1);
    carimbos.clear();
    canvas.width = W * nitidez;
    canvas.height = H * nitidez;
    ctx.setTransform(nitidez, 0, 0, nitidez, 0, 0);
    x0 = W < 500 ? 80 : 98;
    x1 = W - (W < 500 ? 46 : 58);
  }

  return {
    medir() { medir(); if (estado) mover(0); },
    atualizar(novo, ms = 750) { estado = novo; mover(ms, (p) => (p.a.id % 9) * 14); },
    trocarVista(v) { vista = v; mover(900, (p) => (p.a.id % 15) * 16); },
    marcarAparelho(id) { escolhido = id; redesenhar(); },
    // Abertura: todos saem da linha do preço da ficha e correm até o preço cobrado.
    abrir() {
      organizar();
      const ordem = [...prateleiras].sort((a, b) => a.para.y - b.para.y).map((s) => s.i);
      for (const p of pontos) Object.assign(p, p.para, vista === "marcas" ? { x: xRazao(0) } : { y: yPreco(p.a.sugerido) });
      for (const s of prateleiras) Object.assign(s, s.para, { media: 0, ic: 0 });
      mover(1150, (p) => 450 + ordem.indexOf(p.a.marca) * 45 + (p.a.id % 7) * 18, 1000);
    },
  };
}
