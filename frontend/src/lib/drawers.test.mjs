// Pruebas de los cajones 3D (apertura general e individual, piezas interiores, colisiones). Sin dependencias:
//   node --test src/lib/drawers.test.mjs      (desde la carpeta frontend)
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { toGeometry, DRAWER_TRAVEL_RATIO } from "./geometry.js";
import { placeBox, drawerIsOpen, drawerTargets, drawerOffsets, moduleClearances } from "./explodedView.js";
import { pieceDimensionLines } from "./pieceInfo.js";

const REF = JSON.parse(readFileSync(new URL("./__fixtures__/reference-projects.json", import.meta.url), "utf8"));
const modulesOf = (pid) => toGeometry(REF.projects[pid].modules, REF.materials, REF.edgebands);
const all = () => Object.keys(REF.projects).flatMap((pid) => modulesOf(pid).map((g) => ({ pid, g })));
const enginePart = (pid, g, suffix) => REF.projects[pid].modules.find((m) => m.id === g.id).parts.find((p) => p.id.endsWith(suffix));

// Caja alineada [min, max] de una caja colocada.
const aabb = (p) => ({
  min: [p.center.x - p.size.x / 2, p.center.y - p.size.y / 2, p.center.z - p.size.z / 2],
  max: [p.center.x + p.size.x / 2, p.center.y + p.size.y / 2, p.center.z + p.size.z / 2],
});
// Volumen común de dos cajas (0 si solo se tocan).
const overlap = (a, b) => [0, 1, 2].reduce((v, i) => v * Math.max(0, Math.min(a.max[i], b.max[i]) - Math.max(a.min[i], b.min[i])), 1);

test("proyectos de referencia: un cajón por cada frente de cajón del motor", () => {
  const count = Object.fromEntries(all().map(({ g }) => [g.name, g.drawers.length]));
  assert.equal(count["Clóset 2 puertas + 2 cajones"], 2);
  assert.equal(count["Cajonera 600"], 3);
  assert.equal(count["Mueble suspendido 800"], 2);
  assert.equal(count["Bajo 800 · 2 puertas"], 0);
  for (const { g } of all()) for (const d of g.drawers) assert.equal(d.complete, true, `${g.name}: faltan piezas de la caja`);
});

test("cada cajón se dibuja con frente, dos laterales, frente y trasera interiores y fondo", () => {
  for (const { g } of all()) for (const d of g.drawers) {
    const boxes = g.boxes.filter((b) => b.drawerIndex === d.index);
    const names = boxes.map((b) => b.part.name).sort();
    assert.deepEqual(names, ["Fondo cajón", "Frente caj\u00f3n " + (d.index + 1), "Frente/trasera interior cajón", "Frente/trasera interior cajón", "Lateral cajón", "Lateral cajón"].sort(), g.name);
    assert.equal(boxes.filter((b) => b.illustrative).length, 5, "las cinco piezas interiores son de posición ilustrativa");
  }
});

test("las piezas interiores usan las medidas del motor (largo, ancho, espesor) sin cambiarlas", () => {
  for (const { pid, g } of all()) {
    if (!g.drawers.length) continue;
    for (const suffix of ["-dbs", "-dbf", "-dbb"]) {
      const ep = enginePart(pid, g, suffix);
      const boxes = g.boxes.filter((b) => b.part.id === ep.id);
      assert.equal(boxes.length, ep.qty, `${g.name} ${suffix}: una caja por unidad del despiece`);
      for (const bx of boxes) {
        const dims = bx.b.slice(3).sort((a, b) => a - b);
        assert.deepEqual(dims, [ep.length, ep.width, ep.thickness].sort((a, b) => a - b), `${g.name} ${suffix}`);
        const vals = pieceDimensionLines({ x: bx.b[3], y: bx.b[4], z: bx.b[5] }, bx.part.thickness, bx.part).map((l) => l.value).sort((a, b) => a - b);
        assert.deepEqual(vals, [ep.length, ep.width].sort((a, b) => a - b), "las cotas muestran largo y ancho");
      }
      assert.deepEqual(boxes.map((b) => b.copy).sort((a, b) => a - b), [...Array(ep.qty).keys()], "números de copia");
    }
  }
});

test("recorrido: 85 % del largo de la caja (corredera); cajonera de cocina 450 → 383 mm", () => {
  const g = modulesOf("prj_cocina").find((m) => m.name === "Cajonera 600");
  for (const d of g.drawers) assert.equal(d.travel, Math.round(DRAWER_TRAVEL_RATIO * 450));
  assert.equal(g.drawers[0].travel, 383);
});

test("cerrados: las cajas de cajón quedan dentro del mueble sin atravesar ninguna pieza", () => {
  for (const { g } of all()) {
    if (!g.drawers.length) continue;
    const placed = g.boxes.map((b) => ({ b, p: aabb(placeBox(b, g.outer, {})) }));
    const inner = placed.filter(({ b }) => b.illustrative);
    const fixed = placed.filter(({ b }) => b.drawerIndex == null);
    const fits = Object.fromEntries(g.drawers.map((d) => [d.index, d.fitsDepth]));
    for (const a of inner) {
      for (const c of fixed) {
        // El suspendido de baño tiene el error del motor «corredera no cabe» (450 > 447): solo ahí la caja toca el fondo.
        if (!fits[a.b.drawerIndex] && c.b.role === "back") continue;
        assert.ok(overlap(a.p, c.p) < 1e-6, `${g.name}: ${a.b.part.name} atraviesa ${c.b.part.name}`);
      }
      // y dentro del contorno del mueble
      assert.ok(a.p.min[0] >= 0 && a.p.max[0] <= g.outer.width && a.p.min[1] >= 0 && a.p.max[1] <= g.outer.height && a.p.min[2] >= 0);
    }
    // cajones distintos no se cruzan entre sí
    for (const a of inner) for (const c of inner) if (a.b.drawerIndex !== c.b.drawerIndex) assert.ok(overlap(a.p, c.p) < 1e-6);
  }
});

