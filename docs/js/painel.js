// Liga tudo: um só conjunto de filtros move o palco, os gráficos de filtro, a frase, a etiqueta e o raio-x.
import { FAIXAS, FORMATOS, MINIMO_MODELOS, diferencaMedia, dolar, numero, pct, preparar } from "./modelo.js";
import { $, el, semMovimento } from "./util.js";
import { criarPalco } from "./palco.js";
import { abasDeFiltro, filtroDeBotoes, filtroDeFaixa, opcoesDeFaixa, opcoesDeFormato } from "./filtros.js";
import { criarRaiox } from "./raiox.js";
import { criarMontagem } from "./montar.js";

const ANOS = Array.from({ length: 12 }, (_, i) => 2014 + i);
const PRECOS = [0, 100, 200, 300, 400, 500, 600, 800, 1000, 1200, 1500, 2000, Infinity];
const N_PRECOS = PRECOS.length - 1;
const faixaDePreco = (v) => PRECOS.findIndex((p) => v < p) - 1;
const nomeDoPreco = (de, ate) => {
  if (de === 0) return ate === N_PRECOS - 1 ? "todos" : `até US$ ${numero(PRECOS[ate + 1] - 1)}`;
  if (ate === N_PRECOS - 1) return `US$ ${numero(PRECOS[de])} ou mais`;
  return `US$ ${numero(PRECOS[de])} a ${numero(PRECOS[ate + 1] - 1)}`;
};
const nomeDoAno = (de, ate) => (de === 0 && ate === 11 ? "todos" : de === ate ? String(ANOS[de]) : `${ANOS[de]} a ${ANOS[ate]}`);

fetch("dados.json")
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`dados.json: ${r.status}`))))
  .then((json) => document.fonts.load('400 14px "Ubuntu Sans"').catch(() => {}).then(() => iniciar(preparar(json))))
  .catch((erro) => { document.body.classList.add("sem-dados"); $("falha").hidden = false; console.error(erro); });

