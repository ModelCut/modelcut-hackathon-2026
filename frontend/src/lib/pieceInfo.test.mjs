// Pruebas de selección de piezas y cotas. Sin dependencias:
//   node --test src/lib/pieceInfo.test.mjs      (desde la carpeta frontend)
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  pieceKey, findPiece, isSelectable, formatMm, edgeSummary, pieceRows, pieceTitle,
  pieceDimensionLines, moduleDimensionLines, thicknessAxis, dimensionOffset, MODULE_DIM_OFFSET,
  DIM_MODES, assemblyBounds, totalDimensionLines, TOTAL_DIM_OFFSET,
} from "./pieceInfo.js";
import { toGeometry } from "./geometry.js";
import { placeBox } from "./explodedView.js";

const REF = JSON.parse(readFileSync(new URL("./__fixtures__/reference-projects.json", import.meta.url), "utf8"));

// Módulo como lo devuelve compute_project (valores reales del clóset de referencia, ejecutados con el motor).
const outer = { width: 1000, height: 2200, depth: 580, total_depth: 598 };
const parts = [
  { id: "c-side", name: "Lateral", function: "Lateral izquierdo/derecho", role: "carcass", qty: 2, length: 2120, width: 580, thickness: 18,
    cut_length: 2120, cut_width: 580, edges: { L1: 1, L2: 0, W1: 0, W2: 0 }, edge_m: 4.24, grain: "length", visible: true,
    material_id: "mat_b18", edgeband_id: "edg_045", boxes: [[0, 80, 0, 18, 2120, 580], [982, 80, 0, 18, 2120, 580]] },
  { id: "c-door", name: "Puerta", function: "Puerta abatible", role: "front", qty: 2, length: 1754, width: 497, thickness: 18,
    cut_length: 1750, cut_width: 493, edges: { L1: 1, L2: 1, W1: 1, W2: 1 }, edge_m: 9.004, grain: "length", visible: true,
    material_id: "mat_roble", edgeband_id: "edg_2", boxes: [[1.5, 81.5, 580, 497, 1754, 18], [501.5, 81.5, 580, 497, 1754, 18]] },
  { id: "c-back", name: "Fondo", function: "Fondo ranurado", role: "back", qty: 1, length: 2098, width: 978, thickness: 3,
    cut_length: 2098, cut_width: 978, edges: { L1: 0, L2: 0, W1: 0, W2: 0 }, edge_m: 0, grain: "none", visible: true,
    material_id: "mat_hdf", edgeband_id: "edg_045", boxes: [[10, 90, 10, 978, 2098, 3]] },
  { id: "c-dbs", name: "Lateral cajón", role: "drawer", qty: 4, visible: false, boxes: [] },
];
const mats = { mat_b18: { name: "Melamina Blanco 18 mm" }, mat_roble: { name: "Melamina Roble Claro 18 mm" }, mat_hdf: { name: "HDF Blanco 3 mm" } };
const edges = { edg_045: { name: "Canto PVC Blanco 0.45 mm" }, edg_2: { name: "Canto PVC Roble 2 mm" } };
const [g] = toGeometry([{ id: "c", name: "Clóset", outer, parts, materials: {} }], mats, edges);

test("toGeometry: cada caja lleva los datos de su pieza, sin cambiarlos, y su número de copia", () => {
  assert.equal(g.boxes.length, 5); // las piezas invisibles (cajas de cajón) no se dibujan
  const [s0, s1, d0] = g.boxes;
  assert.equal(s0.part.name, "Lateral"); assert.equal(s0.copy, 0); assert.equal(s1.copy, 1);
  assert.equal(s0.part, s1.part, "las copias comparten el mismo objeto de pieza");
  assert.equal(d0.part.length, 1754); assert.equal(d0.part.cut_width, 493);
  assert.equal(d0.part.material_name, "Melamina Roble Claro 18 mm");
  assert.equal(d0.part.edgeband_name, "Canto PVC Roble 2 mm");
  assert.deepEqual(d0.b, [1.5, 81.5, 580, 497, 1754, 18]);
  assert.equal(d0.door, true);
});

