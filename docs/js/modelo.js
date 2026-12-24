// Dados e contas do painel. Tudo vem de dados.json, gerado por scripts/gerar_painel.py.
export const FAIXAS = ["Entrada", "Intermediário", "Intermediário alto", "Topo de linha"];
export const FORMATOS = ["Celular", "Tablet", "Dobrável"];
export const DOBRAVEL = 2;
export const MINIMO_MODELOS = 3;
export const POUCOS_MODELOS = 15;
const CHAVES_FAIXA = ["entrada", "intermediario", "intermediario_alto", "flagship"];

export const numero = (v) => Math.round(v).toLocaleString("pt-BR");
export const dolar = (v) => `US$\u00a0${numero(v)}`;
export const pct = (v) => {
  const p = Math.round(v * 100);
  return `${p > 0 ? "+" : p < 0 ? "−" : ""}${Math.abs(p)}%`;
};
export const gigas = (v) => (v === null ? "Não informado" : v >= 1024 ? `${v / 1024} TB` : `${String(v).replace(".", ",")} GB`);
export const unicos = (lista) => [...new Set(lista)];
export const maisComum = (lista) => {
  const n = new Map();
  for (const v of lista) n.set(v, (n.get(v) ?? 0) + 1);
  return [...n].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0][0];
};
// Média geométrica de cobrado sobre sugerido. Sem filtro, é a diferença da marca no modelo.
export const diferencaMedia = (lista) => Math.expm1(lista.reduce((s, a) => s + a.razao, 0) / lista.length);

export function preparar({ colunas, marcas, aparelhos, premio, calculadora }) {
  const lista = aparelhos.map((linha, id) => {
    const a = Object.fromEntries(colunas.map((nome, i) => [nome, linha[i]]));
    a.id = id;
    a.nomeMarca = marcas[a.marca];
    a.titulo = a.nome.startsWith(a.nomeMarca) ? a.nome : `${a.nomeMarca} ${a.nome}`;
    a.razao = Math.log(a.preco / a.sugerido);
    a.diferenca = a.preco / a.sugerido - 1;
    return a;
  });
  return { lista, marcas, premio, calculadora };
}

// Parcelas da ficha em log, medidas a partir de um intermediário comum de 8 GB, 128 GB e câmera frontal de 16 MP.
export function parcelas(c, ficha) {
  return {
    faixa: c.faixa[CHAVES_FAIXA[ficha.faixa]],
    formato: ficha.formato === DOBRAVEL ? c.dobravel : 0,
    ram: ficha.ram === null ? null : c.log_ram * Math.log(ficha.ram / 8),
    armazenamento: ficha.armazenamento === null
      ? c.sem_armazenamento - c.armazenamento_gb * 128
      : c.armazenamento_gb * (ficha.armazenamento - 128),
    camera: c.camera[ficha.camera],
  };
}

const soma = (p) => Object.values(p).reduce((s, v) => s + v, 0);
export const estimar = (c, nomeMarca, ficha) => Math.exp(c.base + c.marca[nomeMarca] + soma(parcelas(c, ficha)));

// Do ponto de partida até o preço cobrado: ficha, diferença média da marca e o que é só do aparelho.
export function decompor(c, a) {
  const p = parcelas(c, a);
  const logSugerido = Math.log(a.sugerido);
  // Duas versões da Huawei têm a RAM informada como faixa: a parcela dela é o que falta para o sugerido.
  if (p.ram === null) p.ram = logSugerido - c.base - soma(p);
  const marca = c.marca[a.nomeMarca];
  return { partida: Math.exp(c.base), parcelas: p, sugerido: a.sugerido, marca, resto: a.razao - marca, preco: a.preco };
}

// Opções da montagem: só o que cada marca tem na base.
const crescente = (a, b) => (a === null) - (b === null) || a - b;
export function completarFicha(lista, pedido) {
  const f = { ...pedido };
  const campo = (chave, itens) => {
    const valores = unicos(itens.map((a) => a[chave])).sort(crescente);
    if (!valores.includes(f[chave])) f[chave] = maisComum(itens.map((a) => a[chave]));
    return valores;
  };
  const daMarca = lista.filter((a) => a.marca === f.marca);
  const faixas = campo("faixa", daMarca);
  const daFaixa = daMarca.filter((a) => a.faixa === f.faixa);
  const formatos = campo("formato", daFaixa);
  const tipo = daFaixa.filter((a) => a.formato === f.formato);
  const rams = campo("ram", tipo.filter((a) => a.ram !== null));
  const armazenamentos = campo("armazenamento", tipo);
  if (!tipo.some((a) => a.camera === f.camera)) f.camera = maisComum(tipo.map((a) => a.camera));
  return { ficha: f, tipo, opcoes: { faixa: faixas, formato: formatos, ram: rams, armazenamento: armazenamentos } };
}
