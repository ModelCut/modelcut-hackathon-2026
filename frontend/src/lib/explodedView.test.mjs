// Pruebas de la vista explotada, la vista interior y la apertura de puertas. Sin dependencias:
//   node --test src/lib/explodedView.test.mjs      (desde la carpeta frontend)
// La extensión .mjs evita que Jest de react-scripts las tome como pruebas suyas.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  placeBox, explosionOffsets, moduleClearances, doorMaxAngle, stepToward, clamp01, moduleCenter,
  EXPLOSION_FACTOR, DOOR_OPEN_DEGREES, DOOR_SWING_MARGIN,
} from "./explodedView.js";
import { toGeometry } from "./geometry.js";

// Salida real del motor para los proyectos de ejemplo (clóset, cocina, baño). Ver __fixtures__/README.md.
const REF = JSON.parse(readFileSync(new URL("./__fixtures__/reference-projects.json", import.meta.url), "utf8"));
const scene = (pid) => {
  const p = REF.projects[pid];
  return { space: p.space, mods: toGeometry(p.modules, REF.materials, REF.edgebands) };
};
const near = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, `${a} != ${b}`);
const rad = (deg) => (deg * Math.PI) / 180;

// Clóset de referencia (1000 × 2200 × 580, frente 18): cajas reales del motor.
const outer = { width: 1000, height: 2200, depth: 580, total_depth: 598 };
const door = (b) => ({ role: "front", door: true, b });
const left = door([1.5, 81.5, 580, 497, 1754, 18]);
const right = door([501.5, 81.5, 580, 497, 1754, 18]);
const drawerFront = { role: "front", door: false, b: [1.5, 1841.5, 580, 997, 177, 18] };
const side = { role: "carcass", b: [0, 80, 0, 18, 2120, 580] };
const shelf = { role: "carcass", b: [19, 1140, 13, 962, 18, 547] };
const back = { role: "back", b: [10, 90, 10, 978, 2098, 3] };
const plinth = { role: "plinth", b: [0, 0, 548, 1000, 78, 18] };
const all = [left, right, drawerFront, side, shelf, back, plinth];
const OPEN_ROOM = { left: Infinity, right: Infinity };

test("ensamblado (explosión 0): cada pieza queda donde la calcula el motor", () => {
  for (const bx of all) {
    const p = placeBox(bx, outer, { explosion: 0, interior: false, open: 0 });
    near(p.center.x, bx.b[0] + bx.b[3] / 2); near(p.center.y, bx.b[1] + bx.b[4] / 2); near(p.center.z, bx.b[2] + bx.b[5] / 2);
    assert.equal(p.visible, true);
    assert.equal(p.angleY, 0);
  }
});

test("el tamaño de las piezas nunca cambia, con ninguna explosión, apertura o vista interior", () => {
  for (const explosion of [0, 0.3, 1, 5, -2]) for (const open of [0, 1]) for (const interior of [false, true]) {
    for (const bx of all) {
      const p = placeBox(bx, outer, { explosion, interior, open, clearance: OPEN_ROOM });
      assert.deepEqual(p.size, { x: bx.b[3], y: bx.b[4], z: bx.b[5] });
    }
  }
});

test("explosión 1: a lo ancho se aleja del centro; en alto y fondo, de la base y de la pared", () => {
  const mc = moduleCenter(outer);
  const p = placeBox(shelf, outer, { explosion: 1 });
  const c = { x: 19 + 481, y: 1149, z: 13 + 273.5 };
  near(p.center.x, c.x + (c.x - mc.x) * EXPLOSION_FACTOR);
  near(p.center.y, c.y * (1 + EXPLOSION_FACTOR)); // 1149 → 1723,5
  near(p.center.z, c.z * (1 + EXPLOSION_FACTOR));
  near(p.center.y, 1723.5);
});

