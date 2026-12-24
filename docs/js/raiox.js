// Raio-x: o preço de um aparelho decomposto peça por peça, e a busca para achar qualquer um deles.
import { DOBRAVEL, FAIXAS, FORMATOS, decompor, dolar, gigas, pct } from "./modelo.js";
import { $, el } from "./util.js";
import { frente } from "./desenhos.js";

const virgula = (v) => String(v).replace(".", ",");

export function criarRaiox({ dados, aoEscolher }) {
  const c = dados.calculadora;
  // Com o raio-x em duas colunas, a conta fechada deixaria metade do quadro vazia.
  if (matchMedia("(min-width: 760px) and (max-width: 1179px)").matches) document.querySelector(".peca-a-peca").open = true;

  function mostrar(a) {
    const d = decompor(c, a);
    const p = d.parcelas;
    const passos = [
      [`Processador: ${FAIXAS[a.faixa].toLowerCase()}`, p.faixa, "peca"],
      a.formato === DOBRAVEL && ["Tela dobrável", p.formato, "peca"],
      [a.ram === null ? "RAM: 8 ou 12 GB" : `RAM: ${gigas(a.ram)}`, p.ram, "peca"],
      [a.armazenamento === null ? "Armazenamento: sem dado" : `Armazenamento: ${gigas(a.armazenamento)}`, p.armazenamento, "peca"],
      [`Câmera frontal: ${virgula(a.camera)} MP`, p.camera, "peca"],
      ["total", "A ficha sugere", d.sugerido],
      [`Média da marca ${a.nomeMarca}`, d.marca, "marca"],
      ["Só deste aparelho", d.resto, "resto"],
      ["total", "Preço cobrado", d.preco],
    ].filter(Boolean);
    let nivel = d.partida;
    const niveis = [nivel];
    for (const s of passos) if (s[0] !== "total") niveis.push(nivel *= Math.exp(s[1]));
    const maior = Math.max(...niveis);
    const x = (v) => (v / maior) * 100;
    nivel = d.partida;
    const linhas = [["total", "Celular de partida", d.partida], ...passos].map((s, i) => {
      const atraso = `--i:${i}`;
      if (s[0] === "total") {
        const tipo = s[1] === "Preço cobrado" ? "total cobrado" : i ? "total" : "total partida";
        return el("li", { class: tipo, style: atraso }, el("span", { class: "nome" }, s[1]),
          el("span", { class: "trilho" }, el("i", { style: `left:0;width:${x(s[2])}%` })), el("b", {}, dolar(s[2])));
      }
      const [antes, depois] = [nivel, (nivel *= Math.exp(s[1]))];
      const [esq, dir] = [x(Math.min(antes, depois)), x(Math.max(antes, depois))];
      const nulo = Math.abs(s[1]) < 0.005;
      return el("li", { class: `${s[2]} ${s[1] >= 0 ? "sobe" : "desce"}`, style: atraso }, el("span", { class: "nome" }, s[0]),
        el("span", { class: "trilho" }, el("i", { style: `left:${esq}%;width:max(2px,${dir - esq}%)` })), el("span", { class: "pct" }, nulo ? "0%" : pct(Math.expm1(s[1]))));
    });
    $("rx-desenho").innerHTML = frente(a);
    $("rx-nome").textContent = a.titulo;
    $("rx-ficha").textContent = `${FORMATOS[a.formato]} de ${a.ano}`;
    $("rx-preco").textContent = dolar(a.preco);
    const passa = a.preco - a.sugerido;
    $("rx-distancia").textContent = Math.abs(a.diferenca) < 0.005 ? "Igual à ficha"
      : `${dolar(Math.abs(passa))} ${passa > 0 ? "acima" : "abaixo"} da ficha`;
    $("rx-distancia").className = passa > 0 ? "sobe" : "desce";
    $("rx-cascata").replaceChildren(...linhas);
    const r = Math.round(Math.expm1(d.resto) * 100);
    const { pct: media, lo, hi } = dados.premio[a.nomeMarca];
    const daMarca = lo < 0 && hi > 0 ? `Não dá para dizer se a ${a.nomeMarca} cobra acima ou abaixo da média das marcas.`
      : `${a.nomeMarca} cobra em média ${Math.abs(Math.round(media))}% ${media > 0 ? "acima" : "abaixo"} da ficha.`;
    $("rx-frase").textContent = `${daMarca} ${Math.abs(r) <= 3 ? "Este aparelho segue a média dela." : `Este aparelho sai ${Math.abs(r)}% ${r > 0 ? "mais caro" : "mais barato"} que o comum nela.`}`;
  }

  // Busca com lista de sugestões.
  const [campo, sugestoes] = [$("busca"), $("sugestoes")];
  const limpo = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const indice = dados.lista.map((a) => [a, limpo(`${a.titulo} ${a.ano}`)]);
  let achados = [];
  let marcado = -1;
  const fechar = () => { sugestoes.hidden = true; campo.setAttribute("aria-expanded", "false"); campo.removeAttribute("aria-activedescendant"); marcado = -1; };
  const escolher = (a) => { campo.value = ""; fechar(); aoEscolher(a); };
  function sugerir() {
    const termos = limpo(campo.value).split(/\s+/).filter(Boolean);
    if (!termos.length) return fechar();
    achados = indice.filter(([, t]) => termos.every((x) => t.includes(x))).sort((p, q) => q[0].ano - p[0].ano).slice(0, 7).map(([a]) => a);
    marcado = -1;
    sugestoes.replaceChildren(...achados.map((a, i) => el("li", { role: "option", id: `s${i}`, "aria-selected": "false", onpointerdown: (e) => { e.preventDefault(); escolher(a); } },
      el("span", {}, a.titulo), el("span", { class: "conta" }, `${a.ano} · ${dolar(a.preco)}`))));
    if (!achados.length) sugestoes.append(el("li", { class: "vazio" }, "Nenhum aparelho da base tem esse nome."));
    sugestoes.hidden = false;
    campo.setAttribute("aria-expanded", "true");
  }
  campo.addEventListener("input", sugerir);
  campo.addEventListener("focus", sugerir);
  campo.addEventListener("blur", fechar);
  campo.addEventListener("keydown", (e) => {
    if (e.key === "Escape") return fechar();
    if (e.key === "Enter" && achados.length && !sugestoes.hidden) { e.preventDefault(); return escolher(achados[Math.max(0, marcado)]); }
    if (!["ArrowDown", "ArrowUp"].includes(e.key) || !achados.length) return;
    e.preventDefault();
    marcado = (marcado + (e.key === "ArrowDown" ? 1 : -1) + achados.length) % achados.length;
    [...sugestoes.children].forEach((li, i) => li.setAttribute("aria-selected", i === marcado));
    campo.setAttribute("aria-activedescendant", `s${marcado}`);
  });
  return { mostrar };
}