test("toGeometry sin catálogo de cantos (compatibilidad): nombre de canto nulo", () => {
  const [h] = toGeometry([{ id: "c", name: "C", outer, parts, materials: {} }], mats);
  assert.equal(h.boxes[0].part.edgeband_name, null);
});

test("claves y búsqueda de piezas", () => {
  assert.equal(pieceKey("c", 2), "c#2");
  const f = findPiece([g], "c#2");
  assert.equal(f.box.part.name, "Puerta"); assert.equal(f.module.id, "c"); assert.equal(f.index, 2);
  assert.equal(findPiece([g], "c#99"), null);
  assert.equal(findPiece([g], "otro#0"), null);
  assert.equal(findPiece([g], null), null);
});

test("solo son seleccionables las cajas con datos de pieza (las cotizaciones antiguas no los traen)", () => {
  assert.equal(isSelectable(g.boxes[0]), true);
  assert.equal(isSelectable({ role: "carcass", b: [0, 0, 0, 1, 1, 1] }), false);
});

test("formato de milímetros en español", () => {
  assert.equal(formatMm(766.1), "766,1");
  assert.equal(formatMm(1754), "1754");
  assert.equal(formatMm(0.45), "0,45");
  assert.equal(formatMm(330.333333), "330,33");
  assert.equal(formatMm(null), "—");
});

test("resumen de cantos", () => {
  assert.equal(edgeSummary({ L1: 1, L2: 0, W1: 0, W2: 0 }).text, "Largo: 1 lado");
  assert.equal(edgeSummary({ L1: 1, L2: 1, W1: 1, W2: 1 }).text, "Largo: 2 lados · ancho: 2 lados");
  assert.equal(edgeSummary({ L1: 0, L2: 0, W1: 0, W2: 0 }).text, "Sin canto");
  assert.equal(edgeSummary(undefined).text, "Sin datos de canto");
});

test("panel de la pieza: medidas finales, corte, material, cantos, veta y cantidad", () => {
  const rows = Object.fromEntries(pieceRows(g.boxes[2]));
  assert.equal(rows.Largo, "1754 mm"); assert.equal(rows.Ancho, "497 mm"); assert.equal(rows.Espesor, "18 mm");
  assert.equal(rows["Medida de corte"], "1750 × 493 mm");
  assert.equal(rows.Material, "Melamina Roble Claro 18 mm");
  assert.equal(rows.Cantos, "Largo: 2 lados · ancho: 2 lados · Canto PVC Roble 2 mm · 9,004 m en total");
  assert.equal(rows.Veta, "A lo largo");
  assert.equal(rows.Cantidad, "2 piezas iguales");
  assert.equal(pieceTitle(g.boxes[3]), "Puerta (2 de 2)");
});

test("panel: sin medida de corte si coincide con la final, y fondo sin canto", () => {
  const rows = Object.fromEntries(pieceRows(g.boxes[4]));
  assert.equal(rows["Medida de corte"], undefined);
  assert.equal(rows.Cantos, "Sin canto");
  assert.equal(rows.Cantidad, undefined);
  assert.equal(pieceTitle(g.boxes[4]), "Fondo");
  assert.deepEqual(pieceRows({ role: "carcass", b: [0, 0, 0, 1, 1, 1] }), []);
});

const len = (l) => Math.hypot(...l.to.map((v, i) => v - l.from[i]));

test("eje del espesor: el lado igual al espesor del tablero (o el menor si no se conoce)", () => {
  assert.equal(thicknessAxis({ x: 497, y: 1754, z: 18 }, 18), "z"); // puerta
  assert.equal(thicknessAxis({ x: 18, y: 2120, z: 580 }, 18), "x"); // lateral
  assert.equal(thicknessAxis({ x: 962, y: 18, z: 547 }, 18), "y"); // estante
  assert.equal(thicknessAxis({ x: 978, y: 2098, z: 3 }, 3), "z"); // fondo de 3 mm
  assert.equal(thicknessAxis({ x: 764, y: 18, z: 100 }), "y"); // sin espesor: el menor
});

