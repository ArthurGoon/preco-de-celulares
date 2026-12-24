// Monte o seu: a ficha escolhida muda o desenho, o preço e o que cada marca cobraria por ela.
import { DOBRAVEL, FAIXAS, FORMATOS, completarFicha, dolar, estimar, gigas, parcelas, pct } from "./modelo.js";
import { $, animar, el, semMovimento } from "./util.js";
import { desmontado, icone, medidas } from "./desenhos.js";

const arredondar = (v) => Math.round(v / 10) * 10;
const ESCALAS = [200, 300, 500, 750, 1000, 1500, 2000, 3000, 4000];
const GRUPOS = [["faixa", "Processador"], ["formato", "Formato"], ["ram", "Memória RAM"], ["armazenamento", "Armazenamento"]];

export function criarMontagem(dados) {
  const { lista, marcas, calculadora: c } = dados;
  const preco = (f) => estimar(c, marcas[f.marca], f);
  let ficha = null;
  let atual = null; // medidas do desenho, para animar de onde estava
  let abre = 1;
  let parar = () => {};

  const linhas = marcas.map((nome, i) => {
    const barra = el("i");
    const valor = el("span", { class: "preco" });
    const botao = el("button", { type: "button", onclick: () => mudar({ marca: i }) }, el("span", { class: "nome" }, nome), el("span", { class: "trilho", "aria-hidden": "true" }, barra), valor);
    $("m-marcas").append(botao);
    return { i, nome, botao, barra, valor };
  });
  const grupos = GRUPOS.map(([chave, nome]) => {
    const caixa = el("div", { class: `opcoes ${chave}` });
    $("m-opcoes").append(el("fieldset", {}, el("legend", {}, nome), caixa));
    return { chave, nome, caixa };
  });

  function hodometro(valor) {
    const texto = arredondar(valor).toLocaleString("pt-BR");
    const caixa = $("m-preco");
    // As casas são contadas da direita, para a unidade girar sempre no mesmo lugar.
    while (caixa.children.length > texto.length) caixa.firstChild.remove();
    while (caixa.children.length < texto.length) caixa.prepend(el("span", { class: "casa" }));
    [...texto].forEach((t, i) => {
      const casa = caixa.children[i];
      if (t === ".") { casa.className = "ponto"; casa.textContent = "."; return; }
      if (!casa.firstElementChild) {
        casa.className = "casa";
        casa.replaceChildren(el("span", { class: "rolo" }, ...Array.from({ length: 10 }, (_, d) => el("i", {}, String(d)))));
        casa.getBoundingClientRect();
      }
      casa.firstElementChild.style.transform = `translateY(${-10 * Number(t)}%)`;
    });
  }

  function desenhar() {
    const svg = $("m-desenho");
    const [W, H] = [svg.clientWidth || 440, svg.clientHeight || 520];
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.innerHTML = desmontado(atual, W, H, abre, {
      faixa: FAIXAS[ficha.faixa], ram: gigas(ficha.ram), camera: `${String(ficha.camera).replace(".", ",")} MP`,
      armazenamento: ficha.armazenamento === null ? "Sem dado" : gigas(ficha.armazenamento),
    });
  }

  function animarDesenho(destino) {
    parar();
    if (!atual) { atual = destino; return desenhar(); }
    const de = { ...atual };
    parar = animar(420, (k) => {
      for (const campo of Object.keys(destino)) atual[campo] = de[campo] + (destino[campo] - de[campo]) * k;
      desenhar();
    });
  }

  function mostrarFaixa(valor, tipo) {
    const [baixo, alto] = c.folga[ficha.formato === DOBRAVEL ? "dobravel" : "comum"].map((f) => valor * Math.exp(f));
    const reais = tipo.map((a) => a.preco);
    const [min, max] = [Math.min(baixo, ...reais) * 0.94, Math.max(alto, ...reais) * 1.04];
    const x = (v) => `${((v - min) / (max - min)) * 100}%`;
    $("m-faixa").replaceChildren(
      el("i", { class: "banda", style: `left:${x(baixo)};right:calc(100% - ${x(alto)})` }),
      ...reais.map((v) => el("i", { class: "real", style: `left:${x(v)}` })),
      el("i", { class: "estimado", style: `left:${x(valor)}` }),
      ...[baixo, alto].map((v) => el("span", { style: `left:clamp(30px,${x(v)},100% - 30px)` }, dolar(arredondar(v)))));
    $("m-folga").textContent = `Na base toda, 8 de cada 10 preços reais caem na faixa marrom. Em algumas marcas, como a Oppo, são menos.`;
    const [a, b] = [Math.min(...reais), Math.max(...reais)];
    const deste = `${FORMATOS[ficha.formato].toLowerCase()} com processador ${FAIXAS[ficha.faixa].toLowerCase()}`;
    $("m-reais").textContent = tipo.length === 1 ? `Na base há uma versão assim da ${marcas[ficha.marca]} (${deste}): ${dolar(a)}.`
      : `Os traços são as ${tipo.length} versões da ${marcas[ficha.marca]} desse tipo (${deste}): de ${dolar(a)} a ${dolar(b)}.`;
  }

  function mostrarMarcas() {
    const tem = new Set(lista.filter((a) => a.faixa === ficha.faixa && a.formato === ficha.formato).map((a) => a.marca));
    const valores = linhas.map((l) => ({ l, ok: tem.has(l.i), v: estimar(c, l.nome, ficha) })).sort((p, q) => q.ok - p.ok || q.v - p.v);
    const comTipo = valores.filter((o) => o.ok);
    const escala = ESCALAS.find((e) => e >= comTipo[0].v) ?? comTipo[0].v;
    const passo = innerWidth < 760 ? 34 : 27;
    valores.forEach(({ l, ok, v }, k) => {
      l.botao.style.transform = `translateY(${Math.min(k, comTipo.length) * passo}px)`;
      l.botao.classList.toggle("ausente", !ok);
      l.botao.disabled = !ok;
      l.botao.setAttribute("aria-pressed", l.i === ficha.marca);
      l.barra.style.width = ok ? `${(v / escala) * 100}%` : "0";
      l.valor.textContent = ok ? dolar(arredondar(v)) : "";
    });
    const fora = $("m-ausentes");
    const semTipo = valores.filter((o) => !o.ok).map(({ l }) => l).sort((p, q) => p.i - q.i);
    $("m-marcas").style.height = `${comTipo.length * passo + 8}px`;
    fora.hidden = !semTipo.length;
    fora.replaceChildren("Sem aparelho desse tipo na base. Trocar para:", ...semTipo.flatMap((l, k) => [" ", el("span", {}, el("button", { type: "button", onclick: () => mudar({ marca: l.i }) }, l.nome), k < semTipo.length - 1 ? "," : ".")]));
    const [topo, fim] = [comTipo[0], comTipo.at(-1)];
    $("m-titulo-marcas").textContent = comTipo.length > 1
      ? `A mesma ficha iria de ${dolar(arredondar(fim.v))} na ${fim.l.nome} a ${dolar(arredondar(topo.v))} na ${topo.l.nome}`
      : `Só a ${topo.l.nome} tem um aparelho desse tipo na base`;
  }

  function mostrarOpcoes(opcoes) {
    for (const { chave, caixa } of grupos) {
      const nomes = { faixa: (v) => FAIXAS[v], formato: (v) => FORMATOS[v], ram: gigas, armazenamento: gigas }[chave];
      const valores = chave === "faixa" ? [3, 2, 1, 0] : chave === "formato" ? [0, 1, 2] : opcoes[chave];
      const foco = caixa.contains(document.activeElement) ? document.activeElement.dataset.valor : null;
      caixa.replaceChildren(...valores.map((v) => {
        const ativa = v === ficha[chave];
        const existe = opcoes[chave].includes(v);
        const b = el("button", { type: "button", "aria-pressed": ativa, disabled: !existe, "data-valor": String(v), onclick: () => mudar({ [chave]: v }) });
        if (chave === "formato") b.insertAdjacentHTML("beforeend", icone(v));
        b.append(el("span", { class: "nome" }, nomes(v)));
        if (!existe) b.append(el("span", { class: "resulta" }, `${marcas[ficha.marca]} não tem`));
        else {
          const muda = Math.expm1(parcelas(c, { ...ficha, [chave]: v })[chave] - parcelas(c, ficha)[chave]);
          b.append(el("span", { class: "resulta" }, ativa ? "escolhido" : Math.abs(muda) < 0.005 ? "igual" : pct(muda)));
        }
        return b;
      }));
      if (foco) caixa.querySelector(`[data-valor="${foco}"]`)?.focus();
    }
  }

  // Quando a marca não tem a combinação pedida, outras peças mudam junto. Isso é dito, não escondido.
  function avisar(antes, depois, pedido) {
    const nomes = {
      faixa: (v) => `processador ${FAIXAS[v].toLowerCase()}`, formato: (v) => FORMATOS[v].toLowerCase(), ram: (v) => `${gigas(v)} de RAM`,
      armazenamento: (v) => (v === null ? "armazenamento sem dado" : `${gigas(v)} de armazenamento`), camera: (v) => `câmera frontal de ${String(v).replace(".", ",")} MP`,
    };
    const queria = { ...antes, ...pedido };
    const junto = antes ? Object.keys(nomes).filter((k) => depois[k] !== queria[k]).map((k) => nomes[k](depois[k])) : [];
    $("m-junto").hidden = !junto.length;
    $("m-junto").textContent = junto.length ? `Mudou junto: ${junto.join(", ")}, como é comum na ${marcas[depois.marca]} nesse tipo de aparelho.` : "";
  }

  function mudar(pedido) {
    // Outro tipo de aparelho começa com a câmera mais comum dele.
    const outroTipo = ["marca", "faixa", "formato"].some((k) => k in pedido);
    const { ficha: nova, tipo, opcoes } = completarFicha(lista, { ...ficha, ...(outroTipo && { camera: null }), ...pedido });
    avisar(ficha, nova, pedido);
    ficha = nova;
    const valor = preco(ficha);
    $("m-marca").textContent = marcas[ficha.marca];
    $("m-lido").textContent = `Preço estimado: ${dolar(arredondar(valor))}, marca ${marcas[ficha.marca]}.`;
    $("m-mini").textContent = `${marcas[ficha.marca]}: ${dolar(arredondar(valor))}`;
    hodometro(valor);
    mostrarFaixa(valor, tipo);
    mostrarMarcas();
    mostrarOpcoes(opcoes);
    animarDesenho(medidas(ficha));
  }

  function desmontar() {
    if (semMovimento()) return;
    animar(1000, (k) => { abre = 0.12 + 0.88 * k; desenhar(); });
  }
  new IntersectionObserver((itens, obs) => {
    if (itens.some((i) => i.isIntersecting)) { obs.disconnect(); desmontar(); }
  }, { threshold: 0.35 }).observe($("m-desenho"));
  let largura = 0;
  new ResizeObserver(() => {
    const w = $("m-desenho").clientWidth;
    if (w !== largura && ficha) { largura = w; desenhar(); }
  }).observe($("m-desenho"));

  mudar({ marca: marcas.indexOf("Samsung"), faixa: 3, formato: 0, ram: 8, armazenamento: 256 });
  return { levar: (a) => mudar({ marca: a.marca, faixa: a.faixa, formato: a.formato, ram: a.ram, armazenamento: a.armazenamento, camera: a.camera }) };
}