test("explosión: ninguna pieza baja del suelo ni entra en la pared trasera (antes el fondo quedaba 132 mm detrás)", () => {
  for (const explosion of [0.25, 0.5, 1]) for (const bx of all) {
    const p = placeBox(bx, outer, { explosion });
    assert.ok(p.center.y - p.size.y / 2 >= -1e-9, `${bx.role} y=${p.center.y}`);
    assert.ok(p.center.z - p.size.z / 2 >= -1e-9, `${bx.role} z=${p.center.z}`);
  }
  near(placeBox(back, outer, { explosion: 1 }).center.z, 11.5 * 1.5);
});

test("explosión: el orden vertical y de fondo de las piezas se conserva", () => {
  const ys = [plinth, shelf, drawerFront].map((bx) => placeBox(bx, outer, { explosion: 1 }).center.y);
  assert.ok(ys[0] < ys[1] && ys[1] < ys[2]);
  const zs = [back, shelf, left].map((bx) => placeBox(bx, outer, { explosion: 1 }).center.z);
  assert.ok(zs[0] < zs[1] && zs[1] < zs[2]);
});

test("explosión fuera de rango se limita a 0..1", () => {
  assert.equal(clamp01(7), 1); assert.equal(clamp01(-3), 0); assert.equal(clamp01("x"), 0);
  assert.deepEqual(placeBox(side, outer, { explosion: 9 }).center, placeBox(side, outer, { explosion: 1 }).center);
});

test("puertas: la bisagra de una puerta de dos hojas queda hacia afuera, en la cara trasera", () => {
  const l = placeBox(left, outer, { open: 0 });
  const r = placeBox(right, outer, { open: 0 });
  assert.equal(l.side, "left"); assert.equal(r.side, "right");
  near(l.pivot.x, 1.5); near(r.pivot.x, 998.5);
  near(l.pivot.z, 580); near(r.pivot.z, 580);
});

test("ángulo máximo según el espacio libre junto a la bisagra", () => {
  assert.equal(doorMaxAngle(0, 497), 90);
  assert.equal(doorMaxAngle(1.5, 497), 90); // menos que la holgura de 2 mm
  near(doorMaxAngle(50 + DOOR_SWING_MARGIN, 497), 90 + (Math.asin(50 / 497) * 180) / Math.PI);
  assert.equal(doorMaxAngle(497 * Math.sin(rad(10)) + DOOR_SWING_MARGIN + 1, 497), DOOR_OPEN_DEGREES);
  assert.equal(doorMaxAngle(Infinity, 497), DOOR_OPEN_DEGREES);
  assert.equal(doorMaxAngle(1000, 0), 90);
});

test("puertas abiertas con espacio: 100° y el borde libre sale hacia el frente (+Z)", () => {
  const l = placeBox(left, outer, { open: 1, clearance: OPEN_ROOM });
  const r = placeBox(right, outer, { open: 1, clearance: OPEN_ROOM });
  near(l.angleY, -rad(100)); near(r.angleY, rad(100));
  assert.ok(-497 * Math.sin(l.angleY) > 480 && 497 * Math.sin(r.angleY) > 480);
  near(placeBox(left, outer, { open: 0.5, clearance: OPEN_ROOM }).angleY, -rad(50));
});

// Posición x (local) del borde libre de una puerta abierta: pivote + ancho × cos(ángulo) hacia el lado de la hoja.
const freeEdgeX = (p) => p.pivot.x + (p.side === "left" ? 1 : -1) * p.size.x * Math.cos(Math.abs(p.angleY));

test("puertas contra una pared: no pasan del plano del lateral", () => {
  // Clóset pegado a la pared izquierda (0 mm libres) y con 40 mm a la derecha.
  const cl = { left: 0, right: 40 };
  const l = placeBox(left, outer, { open: 1, clearance: cl });
  const r = placeBox(right, outer, { open: 1, clearance: cl });
  assert.equal(l.maxAngle, 90);
  assert.ok(freeEdgeX(l) >= -1e-6, `izquierda ${freeEdgeX(l)}`); // antes: −84,8 mm (dentro de la pared)
  near(r.maxAngle, 90 + (Math.asin((1.5 + 40 - DOOR_SWING_MARGIN) / 497) * 180) / Math.PI);
  assert.ok(freeEdgeX(r) <= 1000 + 40 + 1e-6, `derecha ${freeEdgeX(r)}`);
});

