export const $ = (id) => document.getElementById(id);
export const semMovimento = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export const limitar = (v, a, b) => Math.max(a, Math.min(b, v));
export const suave = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
export const chegada = (t) => 1 - (1 - t) ** 3;

export function el(tag, atributos = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(atributos)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k.startsWith("aria-")) e.setAttribute(k, String(v));
    else if (v !== false && v !== null && v !== undefined) e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...filhos.filter((f) => f !== null && f !== undefined));
  return e;
}

// Anima de 0 a 1 e devolve uma função que interrompe.
export function animar(duracao, passo, curva = suave) {
  if (semMovimento() || duracao <= 0) { passo(1); return () => {}; }
  let quadro = 0;
  let inicio = null;
  const rodar = (agora) => {
    inicio ??= agora;
    const t = Math.min(1, (agora - inicio) / duracao);
    passo(curva(t));
    if (t < 1) quadro = requestAnimationFrame(rodar);
  };
  quadro = requestAnimationFrame(rodar);
  return () => cancelAnimationFrame(quadro);
}
