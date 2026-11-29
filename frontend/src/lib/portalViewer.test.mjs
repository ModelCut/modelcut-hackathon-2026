import { test } from "node:test";
import assert from "node:assert/strict";
import { viewerCapabilities, PORTAL_DIM_MODES } from "./portalViewer.js";

test("cotización antigua (sin marcas de puertas ni cajones): se ocultan esas funciones", () => {
  const old = [{ id: "m", visible: true, boxes: [{ role: "front", b: [0, 0, 0, 1, 1, 1] }] }];
  assert.deepEqual(viewerCapabilities(old), { doors: false, drawers: false, modules: true });
});

test("cotización nueva: puertas y cajones disponibles", () => {
  const geo = [
    { id: "a", visible: true, boxes: [{ role: "front", b: [], door: true }], drawers: [] },
    { id: "b", visible: true, boxes: [], drawers: [{ index: 0, complete: true, travel: 383 }] },
  ];
  assert.deepEqual(viewerCapabilities(geo), { doors: true, drawers: true, modules: true });
  assert.equal(viewerCapabilities([{ id: "c", visible: true, boxes: [], drawers: [{ complete: false, travel: 0 }] }]).drawers, false);
});

test("cotas del cliente: sin «por pieza»", () => {
  assert.deepEqual(PORTAL_DIM_MODES.map(([k]) => k), ["off", "total", "module"]);
});

// ---------------------------------------------------------------- DEV-026: paredes del 2D del cliente
import { readFileSync } from "node:fs";
import { availableWalls, currentWall } from "./portalViewer.js";

const mod = (id, wall, visible = true) => ({ id, ...(wall === undefined ? {} : { wall }), visible });

test("paredes disponibles: solo las que tienen módulos visibles, en orden A, B, C", () => {
  assert.deepEqual(availableWalls([mod("c", "C"), mod("a", "A"), mod("b", "B"), mod("a2", "A")]), ["A", "B", "C"]);
  assert.deepEqual(availableWalls([mod("b", "B"), mod("c", "C")]), ["B", "C"]);
  assert.deepEqual(availableWalls([mod("a", "A"), mod("b", "B", false)]), ["A"]);
});

test("una sola pared (el selector se oculta) y casos sin datos", () => {
  assert.deepEqual(availableWalls([mod("a"), mod("b", null)]), ["A"]); // sin pared = A, como en el editor
  assert.deepEqual(availableWalls([mod("c", "C")]), ["C"]);
  assert.deepEqual(availableWalls([]), ["A"]);
  assert.deepEqual(availableWalls(undefined), ["A"]);
  assert.deepEqual(availableWalls([null, mod("x", "B", false)]), ["A"]);
});

test("otra pared guardada se muestra al final", () => {
  assert.deepEqual(availableWalls([mod("d", "D"), mod("a", "A")]), ["A", "D"]);
});

test("pared mostrada: la elegida si existe; si no, la primera disponible", () => {
  assert.equal(currentWall(["A", "B"], "B"), "B");
  assert.equal(currentWall(["A", "B"], null), "A");
  assert.equal(currentWall(["B", "C"], "A"), "B");
});

test("visor del cliente: 2D de solo lectura con la pared elegida", () => {
  const src = readFileSync(new URL("../components/SharedViewer.jsx", import.meta.url), "utf8");
  const elev = src.match(/<Elevation2D[^>]*\/>/)[0];
  assert.match(elev, /wall=\{wall\}/);
  assert.doesNotMatch(elev, /onMove|collisionZones/);
  assert.match(src, /walls\.length > 1/);
  assert.doesNotMatch(src, /pricing|margin|updateModule/i);
});

// ---------------------------------------------------------------- DEV-027: controles de cámara en el 3D del cliente
test("visor del cliente: 3D con los controles de cámara del editor y sin funciones de edición", () => {
  const src = readFileSync(new URL("../components/SharedViewer.jsx", import.meta.url), "utf8");
  const v3d = src.match(/<Viewer3D[^>]*\/>/)[0];
  assert.match(v3d, /\bcameraControls\b/);
  assert.match(v3d, /\bmodulesSelectable\b/);
  assert.doesNotMatch(v3d, /piecesSelectable|collisionZones|explosion|interior|onMove/);
});

test("visor del cliente: la ayuda queda fuera del área del visor (no tapa los botones de vista)", () => {
  const src = readFileSync(new URL("../components/SharedViewer.jsx", import.meta.url), "utf8");
  const hint = src.match(/<p [^>]*data-testid="portal-viewer-hint"[^>]*>/)[0];
  assert.doesNotMatch(hint, /\babsolute\b/);
});
