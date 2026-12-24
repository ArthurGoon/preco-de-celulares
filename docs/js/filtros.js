// Filtros que também são gráficos: a barra mostra quantos aparelhos há em cada opção.
import { FAIXAS, FORMATOS } from "./modelo.js";
import { $, el, limitar } from "./util.js";
import { icone } from "./desenhos.js";

// Faixa de valores escolhida em barras: arrastar sobre elas, ou mover uma das duas alças.
export function filtroDeFaixa({ raiz, nome, n, rotulo, resumo, aoMudar }) {
  let [de, ate] = [0, n - 1];
  const barras = Array.from({ length: n }, () => el("span", { class: "barra" }, el("i"), el("b")));
  const grafico = el("div", { class: "barras", "aria-hidden": "true" }, ...barras);
  const alca = (qual, valor) => el("input", {
    type: "range", min: 0, max: n - 1, step: 1, value: valor, "aria-label": `${nome}, ${qual}`,
    oninput: () => definir(...(qual === "de" ? [Math.min(Number(a.value), ate), ate] : [de, Math.max(Number(b.value), de)])),
  });
  const a = alca("de", 0);
  const b = alca("até", n - 1);
  const texto = el("output", {});
  raiz.append(el("div", { class: "titulo-filtro" }, el("h3", {}, nome), texto), grafico, el("div", { class: "alcas" }, a, b));

  function pintar() {
    [a.value, b.value] = [de, ate];
    a.style.zIndex = de > n / 2 ? 2 : 1;
    for (const [i, v] of [[a, de], [b, ate]]) i.setAttribute("aria-valuetext", rotulo(v));
    barras.forEach((s, i) => s.classList.toggle("fora", i < de || i > ate));
    raiz.style.setProperty("--de", de / (n - 1));
    raiz.style.setProperty("--ate", ate / (n - 1));
    texto.textContent = resumo(de, ate);
  }
  function definir(x, y, avisar = true) {
    if (x === de && y === ate) return pintar();
    [de, ate] = [x, y];
    pintar();
    if (avisar) aoMudar(de, ate);
  }
  const indice = (e) => { const r = grafico.getBoundingClientRect(); return limitar(Math.floor(((e.clientX - r.left) / r.width) * n), 0, n - 1); };
  let ancora = null;
  grafico.addEventListener("pointerdown", (e) => { ancora = indice(e); grafico.setPointerCapture(e.pointerId); definir(ancora, ancora); });
  grafico.addEventListener("pointermove", (e) => { if (ancora !== null) { const i = indice(e); definir(Math.min(i, ancora), Math.max(i, ancora)); } });
  for (const t of ["pointerup", "pointercancel"]) grafico.addEventListener(t, () => { ancora = null; });
  pintar();
  return {
    definir: (x, y) => definir(x, y, false),
    contar(total, acesos) {
      const maior = Math.max(...total);
      barras.forEach((s, i) => {
        s.children[0].style.height = `${(total[i] / maior) * 100}%`;
        s.children[1].style.height = `${(acesos[i] / maior) * 100}%`;
      });
    },
  };
}

export function filtroDeBotoes({ raiz, nome, itens, classe, aoAlternar }) {
  const botoes = itens.map(({ valor, texto, desenho }) => {
    const conta = el("span", { class: "conta" });
    const barra = el("i");
    const botao = el("button", { type: "button", "aria-pressed": "false", onclick: () => aoAlternar(valor) });
    if (desenho) botao.insertAdjacentHTML("beforeend", desenho);
    botao.append(el("span", { class: "nome" }, texto), conta, el("span", { class: "trilho", "aria-hidden": "true" }, barra));
    return { valor, botao, conta, barra };
  });
  raiz.append(el("div", { class: "titulo-filtro" }, el("h3", {}, nome)), el("div", { class: classe }, ...botoes.map((b) => b.botao)));
  return {
    atualizar(escolhidos, contagem) {
      const maior = Math.max(1, ...contagem);
      for (const b of botoes) {
        b.botao.setAttribute("aria-pressed", escolhidos.has(b.valor));
        b.botao.classList.toggle("apagado", escolhidos.size > 0 && !escolhidos.has(b.valor));
        b.conta.textContent = contagem[b.valor];
        b.barra.style.width = `${(contagem[b.valor] / maior) * 100}%`;
      }
    },
  };
}

export const opcoesDeFaixa = FAIXAS.map((texto, valor) => ({ texto, valor })).reverse();
export const opcoesDeFormato = FORMATOS.map((texto, valor) => ({ texto, valor, desenho: icone(valor) }));

// No celular os filtros viram abas: um por vez, sempre acima do palco.
export function abasDeFiltro() {
  const abas = [...document.querySelectorAll("#abas button")];
  for (const aba of abas) {
    aba.addEventListener("click", () => {
      const aberta = aba.getAttribute("aria-expanded") === "true";
      for (const outra of abas) {
        const abre = outra === aba && !aberta;
        outra.setAttribute("aria-expanded", abre);
        $(outra.getAttribute("aria-controls")).classList.toggle("aberto", abre);
      }
    });
  }
}
