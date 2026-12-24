// Aparelhos desenhados em vetor. Nenhum representa uma marca.
import { DOBRAVEL } from "./modelo.js";
const TABLET = 1;

export const icone = (formato) => {
  const [w, h] = [[13, 24], [20, 26], [25, 24]][formato];
  const [x, y] = [(30 - w) / 2, (30 - h) / 2];
  const dobra = formato === DOBRAVEL ? '<path d="M15 3v24" stroke="currentColor" stroke-width="1.5"/>' : "";
  return `<svg viewBox="0 0 30 30" width="30" height="30" aria-hidden="true"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3" fill="none" stroke="currentColor" stroke-width="2"/>${dobra}</svg>`;
};

// De frente, com a tela dividida: até onde a ficha sugere e o que passa disso (ou falta para chegar).
export function frente({ formato, preco, sugerido }) {
  const [w, h] = [[82, 158], [122, 158], [148, 146]][formato];
  const [W, H] = [w + 8, h + 8];
  const maior = Math.max(preco, sugerido);
  const corte = 10 + (h - 12) * (1 - Math.min(preco, sugerido) / maior);
  const acima = preco >= sugerido;
  const dobra = formato === DOBRAVEL ? `<path d="M${W / 2} 5V${H - 5}" stroke="#1c1917" stroke-width="2.5"/>` : "";
  const camera = formato === TABLET ? `<circle cx="${W / 2}" cy="7.4" r="1.6" fill="#8d8073"/>` : `<circle cx="${formato === DOBRAVEL ? W * 0.75 : W / 2}" cy="17" r="3.4" fill="#1c1917"/>`;
  return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">
<defs><clipPath id="tela"><rect x="10" y="10" width="${w - 12}" height="${h - 12}" rx="7"/></clipPath>
<pattern id="falta" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#1f3d36"/><rect width="3" height="7" fill="#25a58f"/></pattern></defs>
<rect x="${W - 5}" y="38" width="4" height="24" rx="2" fill="#6b6056"/>
<rect x="4" y="4" width="${w}" height="${h}" rx="13" fill="#0f0d0c" stroke="#8d8073" stroke-width="2"/>
<g clip-path="url(#tela)"><rect class="tela-ficha" x="10" y="${corte}" width="${w}" height="${h}" fill="#d9cbb8"/>
<rect class="tela-marca" x="10" y="10" width="${w}" height="${corte - 10}" fill="${acima ? "#ec7426" : "url(#falta)"}"/></g>${dobra}${camera}</svg>`;
}

// Aparelho desmontado, em vista isométrica. As peças que a conta mede ficam acesas.
const RETRATO = [[64, 132], [108, 142], [128, 130]];
export const medidas = (f) => ({
  w: RETRATO[f.formato][0],
  h: RETRATO[f.formato][1],
  dobra: f.formato === DOBRAVEL ? 1 : 0,
  chip: 5 + f.faixa * 6,
  ram: 4 + 5.2 * Math.log2(Math.max(1, f.ram)),
  arm: f.armazenamento === null ? 3 : 4 + 4.4 * Math.log2(f.armazenamento / 8),
  semArm: f.armazenamento === null ? 1 : 0,
  camera: f.camera,
});