test("los frentes de cajón y la estructura no giran aunque se abran las puertas", () => {
  for (const bx of [drawerFront, side, shelf, plinth]) {
    const p = placeBox(bx, outer, { open: 1, clearance: OPEN_ROOM });
    assert.equal(p.pivot, null); assert.equal(p.angleY, 0);
  }
});

test("vista interior: oculta puertas, frentes de cajón y zócalo; deja la estructura", () => {
  const view = { interior: true };
  assert.equal(placeBox(left, outer, view).visible, false);
  assert.equal(placeBox(drawerFront, outer, view).visible, false);
  assert.equal(placeBox(plinth, outer, view).visible, false);
  assert.equal(placeBox({ role: "countertop", b: [0, 2200, 0, 1000, 30, 618] }, outer, view).visible, false);
  assert.equal(placeBox(side, outer, view).visible, true);
  assert.equal(placeBox(shelf, outer, view).visible, true);
});

test("separación entre módulos: por pared, acumulada y sin pasar de la pared lateral", () => {
  const mods = [
    { id: "b", wall: "A", x: 800, outer: { width: 600 } },
    { id: "a", wall: "A", x: 0, outer: { width: 800 } },
    { id: "c", wall: "B", x: 1000, outer: { width: 900 } },
  ];
  assert.deepEqual(explosionOffsets(mods, 0), { a: 0, b: 0, c: 0 });
  const o = explosionOffsets(mods, 1);
  // a está contra la pared: se corre 0,5 × 800 / 2 = 200 mm para que su lateral separado no la atraviese.
  near(o.a, 200); near(o.b, 200 + 0.5 * (400 + 300));
  near(o.c, 0); // en la pared B hay 1000 mm libres: no hace falta correrlo
});

test("separación: el lateral izquierdo separado del primer módulo queda dentro del espacio (u ≥ 0)", () => {
  for (const pid of Object.keys(REF.projects)) {
    const { mods } = scene(pid);
    const off = explosionOffsets(mods, 1);
    for (const g of mods) for (const bx of g.boxes) {
      const p = placeBox(bx, g.outer, { explosion: 1 });
      const u = g.wall === "B" ? g.x + g.outer.width - (p.center.x + p.size.x / 2) : g.x + p.center.x - p.size.x / 2;
      assert.ok(u + off[g.id] >= -1e-6, `${pid} ${g.name} ${bx.part?.name}: ${u + off[g.id]}`);
    }
  }
});

test("espacio libre: pared, módulo vecino más profundo y columna", () => {
  const H = 2400;
  const mods = [
    { id: "w", wall: "A", x: 1600, elevation: 1450, outer: { width: 600, height: 700, depth: 330, total_depth: 348 } }, // superior
    { id: "t", wall: "A", x: 2200, elevation: 0, outer: { width: 600, height: 2100, depth: 560, total_depth: 578 } }, // torre
    { id: "s", wall: "A", x: 1400, elevation: 0, outer: { width: 800, height: 870, depth: 560, total_depth: 578 } }, // fregadero
    { id: "p", wall: "A", x: 0, elevation: 0, outer: { width: 800, height: 870, depth: 560, total_depth: 578 } }, // contra la pared
    { id: "k", wall: "A", x: 1000, elevation: 0, outer: { width: 300, height: 870, depth: 200, total_depth: 218 } }, // poco fondo junto a columna
    { id: "c", wall: "C", x: 0, elevation: 0, outer: { width: 600, height: 870, depth: 560, total_depth: 578 } }, // otra pared
  ];
  const obstacles = [{ type: "columna", wall: "A", x: 900, width: 100, y: 0, height: null }, { type: "ventana", wall: "A", x: 1300, width: 100, y: 0 }];
  const c = moduleClearances(mods, { width: 3000, height: H, obstacles });
  assert.deepEqual(c.w, { left: 1600, right: 0 }); // la torre (578 > 348) está pegada a la derecha
  assert.deepEqual(c.t, { left: 2200, right: 200 }); // el fregadero no sobresale más que la torre; pared C a 200 mm
  assert.deepEqual(c.p, { left: 0, right: 2200 }); // ni k (218 < 578) ni la columna (250 < 578) frenan; pared C a 2200 mm
  assert.deepEqual(c.k, { left: 0, right: 100 }); // columna (250 > 218) pegada a la izquierda; fregadero (578 > 218) a 100 mm; la ventana no cuenta
  assert.equal(c.c.left, 0); // en la pared C, u = 0 es la pared A
});

