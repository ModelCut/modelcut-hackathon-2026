import { test } from "node:test";
import assert from "node:assert/strict";
import { alignWithNeighbors, moduleKind, findReference, describeChanges } from "./alignModules.js";

const base = (id, x, height = 870, plinth = 100, extra = {}) => ({ id, template: "base", x, wall: "A", params: { width: 600, height, plinth, depth: 560, ...extra } });
const wall = (id, x, elevation = 1450, height = 700) => ({ id, template: "wall", x, wall: "A", params: { width: 600, height, elevation, depth: 330 } });

test("tipos: bajo, superior, torre", () => {
  assert.equal(moduleKind(base("a", 0)), "base");
  assert.equal(moduleKind(wall("w", 0)), "upper");
  assert.equal(moduleKind({ template: "tall", params: { height: 2100 } }), "tall");
  assert.equal(moduleKind({ template: "closet", params: { height: 2200 } }), "tall");
});

test("bajo: iguala alto y zócalo con el vecino más cercano de la misma pared", () => {
  const mods = [base("a", 0), base("b", 600, 900, 120), base("c", 3000, 850), wall("w", 600)];
  const r = alignWithNeighbors(mods, "b");
  assert.equal(r.reference.id, "a");
  assert.deepEqual(r.modules.find((m) => m.id === "b").params, { width: 600, height: 870, plinth: 100, depth: 560 });
  assert.equal(describeChanges(r.changes), "alto 900 → 870 mm, zócalo 120 → 100 mm");
  assert.deepEqual(mods[1].params.height, 900); // sin mutar
  assert.equal(r.modules.find((m) => m.id === "w"), mods[3]); // los demás no cambian
});

test("superior: iguala elevación y alto; ignora bajos, otras paredes y muebles solo de visualización", () => {
  const mods = [wall("w1", 0, 1500, 720), { ...wall("w2", 600, 1400, 600) }, { ...wall("w3", 1200, 1300, 500), visual_only: true }, { ...wall("w4", 600), wall: "B" }];
  const r = alignWithNeighbors(mods, "w2");
  assert.equal(r.reference.id, "w1");
  const p = r.modules.find((m) => m.id === "w2").params;
  assert.equal(p.elevation, 1500);
  assert.equal(p.height, 720);
});

test("sin vecino, torres y ya alineado", () => {
  assert.match(alignWithNeighbors([base("a", 0)], "a").error, /No hay otro mueble bajo/);
  assert.match(alignWithNeighbors([{ id: "t", template: "tall", params: { height: 2100 } }, base("a", 600)], "t").error, /torres/);
  const r = alignWithNeighbors([base("a", 0), base("b", 600)], "b");
  assert.deepEqual(r.changes, []);
});

test("avisos: cambio grande de alto y cajones que pierden altura", () => {
  const r = alignWithNeighbors([base("a", 0, 600), base("b", 600, 870, 100, { drawers: 3 })], "b");
  assert.equal(r.warnings.length, 2);
  assert.equal(findReference([base("a", 0), base("b", 600)], "zz"), null);
});