function iniciar(dados) {
  const { lista, marcas, premio } = dados;
  const vazio = () => ({ marcas: new Set(), ano: [0, 11], preco: [0, N_PRECOS - 1], faixas: new Set(), formatos: new Set(), area: null });
  let f = lerEndereco();
  for (const a of lista) [a.iAno, a.iPreco] = [a.ano - ANOS[0], faixaDePreco(a.preco)];

  const testes = {
    ano: (a) => a.iAno >= f.ano[0] && a.iAno <= f.ano[1],
    preco: (a) => a.iPreco >= f.preco[0] && a.iPreco <= f.preco[1],
    faixas: (a) => !f.faixas.size || f.faixas.has(a.faixa),
    formatos: (a) => !f.formatos.size || f.formatos.has(a.formato),
    area: (a) => !f.area || f.area.has(a.id),
    marcas: (a) => !f.marcas.size || f.marcas.has(a.marca),
  };
  // Cada gráfico conta os aparelhos que passam em todos os outros filtros.
  const passam = (menos) => lista.filter((a) => Object.entries(testes).every(([k, t]) => k === menos || t(a)));
  const contar = (itens, chave, n) => { const c = Array(n).fill(0); for (const a of itens) c[a[chave]]++; return c; };
  const alternar = (conjunto, v) => { if (!conjunto.delete(v)) conjunto.add(v); atualizar(); };

  const palco = criarPalco({
    raiz: $("palco"), canvas: $("telas"), rotulos: $("rotulos"), dados,
    aoEscolherMarca: (i) => {
      // Todas as marcas marcadas é o mesmo que nenhuma.
      if (f.marcas.size === marcas.length - 1 && !f.marcas.has(i)) { f.marcas.clear(); atualizar(); } else alternar(f.marcas, i);
    },
    aoEscolherAparelho: escolherNaMao,
    aoSelecionarArea: (ids) => { f.area = ids; atualizar(); },
    aoApontar: mostrarEtiqueta,
  });
  const ano = filtroDeFaixa({ raiz: $("f-ano"), nome: "Ano", n: 12, rotulo: (i) => ANOS[i], resumo: nomeDoAno, aoMudar: (...v) => { f.ano = v; atualizar(); } });
  const preco = filtroDeFaixa({ raiz: $("f-preco"), nome: "Preço cobrado", n: N_PRECOS, rotulo: (i) => nomeDoPreco(i, i), resumo: nomeDoPreco, aoMudar: (...v) => { f.preco = v; atualizar(); } });
  const faixas = filtroDeBotoes({ raiz: $("f-faixa"), nome: "Processador", itens: opcoesDeFaixa, classe: "lista", aoAlternar: (v) => alternar(f.faixas, v) });
  const formatos = filtroDeBotoes({ raiz: $("f-formato"), nome: "Formato", itens: opcoesDeFormato, classe: "formatos", aoAlternar: (v) => alternar(f.formatos, v) });
  const raiox = criarRaiox({ dados, aoEscolher: escolherNaMao });
  const montagem = criarMontagem(dados);
  const deAbertura = lista.find((a) => a.nome === "iPhone 16 Pro 128GB");
  let aparelho = null;
  let naMao = false; // a pessoa escolheu este aparelho, então ele só sai se apagar
  abasDeFiltro();

  function escolherNaMao(a, evento) {
    naMao = true;
    escolher(a, evento);
  }
  function escolher(a, evento) {
    aparelho = a;
    raiox.mostrar(a);
    palco.marcarAparelho(a.id);
    const ponte = $("ponte");
    if (evento && matchMedia("(max-width: 1179px)").matches) {
      $("ponte-nome").textContent = a.titulo;
      $("ponte-preco").textContent = `${dolar(a.preco)} · ${pct(a.diferenca)}`;
      ponte.hidden = false;
    } else ponte.hidden = true;
  }

  // Sem escolha da pessoa, o raio-x mostra o aparelho mais típico entre os acesos.
  function representante(acesos) {
    const media = acesos.reduce((s, a) => s + a.razao, 0) / acesos.length;
    return acesos.reduce((m, a) => {
      const d = Math.abs(a.razao - media) - Math.abs(m.razao - media);
      return d < -0.01 || (d < 0.01 && a.ano > m.ano) ? a : m;
    });
  }

  function atualizar(ms) {
    const semMarca = passam("marcas");
    const acesos = semMarca.filter(testes.marcas);
    const inteira = semMarca.length === lista.length;
    const porMarca = marcas.map(() => []);
    for (const a of semMarca) porMarca[a.marca].push(a);
    palco.atualizar({ acesos: new Set(acesos.map((a) => a.id)), porMarca, escolhidas: f.marcas, inteira }, ms);
    ano.definir(...f.ano);
    preco.definir(...f.preco);
    ano.contar(contar(lista, "iAno", 12), contar(passam("ano"), "iAno", 12));
    preco.contar(contar(lista, "iPreco", N_PRECOS), contar(passam("preco"), "iPreco", N_PRECOS));
    faixas.atualizar(f.faixas, contar(passam("faixas"), "faixa", 4));
    formatos.atualizar(f.formatos, contar(passam("formatos"), "formato", 3));
    mostrarAtivos(acesos);
    if (!aparelho && !acesos.length) escolher(deAbertura);
    if (acesos.length && !(naMao && acesos.includes(aparelho))) {
      naMao = false;
      const tipico = inteira && !f.marcas.size ? deAbertura : representante(acesos);
      if (tipico !== aparelho) escolher(tipico);
    }
    mostrarFrase(acesos, inteira);
    $("nota-margem").textContent = inteira
      ? "Traço claro: margem de erro de 95%. Barra apagada: pode ser acaso. * Menos de 15 modelos."
      : "Médias só do que está no filtro, com 3 modelos ou mais. * Menos de 15 modelos na base.";
    escreverEndereco();
  }

  function mostrarAtivos(acesos) {
    const ativos = [];
    const junta = (texto, tirar) => ativos.push(el("button", { type: "button", class: "ativo", "aria-label": `Tirar o filtro ${texto}`, onclick: () => { tirar(); atualizar(); } }, texto));
    for (const i of f.marcas) junta(marcas[i], () => f.marcas.delete(i));
    if (f.ano[0] > 0 || f.ano[1] < 11) junta(nomeDoAno(...f.ano), () => { f.ano = [0, 11]; });
    for (const i of f.faixas) junta(FAIXAS[i], () => f.faixas.delete(i));
    for (const i of f.formatos) junta(FORMATOS[i], () => f.formatos.delete(i));
    if (f.preco[0] > 0 || f.preco[1] < N_PRECOS - 1) junta(nomeDoPreco(...f.preco), () => { f.preco = [0, N_PRECOS - 1]; });
    if (f.area) junta("Área marcada", () => { f.area = null; });
    $("ativos").replaceChildren(...ativos);
    $("instrucao").hidden = ativos.length > 0;
    $("limpar").hidden = ativos.length < 2;
    const modelos = new Set(acesos.map((a) => a.modelo)).size;
    $("contagem").textContent = acesos.length === lista.length ? `${lista.length} versões de ${modelos} modelos` : `${acesos.length} de ${lista.length} versões`;
    document.body.classList.toggle("filtrado", ativos.length > 0);
  }

  // A frase grande responde sempre ao que está aceso.
  const cor = (texto, sobe) => el("strong", { class: sobe ? "sobe" : "desce" }, texto);
  const distancia = (v) => cor(`${Math.abs(Math.round(v))}% ${v >= 0 ? "acima" : "abaixo"}`, v >= 0);
  const aberta = [...$("frase").childNodes].map((n) => n.cloneNode(true));
  const notaAberta = $("apoio").innerHTML;
  function mostrarFrase(acesos, inteira) {
    const frase = $("frase");
    const apoio = $("apoio");
    if (!acesos.length) {
      frase.textContent = "Nenhum aparelho da base passa nesses filtros.";
      apoio.textContent = "Tire um dos filtros para voltar a ver aparelhos.";
      return;
    }
    if (inteira && !f.marcas.size) {
      frase.replaceChildren(...aberta.map((n) => n.cloneNode(true)));
      apoio.innerHTML = notaAberta;
      return;
    }
    if (inteira && f.marcas.size <= 3) {
      const nomes = [...f.marcas].map((i) => marcas[i]).sort((a, b) => premio[b].pct - premio[a].pct);
      const partes = nomes.flatMap((nome, k) => {
        const { pct: v, lo, hi } = premio[nome];
        const liga = k === 0 ? "" : k === nomes.length - 1 ? " e " : ", ";
        const valor = lo < 0 && hi > 0 ? [cor(pct(v / 100), v >= 0), " (pode ser acaso)"] : [distancia(v)];
        return k === 0 ? [`Com a mesma ficha técnica, ${nome} custa `, ...valor, lo < 0 && hi > 0 ? " em relação à média das marcas" : " da média das marcas"] : [`${liga}${nome}, `, ...valor];
      });
      frase.replaceChildren(...partes, ".");
      const fichas = nomes.map((nome) => {
        const extra = document.querySelector(`template[data-marca="${nome}"]`)?.content.textContent.trim();
        const p = premio[nome];
        return `${nome}: ${p.modelos} modelos, margem de ${pct(p.lo / 100)} a ${pct(p.hi / 100)}.${extra ? ` ${extra}` : ""}`;
      });
      apoio.textContent = fichas.join(" ");
      return;
    }
    apoio.textContent = f.area || f.preco[0] > 0 || f.preco[1] < N_PRECOS - 1
      ? "Escolher pelo preço puxa essa média: os mais caros tendem a ficar acima do que a ficha sugere, e os mais baratos, abaixo."
      : acesos.length === 1 ? "A ficha ao lado mostra de onde vem cada parte do preço."
        : "Nessa média cada aparelho pesa igual, então as marcas com mais aparelhos no filtro puxam o resultado.";
    const grupos = [...f.marcas].map((i) => [marcas[i], acesos.filter((a) => a.marca === i)]);
    if (grupos.length > 1 && grupos.length <= 3 && grupos.every(([, g]) => new Set(g.map((a) => a.modelo)).size >= MINIMO_MODELOS)) {
      const medias = grupos.map(([nome, g]) => [nome, 100 * diferencaMedia(g)]).sort((a, b) => b[1] - a[1]);
      frase.replaceChildren(`Nestas ${numero(acesos.length)} versões, `, ...medias.flatMap(([nome, v], k) => (k === 0 ? [`${nome} custa `, distancia(v), " do que a ficha sugere"]
        : [`${k === medias.length - 1 ? " e " : ", "}${nome}, `, distancia(v)])), ".");
      return;
    }
    const v = 100 * diferencaMedia(acesos);
    frase.replaceChildren(acesos.length === 1 ? "Este aparelho foi cobrado " : `Nestas ${numero(acesos.length)} versões, o preço cobrado fica em média `, distancia(v), " do que a ficha sugere.");
  }

  function mostrarEtiqueta(a, e, livre) {
    const d = $("etiqueta");
    if (!a || e?.pointerType === "touch") { d.classList.remove("visivel"); return; }
    if (d.dataset.id !== String(a.id)) {
      d.dataset.id = a.id;
      d.replaceChildren(el("b", {}, `${a.titulo} (${a.ano})`), el("span", {}, `Cobrado ${dolar(a.preco)}. A ficha sugere ${dolar(a.sugerido)}.`));
    }
    d.classList.add("visivel");
    const { width, height } = d.getBoundingClientRect();
    // Fica fora da prateleira apontada e não cobre a coluna das porcentagens.
    const esq = Math.max(8, Math.min(e.clientX - width / 2, livre.direita - width));
    const topo = livre.topo - height - 6 > livre.limite ? livre.topo - height - 6 : livre.base + 6;
    d.style.transform = `translate(${esq}px, ${topo}px)`;
  }

  // Filtros no endereço da página: dá para guardar ou mandar uma vista pronta.
  function lerEndereco() {
    const q = new URLSearchParams(location.search);
    const g = vazio();
    const indices = (chave, nomes) => new Set((q.get(chave) ?? "").split(",").map((n) => nomes.indexOf(n)).filter((i) => i >= 0));
    const intervalo = (chave, padrao) => {
      const v = /^\d+-\d+$/.test(q.get(chave) ?? "") ? q.get(chave).split("-").map(Number) : padrao;
      return v[0] <= v[1] && v[1] <= padrao[1] ? v : padrao;
    };
    return { ...g, marcas: indices("marca", marcas), faixas: indices("chip", FAIXAS), formatos: indices("formato", FORMATOS), ano: intervalo("ano", g.ano), preco: intervalo("preco", g.preco) };
  }
  function escreverEndereco() {
    const partes = [];
    const junta = (chave, conjunto, nomes) => { if (conjunto.size) partes.push(`${chave}=${[...conjunto].map((i) => encodeURIComponent(nomes[i])).join(",")}`); };
    junta("marca", f.marcas, marcas);
    junta("chip", f.faixas, FAIXAS);
    junta("formato", f.formatos, FORMATOS);
    if (nomeDoAno(...f.ano) !== "todos") partes.push(`ano=${f.ano.join("-")}`);
    if (nomeDoPreco(...f.preco) !== "todos") partes.push(`preco=${f.preco.join("-")}`);
    history.replaceState(null, "", `${location.pathname}${partes.length ? `?${partes.join("&")}` : ""}${location.hash}`);
  }

  $("limpar").addEventListener("click", () => { f = vazio(); atualizar(); });
  for (const b of document.querySelectorAll(".vistas button")) {
    b.addEventListener("click", () => {
      for (const o of document.querySelectorAll(".vistas button")) o.setAttribute("aria-pressed", o === b);
      $("quadro").dataset.vista = b.dataset.vista;
      palco.trocarVista(b.dataset.vista);
    });
  }
  $("de-novo").addEventListener("click", () => palco.abrir());
  $("rx-levar").addEventListener("click", () => {
    montagem.levar(aparelho);
    $("monte").scrollIntoView({ behavior: semMovimento() ? "auto" : "smooth" });
  });
  $("ponte").addEventListener("click", () => { $("ponte").hidden = true; });

  document.body.classList.add("pronto");
  palco.medir();
  atualizar(0);
  palco.abrir();
  let [largura, altura] = [$("palco").clientWidth, $("palco").clientHeight];
  new ResizeObserver(() => {
    const [w, h] = [$("palco").clientWidth, $("palco").clientHeight];
    if (w !== largura || h !== altura) { [largura, altura] = [w, h]; palco.medir(); }
  }).observe($("palco"));

  tabela();
  function tabela() {
    const linhas = marcas.map((m) => [m, premio[m]]).sort((a, b) => b[1].pct - a[1].pct);
    $("tabela").replaceChildren(...linhas.map(([m, p]) => el("tr", {}, el("th", { scope: "row" }, m), el("td", {}, String(p.modelos)), el("td", {}, pct(p.pct / 100)), el("td", {}, `${pct(p.lo / 100)} a ${pct(p.hi / 100)}`))));
  }
}