test("cotas de pieza: solo largo y ancho, nunca el espesor", () => {
  const cases = [
    [{ x: 497, y: 1754, z: 18 }, 18, ["x", "y"]],
    [{ x: 18, y: 2120, z: 580 }, 18, ["y", "z"]],
    [{ x: 962, y: 18, z: 547 }, 18, ["x", "z"]],
    [{ x: 978, y: 2098, z: 3 }, 3, ["x", "y"]],
  ];
  for (const [size, th, axes] of cases) {
    const lines = pieceDimensionLines(size, th);
    assert.deepEqual(lines.map((l) => l.axis), axes);
    assert.ok(lines.every((l) => l.value !== th), "no se acota el espesor");
    for (const l of lines) {
      assert.equal(l.value, size[l.axis]);
      assert.ok(Math.abs(len(l) - l.value) < 1e-9);
      assert.equal(l.ticks.length, 2);
    }
  }
});

test("cotas de pieza: se separan hacia +x, +y o +z (nunca hacia la pared o el suelo) sobre la cara exterior", () => {
  const size = { x: 497, y: 1754, z: 18 };
  const off = dimensionOffset(size);
  assert.equal(off, 80); // 6 % de 1754 = 105, limitado a 80
  const [x, y] = pieceDimensionLines(size, 18);
  assert.deepEqual(x.from, [-248.5, 877 + off, 9]); assert.deepEqual(x.to, [248.5, 877 + off, 9]);
  assert.deepEqual(y.from, [248.5 + off, -877, 9]); assert.deepEqual(y.to, [248.5 + off, 877, 9]);
  const side = pieceDimensionLines({ x: 18, y: 2120, z: 580 }, 18);
  for (const l of side) assert.equal(l.from[0], 9, "sobre la cara exterior del lateral");
  assert.ok(side[0].from[2] > 290 && side[1].from[1] > 1060, "hacia delante y hacia arriba");
  assert.equal(dimensionOffset({ x: 18, y: 100, z: 50 }), 25);
  assert.deepEqual(pieceDimensionLines({ x: 100, y: 0, z: 50 }, 50).map((l) => l.axis), ["x"]);
});

test("proyectos de referencia: cada pieza acota exactamente su largo y su ancho del despiece", () => {
  let n = 0, rounded = 0;
  for (const p of Object.values(REF.projects)) {
    for (const m of toGeometry(p.modules, REF.materials, REF.edgebands)) for (const bx of m.boxes) {
      const size = { x: bx.b[3], y: bx.b[4], z: bx.b[5] };
      const lines = pieceDimensionLines(size, bx.part.thickness, bx.part);
      const vals = lines.map((l) => l.value).sort((a, b) => a - b);
      assert.deepEqual(vals, [bx.part.length, bx.part.width].sort((a, b) => a - b), `${m.name} · ${bx.part.name}`);
      // la línea mide la caja; el texto, el despiece: como mucho difieren en el redondeo a 0,1 mm del motor
      for (const l of lines) assert.ok(Math.abs(len(l) - l.value) <= 0.05 + 1e-9, `${m.name} · ${bx.part.name}: ${len(l)} vs ${l.value}`);
      if (lines.some((l) => Math.abs(len(l) - l.value) > 1e-9)) rounded++;
      n++;
    }
  }
  assert.ok(n > 50, `${n} piezas comprobadas`);
  assert.ok(rounded > 0, "hay piezas cuya caja 3D no está redondeada como el despiece (caso real, cajonera)");
});

test("las cotas de pieza no dependen de la vista: igual separada, abierta o en vista interior", () => {
  const door = g.boxes[2];
  const ref = pieceDimensionLines(placeBox(door, outer, {}).size, 18);
  for (const view of [{ explosion: 1 }, { open: 1 }, { explosion: 0.4, open: 0.5, interior: false }]) {
    assert.deepEqual(pieceDimensionLines(placeBox(door, outer, view).size, 18), ref);
  }
});

test("cotas generales: ancho, alto y fondo total del mueble", () => {
  const [w, h, d] = moduleDimensionLines(outer);
  assert.deepEqual([w.axis, h.axis, d.axis], ["x", "y", "z"]);
  assert.deepEqual([w.value, h.value, d.value], [1000, 2200, 598]); // el fondo incluye el frente
  for (const l of [w, h, d]) assert.ok(Math.abs(len(l) - l.value) < 1e-9);
  assert.deepEqual(w.from, [0, 2200 + MODULE_DIM_OFFSET, 598]);
  assert.deepEqual(h.from, [0, 0, 598 + MODULE_DIM_OFFSET]);
  assert.deepEqual(d.from, [0, 2200 + MODULE_DIM_OFFSET, 0]);
});

