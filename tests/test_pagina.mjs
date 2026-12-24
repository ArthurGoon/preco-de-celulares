// As contas que a página faz no navegador precisam bater com o modelo. Rodar: node --test tests/test_pagina.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { completarFicha, decompor, diferencaMedia, estimar, preparar } from "../docs/js/modelo.js";

const dados = preparar(JSON.parse(readFileSync(new URL("../docs/dados.json", import.meta.url), "utf8")));
const { lista, marcas, premio, calculadora: c } = dados;
const perto = (a, b, folga, texto) => assert.ok(Math.abs(a - b) <= folga, `${texto}: ${a} e ${b}`);

test("a cascata de cada aparelho sai do ponto de partida e chega ao preço cobrado", () => {
  for (const a of lista) {
    const d = decompor(c, a);
    const ficha = Object.values(d.parcelas).reduce((s, v) => s + v, 0);
    perto(d.partida * Math.exp(ficha), a.sugerido, 0.06, a.titulo);
    perto(d.sugerido * Math.exp(d.marca + d.resto), a.preco, 1e-6, a.titulo);
  }
});

test("a média de cada prateleira é a diferença da marca no modelo", () => {
  marcas.forEach((nome, i) => {
    const media = 100 * diferencaMedia(lista.filter((a) => a.marca === i));
    perto(media, premio[nome].pct, 0.2, nome);
  });
});

test("toda combinação que a montagem permite existe na marca e tem preço finito", () => {
  let total = 0;
  marcas.forEach((nome, marca) => {
    for (const faixa of [0, 1, 2, 3]) for (const formato of [0, 1, 2]) {
      const inicio = completarFicha(lista, { marca, faixa, formato, ram: 8, armazenamento: 128 });
      if (inicio.ficha.faixa !== faixa || inicio.ficha.formato !== formato) continue;
      for (const ram of inicio.opcoes.ram) for (const armazenamento of inicio.opcoes.armazenamento) {
        const { ficha, tipo } = completarFicha(lista, { marca, faixa, formato, ram, armazenamento });
        assert.deepEqual([ficha.ram, ficha.armazenamento], [ram, armazenamento]);
        const reais = tipo.map((a) => a.preco);
        for (const camera of new Set(tipo.map((a) => a.camera))) {
          const preco = estimar(c, nome, { ...ficha, camera });
          assert.ok(preco > 0.45 * Math.min(...reais) && preco < 1.6 * Math.max(...reais), `${nome}, ${camera} MP: ${preco}`);
        }
        total++;
      }
    }
  });
  assert.equal(total, 571);
});

test("levar um aparelho para a montagem mantém a ficha dele, inclusive a câmera", () => {
  for (const a of lista.filter((x) => x.ram !== null)) {
    const { ficha } = completarFicha(lista, a);
    perto(estimar(c, a.nomeMarca, ficha), a.sugerido * Math.exp(c.marca[a.nomeMarca]), 0.2, a.titulo);
  }
});