test("pared B: el lado izquierdo del módulo mira hacia el final de la pared, el derecho hacia la pared A", () => {
  const c = moduleClearances([{ id: "m", wall: "B", x: 300, outer: { width: 600, height: 800, depth: 400, total_depth: 418 } }], { height: 2400 });
  assert.deepEqual(c.m, { left: Infinity, right: 300 });
});

test("proyectos de referencia: ninguna puerta abierta pasa de la pared, de un vecino más profundo ni de una columna", () => {
  for (const pid of Object.keys(REF.projects)) {
    const { mods, space } = scene(pid);
    const cl = moduleClearances(mods, space);
    for (const g of mods) for (const bx of g.boxes.filter((b) => b.door)) {
      const p = placeBox(bx, g.outer, { open: 1, clearance: cl[g.id] });
      const x = freeEdgeX(p);
      assert.ok(x >= -cl[g.id].left - 1e-6 && x <= g.outer.width + cl[g.id].right + 1e-6, `${pid} ${g.name}: ${x}`);
    }
  }
});

test("cocina de referencia: la puerta del mueble contra la pared abre 90° y la torre, con espacio, 100°", () => {
  const { mods, space } = scene("prj_cocina");
  const cl = moduleClearances(mods, space);
  const angle = (name, sideWanted) => {
    const g = mods.find((m) => m.name.startsWith(name));
    const bx = g.boxes.find((b) => b.door && placeBox(b, g.outer, {}).side === sideWanted);
    return placeBox(bx, g.outer, { open: 1, clearance: cl[g.id] }).maxAngle;
  };
  assert.equal(angle("Bajo 800", "left"), 90);
  assert.equal(angle("Superior 600", "left"), 90);
  assert.equal(angle("Torre", "right"), DOOR_OPEN_DEGREES);
  assert.equal(angle("Bajo 800", "right"), DOOR_OPEN_DEGREES);
});

test("animación: llega al objetivo en la duración indicada y salta con duración 0", () => {
  let v = 0;
  for (let i = 0; i < 9; i++) v = stepToward(v, 1, 0.05, 0.45);
  near(v, 1);
  assert.equal(stepToward(0, 1, 0.016, 0), 1);
  assert.equal(stepToward(1, 0, 0.1, 0.45) < 1, true);
  assert.equal(stepToward(0.5, 0.5, 0.1, 0.45), 0.5);
});

test("toGeometry marca como puerta solo -door y -door2, no los frentes de cajón", () => {
  const part = (id, role) => ({ id, role, visible: true, boxes: [[0, 0, 0, 1, 1, 1]] });
  const [g] = toGeometry([{ id: "m", name: "M", outer, parts: [part("m-door", "front"), part("m-door2", "front"), part("m-df1", "front"), part("m-side", "carcass")] }], {});
  assert.deepEqual(g.boxes.map((b) => b.door), [true, true, false, false]);
});