export function desmontado(m, W, H, abre, nomes) {
  const S = Math.min(1.5, W / 285, H / 372);
  const [cx, meio] = [W / 2 - (W > 500 ? 14 * S : 18), H * 0.5];
  const vao = 102 * S * abre;
  // Projeção isométrica: u é a largura do aparelho, v o comprimento e z a altura na tela.
  const P = (u, v, z) => [cx + (u - v) * 0.866 * S, meio + (u + v) * 0.5 * S - z];
  const poli = (pts) => `M${pts.map((p) => p.map((n) => n.toFixed(1)).join(" ")).join("L")}Z`;
  const placa = (u0, u1, v0, v1, z, r = 9) => {
    const pts = [];
    for (const [cu, cv, a0] of [[u1 - r, v1 - r, 0], [u0 + r, v1 - r, 90], [u0 + r, v0 + r, 180], [u1 - r, v0 + r, 270]]) {
      for (let k = 0; k <= 5; k++) {
        const t = ((a0 + k * 18) * Math.PI) / 180;
        pts.push(P(cu + r * Math.cos(t), cv + r * Math.sin(t), z));
      }
    }
    return poli(pts);
  };
  const [a, b] = [m.w / 2, m.h / 2];
  const metades = m.dobra > 0.5 ? [[-a, -1.5], [1.5, a]] : [[-a, a]];
  const lamina = (z, grossura, topo, lado, extra = "") => metades.map(([p, q]) => {
    const lados = Array.from({ length: grossura }, (_, k) => `<path d="${placa(p, q, -b, b, z - grossura + k)}" fill="${lado}"/>`).join("");
    return `${lados}<path d="${placa(p, q, -b, b, z)}" fill="${topo}" ${extra}/>`;
  }).join("");
  const bloco = (u, v, w, d, alto, z, [topo, frenteCor, lado]) => {
    const [u0, u1, v0, v1, t] = [u - w / 2, u + w / 2, v - d / 2, v + d / 2, z + alto * S];
    return `<path d="${poli([P(u0, v1, z), P(u1, v1, z), P(u1, v1, t), P(u0, v1, t)])}" fill="${frenteCor}"/>`
      + `<path d="${poli([P(u1, v0, z), P(u1, v1, z), P(u1, v1, t), P(u1, v0, t)])}" fill="${lado}"/>`
      + `<path d="${poli([P(u0, v0, t), P(u1, v0, t), P(u1, v1, t), P(u0, v1, t)])}" fill="${topo}"/>`;
  };
  const CHIP = ["#efe0cb", "#8a7664", "#6a5a4c"];
  const PILHA = ["#d8c4aa", "#7b6858", "#5d4f43"];
  // Memória e armazenamento são lâminas empilhadas: mais capacidade, mais lâminas.
  const pilha = (u, v, w, d, alto, z, cada) => {
    let s = "";
    const n = Math.max(1, Math.round(alto / cada));
    for (let k = 0; k < n; k++) s += bloco(u, v, w, d, alto / n - 1.1, z + ((k * alto) / n) * S, k === n - 1 ? CHIP : PILHA);
    return s;
  };
  const [zTela, zPlaca, zTampa] = [vao, 0, -vao];
  const meioPlaca = m.dobra > 0.5 ? a / 2 : 0;
  const lugar = { chip: [meioPlaca, -b * 0.55], ram: [meioPlaca, b * 0.06], arm: [meioPlaca, b * 0.6] };
  const FORA = 'stroke="#9a8c7e" stroke-width="1.5" stroke-dasharray="5 4"';
  let s = lamina(zTampa, 6, "#26211d", "#1f1b18", FORA);
  for (const v of [-b + 15, -b + 34]) {
    const [x, y] = P(-a + 15, v, zTampa);
    s += `<ellipse cx="${x}" cy="${y}" rx="${9 * S}" ry="${5.4 * S}" fill="none" ${FORA}/>`;
  }
  for (const [u, v] of [[a - 3, b - 3], [-a + 3, b - 3], [a - 3, -b + 3]]) {
    const [x, y0] = P(u, v, zTela);
    s += `<path d="M${x} ${y0}V${P(u, v, zTampa)[1]}" stroke="#5a5047" stroke-dasharray="2 5"/>`;
  }
  s += lamina(zPlaca, 6, "#43382e", "#2b2520");
  // Trilhas da placa, do processador até as memórias.
  for (const du of [-9, -3, 3, 9]) {
    s += `<path d="M${P(meioPlaca + du, lugar.chip[1], zPlaca).join(" ")}L${P(meioPlaca + du, lugar.arm[1], zPlaca).join(" ")}" stroke="#8a6a4c" stroke-width="1.2"/>`;
  }
  const lado = 24 + m.chip * 0.55;
  s += bloco(...lugar.chip, lado, lado, 4 + m.chip * 0.35, zPlaca, CHIP);
  const nucleo = lado * 0.27;
  const tampaChip = zPlaca + (4 + m.chip * 0.35) * S;
  s += `<path d="${placa(meioPlaca - nucleo, meioPlaca + nucleo, lugar.chip[1] - nucleo, lugar.chip[1] + nucleo, tampaChip, 2)}" fill="#ec7426"/>`;
  s += pilha(...lugar.ram, 38, 15, m.ram * 0.8, zPlaca, 4.2);
  s += m.semArm > 0.5
    ? `<path d="${placa(meioPlaca - 18, meioPlaca + 18, lugar.arm[1] - 12, lugar.arm[1] + 12, zPlaca, 3)}" fill="none" ${FORA}/>`
    : pilha(...lugar.arm, 36, 24, m.arm * 0.72, zPlaca, 3.2);
  s += lamina(zTela, 4, "rgba(66,57,49,.6)", "rgba(42,36,31,.35)", FORA);
  const [xc, yc] = P(meioPlaca, -b + 11, zTela);
  s += `<ellipse cx="${xc}" cy="${yc}" rx="${8 * S}" ry="${4.8 * S}" fill="#efe0cb"/><ellipse cx="${xc}" cy="${yc}" rx="${3.4 * S}" ry="${2 * S}" fill="#1c1917"/>`;
  if (abre < 0.9) return s;

  // Rótulos: à direita o que a conta mede; com contorno tracejado, o que a base não tem.
  const linha = (de, x, y) => `<path d="M${de[0]} ${de[1]}L${x - 14} ${y}H${x - 6}" stroke="#b9ada0" fill="none"/>`;
  const rotulo = (x, y, fraco, forte) => `<text x="${x}" y="${y - 3}" class="fraco">${fraco}</text><text x="${x}" y="${y + 15}" class="forte">${forte}</text>`;
  const x = Math.min(W - 108, cx + (m.w + m.h) * 0.433 * S + 34);
  for (const [nome, dy, fraco, forte] of [["chip", 14, "Processador", nomes.faixa], ["ram", 56, "Memória RAM", nomes.ram]]) {
    const y = meio + dy * S;
    s += linha(P(lugar[nome][0] + 18, lugar[nome][1], zPlaca + 3), x, y) + rotulo(x, y, fraco, forte);
  }
  // O armazenamento sai pela esquerda, para a linha não cruzar a tampa.
  const pArm = P(lugar.arm[0] - 18, lugar.arm[1] + 12, zPlaca);
  const ponta = cx - (a + b) * 0.866 * S;
  const cabeAoLado = ponta > 118;
  const [xArm, yArm] = cabeAoLado ? [ponta - 114, pArm[1] + 22] : [2, meio + 74 * S];
  s += `<path d="M${pArm.join(" ")}L${cabeAoLado ? `${ponta - 2} ${yArm}` : `${pArm[0] - 12} ${yArm - 16}`}" stroke="#b9ada0"/>` + rotulo(xArm, yArm, "Armazenamento", nomes.armazenamento);
  const yCamera = Math.max(20, yc - 24);
  s += linha([xc, yc], Math.min(xc + 40, W - 104), yCamera) + rotulo(Math.min(xc + 40, W - 104), yCamera, "Câmera frontal", nomes.camera);
  const pTela = P(-a, b * 0.25, zTela);
  s += `<path d="M${pTela.join(" ")}L${pTela[0] - 12} ${pTela[1] - 22}" stroke="#9a8c7e"/>` + rotulo(Math.max(2, pTela[0] - 92), pTela[1] - 45, "Fora da base", "Tela e sistema");
  const pTampa = P(a, b * 0.35, zTampa);
  const xTampa = Math.min(pTampa[0] + 44, W - 136);
  s += linha(pTampa, xTampa, pTampa[1] + 20) + rotulo(xTampa, pTampa[1] + 20, "Fora da base", "Material e câmeras");
  return s;
}