test("modos de cotas: cuatro opciones excluyentes y «Ocultar cotas» primero", () => {
  assert.deepEqual(DIM_MODES.map(([k]) => k), ["off", "total", "module", "piece"]);
  assert.equal(DIM_MODES[0][1], "Ocultar cotas");
});

test("cotas de módulo: fuera del mueble (encima y delante), sin depender de la vista explotada", () => {
  const [w, h, d] = moduleDimensionLines(outer);
  assert.ok(w.from[1] > outer.height && d.from[1] > outer.height, "ancho y fondo por encima");
  assert.ok(h.from[2] > outer.total_depth, "alto por delante del frente");
  assert.equal(moduleDimensionLines.length, 1, "no recibe la explosión: siempre el mueble montado");
});

// Medidas esperadas del conjunto montado, calculadas a mano con la salida del motor (ver __fixtures__).
const TOTALS = {
  prj_closet: { x: 1600, y: 2200, z: 598 }, // 1000 + 600 de ancho; fondo 580 + frente 18
  prj_cocina: { x: 2800, y: 2150, z: 578 }, // de 0 a 2800 (torre); alto hasta el superior (1450 + 700)
  prj_bano: { x: 1500, y: 1800, z: 478 }, // suspendido (0-800) y estante (900-1500); alto del estante; fondo 460 + 18
};

test("medidas totales de los proyectos de referencia: límites reales del conjunto, no de la habitación", () => {
  for (const [pid, p] of Object.entries(REF.projects)) {
    const mods = toGeometry(p.modules, REF.materials, REF.edgebands);
    const b = assemblyBounds(mods, p.space.width);
    assert.deepEqual(b.size, TOTALS[pid], pid);
    const lines = totalDimensionLines(b);
    assert.deepEqual(lines.map((l) => l.value), [TOTALS[pid].x, TOTALS[pid].y, TOTALS[pid].z]);
    assert.notDeepEqual([b.size.x, b.size.y], [p.space.width, p.space.height], `${pid}: no son las medidas de la habitación`);
  }
});

test("medidas totales: fuera del conjunto y con etiquetas separadas", () => {
  const p = REF.projects.prj_cocina;
  const b = assemblyBounds(toGeometry(p.modules, REF.materials, REF.edgebands), p.space.width);
  const [w, h, d] = totalDimensionLines(b);
  assert.equal(w.from[1], b.max.y + TOTAL_DIM_OFFSET); assert.equal(w.from[2], b.max.z);
  assert.equal(h.from[2], b.max.z + TOTAL_DIM_OFFSET); assert.equal(h.from[0], b.min.x);
  assert.equal(d.from[1], b.max.y + TOTAL_DIM_OFFSET);
  for (const l of [w, h, d]) assert.ok(Math.abs(len(l) - l.value) < 1e-9, "la línea mide lo que dice");
  const labels = [w, h, d].map((l) => l.label);
  for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++) assert.ok(Math.hypot(...labels[i].map((v, q) => v - labels[j][q])) > 100);
});

test("medidas totales con muebles en tres paredes", () => {
  const box = (id, wall, x, W, D, H = 870, elevation = 0) => ({ id, wall, x, elevation, outer: { width: W, height: H, depth: D - 18, total_depth: D } });
  const b = assemblyBounds([box("a", "A", 600, 1200, 578), box("b", "B", 600, 900, 578), box("c", "C", 0, 600, 348, 700, 1450)], 3000);
  assert.deepEqual(b.min, { x: 0, y: 0, z: 0 });
  assert.deepEqual(b.max, { x: 3000, y: 2150, z: 1500 }); // pared C en x = 3000; la B llega a z = 600 + 900
  assert.equal(assemblyBounds([], 3000), null);
  assert.deepEqual(totalDimensionLines(null), []);
});
