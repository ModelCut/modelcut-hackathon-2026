// Pruebas de la visibilidad de cotas y de la tarjeta contextual del visor 3D. Sin dependencias:
//   node --test src/lib/contextCard.test.mjs      (desde la carpeta frontend)
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { placeCard, rectFromPoints, sameRect, overlapArea, visibleRect, CARD_GAP, CARD_PAD, SIDES } from "./cardPlacement.js";
import { visibleDimensions, DIM_MODES, pieceKey, pieceSummary, pieceDetailRows, moduleSummary, moduleDetailRows } from "./pieceInfo.js";
import { toGeometry } from "./geometry.js";
import { placeBox, explosionOffsets, moduleClearances, drawerOffsets } from "./explodedView.js";

const REF = JSON.parse(readFileSync(new URL("./__fixtures__/reference-projects.json", import.meta.url), "utf8"));
const VIEW = { w: 900, h: 520 };
const CARD = { w: 200, h: 64 };
// Los controles del editor sobre el visor (vista 2D/3D y barra de montaje), como los marca data-viewer-overlay.
const CONTROLS = [{ x0: 12, y0: 12, x1: 230, y1: 44 }, { x0: 12, y0: 56, x1: 640, y1: 88 }];
const rect = (x0, y0, x1, y1) => ({ x0, y0, x1, y1 });
const cardOf = (p) => rect(p.left, p.top, p.left + CARD.w, p.top + CARD.h);
const insideView = (r) => r.x0 >= CARD_PAD - 1e-6 && r.y0 >= CARD_PAD - 1e-6 && r.x1 <= VIEW.w - CARD_PAD + 1e-6 && r.y1 <= VIEW.h - CARD_PAD + 1e-6;

// ---------- Fase 1: cotas ----------

test("«Ocultar cotas»: ninguna cota aunque haya pieza, gaveta o módulo seleccionados", () => {
  for (const sel of [{}, { pickedKey: "m#3" }, { selectedId: "m" }, { selectedId: "m", pickedKey: "m#12" }]) {
    assert.deepEqual(visibleDimensions("off", sel), { total: false, moduleId: null, pieceKey: null });
  }
});

test("los cuatro modos son excluyentes: cada uno dibuja solo su tipo de cota", () => {
  const sel = { selectedId: "m", pickedKey: "m#3" };
  const kinds = (d) => [d.total, !!d.moduleId, !!d.pieceKey].filter(Boolean).length;
  assert.deepEqual(visibleDimensions("total", sel), { total: true, moduleId: null, pieceKey: null });
  assert.deepEqual(visibleDimensions("module", sel), { total: false, moduleId: "m", pieceKey: null });
  assert.deepEqual(visibleDimensions("piece", sel), { total: false, moduleId: null, pieceKey: "m#3" });
  for (const [mode] of DIM_MODES) assert.ok(kinds(visibleDimensions(mode, sel)) <= 1, mode);
});

test("«Por módulo» y «Por pieza» no dibujan nada sin selección; seleccionar no cambia de modo", () => {
  assert.deepEqual(visibleDimensions("module", {}), { total: false, moduleId: null, pieceKey: null });
  assert.deepEqual(visibleDimensions("piece", { selectedId: "m" }), { total: false, moduleId: null, pieceKey: null });
  assert.equal(visibleDimensions("total", {}).total, true, "las totales no dependen de la selección");
});

test("abrir gavetas no activa cotas: la regla no depende del estado de los cajones", () => {
  const g = toGeometry(REF.projects.prj_cocina.modules, REF.materials, REF.edgebands).find((m) => m.name === "Cajonera 600");
  const front = g.boxes.findIndex((b) => b.drawerIndex === 1 && !b.illustrative);
  const key = pieceKey(g.id, front);
  // seleccionar el frente y abrir el cajón (lo que hace el doble clic) con las cotas ocultas
  const offs = drawerOffsets(g, { 1: 1 });
  assert.ok(placeBox(g.boxes[front], g.outer, { drawerOffsets: offs }).center.z > placeBox(g.boxes[front], g.outer, {}).center.z);
  assert.deepEqual(visibleDimensions("off", { selectedId: g.id, pickedKey: key }), { total: false, moduleId: null, pieceKey: null });
  // Function.length cuenta solo los parámetros sin valor por defecto: modo (1); la selección es opcional.
  assert.equal(visibleDimensions.length, 1, "solo recibe el modo (y, opcional, la selección)");
});

// ---------- Fase 2: contenido de la tarjeta ----------

test("tarjeta de pieza: nombre, largo × ancho y detalles sin repetir largo y ancho", () => {
  const g = toGeometry(REF.projects.prj_closet.modules, REF.materials, REF.edgebands)[0];
  const door = g.boxes.find((b) => b.door);
  assert.equal(pieceSummary(door), "1754 × 497 mm");
  const keys = pieceDetailRows(door).map(([k]) => k);
  assert.ok(!keys.includes("Largo") && !keys.includes("Ancho"));
  for (const k of ["Espesor", "Material", "Cantos", "Veta"]) assert.ok(keys.includes(k), k);
});