test("el motor avisa que la corredera no cabe en el suspendido de baño y el dibujo lo marca (fitsDepth)", () => {
  const g = modulesOf("prj_bano").find((m) => m.name === "Mueble suspendido 800");
  assert.ok(REF.projects.prj_bano.warnings.includes("slide_depth"));
  assert.ok(g.drawers.every((d) => d.fitsDepth === false));
  const c = modulesOf("prj_cocina").find((m) => m.name === "Cajonera 600");
  assert.ok(c.drawers.every((d) => d.fitsDepth === true));
});

test("abiertos: frente y caja avanzan juntos, solo hacia delante, sin atravesar el mueble ni las puertas cerradas", () => {
  for (const { g } of all()) {
    if (!g.drawers.length) continue;
    const offs = drawerOffsets(g, Object.fromEntries(g.drawers.map((d) => [d.index, 1])));
    for (const b of g.boxes) {
      const closed = placeBox(b, g.outer, {});
      const open = placeBox(b, g.outer, { drawerOffsets: offs });
      const expect = b.drawerIndex != null ? g.drawers[b.drawerIndex].travel : 0;
      assert.ok(Math.abs(open.center.z - closed.center.z - expect) < 1e-9, `${g.name} ${b.part.name}`);
      assert.equal(open.center.x, closed.center.x); assert.equal(open.center.y, closed.center.y);
    }
    const placed = g.boxes.map((b) => ({ b, p: aabb(placeBox(b, g.outer, { drawerOffsets: offs })) }));
    for (const a of placed.filter(({ b }) => b.illustrative)) for (const c of placed.filter(({ b }) => b.drawerIndex == null && b.role !== "back")) {
      assert.ok(overlap(a.p, c.p) < 1e-6, `${g.name}: ${a.b.part.name} abierto atraviesa ${c.b.part.name}`);
    }
  }
});

test("apertura general e individual: el botón abre o cierra todos; cada cajón se invierte por separado", () => {
  assert.equal(drawerIsOpen("m~0", false, {}), false);
  assert.equal(drawerIsOpen("m~0", true, {}), true);
  assert.equal(drawerIsOpen("m~0", false, { "m~0": true }), true);
  assert.equal(drawerIsOpen("m~0", true, { "m~0": false }), false);
  assert.equal(drawerIsOpen("m~1", true, { "m~0": false }), true);
  const g = modulesOf("prj_cocina").find((m) => m.name === "Cajonera 600");
  assert.deepEqual(drawerTargets(g, true, {}), { 0: 1, 1: 1, 2: 1 });
  assert.deepEqual(drawerTargets(g, false, { [g.drawers[1].key]: true }), { 0: 0, 1: 1, 2: 0 });
  assert.deepEqual(drawerOffsets(g, { 1: 0.5 }), { 0: 0, 1: 191.5, 2: 0 });
  assert.deepEqual(drawerOffsets(g, { 1: 7 }), { 0: 0, 1: 383, 2: 0 }, "se limita a 0..1");
});

test("compatibilidad: vista interior, vista explotada y puertas", () => {
  const g = modulesOf("prj_closet").find((m) => m.name.startsWith("Clóset 2 puertas"));
  const offs = drawerOffsets(g, { 0: 1, 1: 1 });
  const front = g.boxes.find((b) => b.drawerIndex === 0 && !b.illustrative);
  const side = g.boxes.find((b) => b.drawerIndex === 0 && b.illustrative);
  // interior: el frente se oculta y la caja se ve
  assert.equal(placeBox(front, g.outer, { interior: true, drawerOffsets: offs }).visible, false);
  assert.equal(placeBox(side, g.outer, { interior: true, drawerOffsets: offs }).visible, true);
  // explotada: el recorrido se suma a la separación
  const exploded = placeBox(side, g.outer, { explosion: 1 }).center.z;
  assert.ok(Math.abs(placeBox(side, g.outer, { explosion: 1, drawerOffsets: offs }).center.z - exploded - g.drawers[0].travel) < 1e-9);
  // puertas abiertas: las puertas no se mueven con los cajones y los cajones no giran
  const cl = moduleClearances(modulesOf("prj_closet"), REF.projects.prj_closet.space)[g.id];
  const door = g.boxes.find((b) => b.door);
  assert.deepEqual(placeBox(door, g.outer, { open: 1, clearance: cl, drawerOffsets: offs }), placeBox(door, g.outer, { open: 1, clearance: cl }));
  assert.equal(placeBox(front, g.outer, { open: 1, clearance: cl }).angleY, 0);
});

test("las demás piezas mantienen su índice (claves de selección) al añadir las cajas de cajón", () => {
  for (const { g } of all()) {
    const firstInner = g.boxes.findIndex((b) => b.illustrative);
    if (firstInner < 0) continue;
    assert.ok(g.boxes.slice(firstInner).every((b) => b.illustrative), `${g.name}: las cajas de cajón van al final`);
  }
});