test("tarjeta de gaveta: medidas del despiece de la caja (posición ilustrativa)", () => {
  const g = toGeometry(REF.projects.prj_cocina.modules, REF.materials, REF.edgebands).find((m) => m.name === "Cajonera 600");
  const side = g.boxes.find((b) => b.illustrative && b.part.name === "Lateral cajón");
  assert.equal(pieceSummary(side), "450 × 203,7 mm");
  assert.ok(pieceDetailRows(side).some(([k, v]) => k === "Espesor" && v === "15 mm"));
});

test("tarjeta de módulo: ancho × alto × fondo y detalles con datos existentes", () => {
  const mods = toGeometry(REF.projects.prj_cocina.modules, REF.materials, REF.edgebands);
  const sup = mods.find((m) => m.name === "Superior 600");
  assert.equal(moduleSummary(sup), "600 × 700 × 348 mm");
  const rows = Object.fromEntries(moduleDetailRows(sup));
  assert.equal(rows.Pared, "A"); assert.equal(rows["Altura desde el suelo"], "1450 mm"); assert.equal(rows["Fondo del cuerpo"], "330 mm");
  const caj = Object.fromEntries(moduleDetailRows(mods.find((m) => m.name === "Cajonera 600")));
  assert.equal(caj.Cajones, "3");
  assert.equal(caj["Altura desde el suelo"], undefined, "no se inventa: a ras de suelo no se muestra");
});

// ---------- Fase 3: colocación ----------

test("rectángulo de pantalla y umbral de movimiento", () => {
  assert.deepEqual(rectFromPoints([{ x: 5, y: 9 }, { x: 1, y: 30 }, { x: NaN, y: 0 }]), rect(1, 9, 5, 30));
  assert.equal(rectFromPoints([]), null);
  assert.equal(sameRect(rect(0, 0, 10, 10), rect(2, -2, 12, 9)), true, "2 px: no se mueve la tarjeta");
  assert.equal(sameRect(rect(0, 0, 10, 10), rect(5, 0, 15, 10)), false);
  assert.equal(sameRect(null, null), true);
  assert.equal(sameRect(null, rect(0, 0, 1, 1)), false);
});

const cases = {
  "esquina inferior izquierda": rect(20, 380, 160, 500),
  "esquina inferior derecha": rect(740, 380, 880, 500),
  "cerca del borde superior": rect(400, 100, 520, 160),
  "pieza pequeña": rect(450, 300, 462, 306),
  "centro": rect(380, 200, 520, 340),
};

for (const [name, t] of Object.entries(cases)) {
  test(`tarjeta junto a la pieza sin taparla ni salir del visor: ${name}`, () => {
    const p = placeCard(t, CARD, VIEW, CONTROLS);
    assert.ok(SIDES.includes(p.side), p.side);
    const c = cardOf(p);
    assert.ok(insideView(c), JSON.stringify(c));
    assert.equal(overlapArea(c, t), 0, "no tapa la pieza");
    for (const z of CONTROLS) assert.equal(overlapArea(c, z), 0, "no tapa los controles");
    // y queda cerca: a CARD_GAP del lado elegido
    const gap = { right: c.x0 - t.x1, left: t.x0 - c.x1, bottom: c.y0 - t.y1, top: t.y0 - c.y1 }[p.side];
    assert.equal(gap, CARD_GAP);
  });
}

test("pieza parcialmente fuera de pantalla: la tarjeta sigue dentro del visor", () => {
  for (const t of [rect(-300, 200, 120, 330), rect(820, -100, 1200, 90), rect(300, 450, 500, 900)]) {
    const p = placeCard(t, CARD, VIEW, CONTROLS);
    assert.ok(insideView(cardOf(p)));
    assert.equal(overlapArea(cardOf(p), visibleRect(t, VIEW)), 0);
  }
});

test("zoom: si la pieza ocupa todo el visor, la tarjeta va a una esquina libre de controles", () => {
  const p = placeCard(rect(-50, -40, 960, 600), CARD, VIEW, CONTROLS);
  assert.ok(["bottom-right", "bottom-left", "top-right", "top-left"].includes(p.side));
  assert.ok(insideView(cardOf(p)));
  for (const z of CONTROLS) assert.equal(overlapArea(cardOf(p), z), 0);
  assert.ok(p.overlap > 0, "tapa algo de la pieza porque no hay otro sitio");
});

test("pieza fuera de la vista o no medida (null/undefined): esquina libre", () => {
  for (const t of [null, undefined, rect(-500, -500, -100, -100)]) {
    const p = placeCard(t, CARD, VIEW, CONTROLS);
    assert.equal(p.side, "bottom-right");
    assert.equal(p.overlap, 0);
  }
});

test("estabilidad: conserva el lado anterior mientras siga valiendo", () => {
  const t = rect(380, 200, 520, 340);
  const first = placeCard(t, CARD, VIEW, CONTROLS);
  assert.equal(first.side, "right"); // 380 libres a la derecha frente a 380 a la izquierda: gana el primero
  const moved = rect(500, 210, 640, 350); // ahora hay más sitio a la izquierda (500) que a la derecha (260)
  assert.equal(placeCard(moved, CARD, VIEW, CONTROLS).side, "left", "sin historial elegiría la izquierda");
  assert.equal(placeCard(moved, CARD, VIEW, CONTROLS, { side: "right" }).side, "right", "pero la derecha sigue valiendo: no salta");
  const forced = placeCard(rect(640, 210, 780, 350), CARD, VIEW, CONTROLS, { side: "right" });
  assert.equal(forced.side, "left", "si a la derecha ya no cabe, cambia de lado");
});

test("al mover la cámara la tarjeta se recoloca y sigue sin tapar la pieza", () => {
  // La pieza se desplaza por la pantalla (giro de cámara): en cada posición la tarjeta es válida.
  let prev = null;
  for (let i = 0; i <= 20; i++) {
    const x = 20 + i * 38, y = 120 + i * 15;
    const t = rect(x, y, x + 110, y + 90);
    const p = placeCard(t, CARD, VIEW, CONTROLS, prev);
    assert.ok(insideView(cardOf(p)), `paso ${i}`);
    if (SIDES.includes(p.side)) assert.equal(overlapArea(cardOf(p), visibleRect(t, VIEW)), 0, `paso ${i}`);
    prev = p;
  }
});

// ---------- Proyectos de referencia: vista frontal ----------

// Rectángulo x de una caja colocada (las puertas giradas ocupan más a lo ancho).
function spanX(p) {
  if (!p.pivot || !p.angleY) return [p.center.x - p.size.x / 2, p.center.x + p.size.x / 2];
  const cx = p.center.x - p.pivot.x, cz = p.center.z - p.pivot.z, a = p.angleY;
  const xs = [-1, 1].flatMap((sx) => [-1, 1].map((sz) => (cx + (sx * p.size.x) / 2) * Math.cos(a) + (cz + (sz * p.size.z) / 2) * Math.sin(a)));
  return [p.pivot.x + Math.min(...xs), p.pivot.x + Math.max(...xs)];
}

// Proyección frontal (pared A) de todas las piezas, encajada en el visor con 40 px de margen.
function frontRects(pid, view) {
  const mods = toGeometry(REF.projects[pid].modules, REF.materials, REF.edgebands);
  const cl = moduleClearances(mods, REF.projects[pid].space);
  const off = explosionOffsets(mods, view.explosion || 0);
  const items = mods.flatMap((g) => {
    const offs = view.drawers ? drawerOffsets(g, Object.fromEntries(g.drawers.map((d) => [d.index, 1]))) : {};
    return g.boxes.map((b) => ({ g, b, p: placeBox(b, g.outer, { ...view, clearance: cl[g.id], drawerOffsets: offs }) })).filter((it) => it.p.visible)
      .map(({ g, b, p }) => {
        const [x0, x1] = spanX(p);
        const y0 = g.elevation + p.center.y - p.size.y / 2, y1 = g.elevation + p.center.y + p.size.y / 2;
        return { name: `${g.name} · ${b.part?.name}`, w: [g.x + off[g.id] + x0, g.x + off[g.id] + x1, y0, y1] };
      });
  });
  const minX = Math.min(...items.map((i) => i.w[0])), maxX = Math.max(...items.map((i) => i.w[1]));
  const minY = Math.min(...items.map((i) => i.w[2])), maxY = Math.max(...items.map((i) => i.w[3]));
  const s = Math.min((VIEW.w - 80) / (maxX - minX), (VIEW.h - 140) / (maxY - minY));
  return items.map((i) => ({ name: i.name, r: rect(40 + (i.w[0] - minX) * s, VIEW.h - 40 - (i.w[3] - minY) * s, 40 + (i.w[1] - minX) * s, VIEW.h - 40 - (i.w[2] - minY) * s) }));
}

const VIEWS = {
  normal: {},
  "puertas abiertas": { open: 1 },
  "gavetas abiertas": { drawers: true },
  "vista explotada": { explosion: 1 },
  "todo combinado": { open: 1, drawers: true, explosion: 0.6 },
};

for (const pid of Object.keys(REF.projects)) {
  test(`${pid}: la tarjeta de cada pieza queda dentro del visor y, si hay sitio, sin taparla (5 vistas)`, () => {
    let sides = 0, total = 0;
    for (const [vname, view] of Object.entries(VIEWS)) {
      for (const { name, r } of frontRects(pid, view)) {
        const p = placeCard(r, CARD, VIEW, CONTROLS);
        const c = cardOf(p);
        assert.ok(insideView(c), `${vname} · ${name}`);
        for (const z of CONTROLS) assert.equal(overlapArea(c, z), 0, `${vname} · ${name}: tapa los controles`);
        if (SIDES.includes(p.side)) { sides++; assert.equal(overlapArea(c, r), 0, `${vname} · ${name}: tapa la pieza`); }
        total++;
      }
    }
    assert.ok(sides / total > 0.9, `${pid}: ${sides} de ${total} tarjetas junto a la pieza`);
  });
}
