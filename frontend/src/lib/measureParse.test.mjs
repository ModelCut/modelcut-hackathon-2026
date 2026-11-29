// DEV-028c: conversión determinista de medidas con unidad explícita (español e inglés) y comprobación de la propuesta
// de la IA. Regresión del fallo de Gemini Nano: «3.20 meters» interpretado como 320 mm en lugar de 3200 mm.
import test from "node:test";
import assert from "node:assert/strict";
import { explicitMeasures, parseNumber, reconcileSpace } from "./measureParse.js";

const mm = (text) => explicitMeasures(text).map((m) => m.mm);

test("casos obligatorios: 3.20 meters, 3,20 metros, 320 cm, 3200 mm y 2.40 meters", () => {
  assert.deepEqual(mm("3.20 meters"), [3200]);
  assert.deepEqual(mm("3,20 metros"), [3200]);
  assert.deepEqual(mm("320 cm"), [3200]);
  assert.deepEqual(mm("3200 mm"), [3200]);
  assert.deepEqual(mm("2.40 meters"), [2400]);
});

test("unidades y separadores de ambos idiomas", () => {
  assert.deepEqual(mm("The wall is 3.20 meters wide and 2.40 meters high"), [3200, 2400]);
  assert.deepEqual(mm("La pared mide 3,20 m y tiene 2,40 metros de alto"), [3200, 2400]);
  assert.deepEqual(mm("a 25 cm column 80 centimeters from the corner"), [250, 800]);
  assert.deepEqual(mm("una columna de 25 centímetros a 80 cm de la esquina"), [250, 800]);
  assert.deepEqual(mm("3 metres, 1.5 cm, 600 millimeters, 450 milímetros"), [3000, 15, 600, 450]);
  assert.deepEqual(mm("2.5m x 60cm"), [2500, 600]);
  assert.deepEqual(mm("3.200 mm y 3,200 mm"), [3200, 3200]); // miles en milímetros
  assert.deepEqual(mm("1.234,5 mm"), [1234.5]);
});

test("sin unidad o con palabras que empiezan por m: no hay medida", () => {
  assert.deepEqual(mm("la pared mide 320 de ancho"), []);
  assert.deepEqual(mm("3 mesas y 2 muebles"), []);
  assert.deepEqual(mm(""), []);
  assert.deepEqual(mm(undefined), []);
});

test("parseNumber: coma o punto decimal", () => {
  assert.equal(parseNumber("3,20", "m"), 3.2);
  assert.equal(parseNumber("3.20", "m"), 3.2);
  assert.equal(parseNumber("3.200", "mm"), 3200);
  assert.equal(parseNumber("1.234,5", "mm"), 1234.5);
  assert.equal(parseNumber("320", "cm"), 320);
});

test("reconcileSpace: corrige el error de unidad de la IA (320 → 3200) e informa", () => {
  const r = reconcileSpace({ width: 320, height: 2400 }, "The wall is 3.20 meters wide and 2.40 meters high");
  assert.equal(r.width, 3200);
  assert.equal(r.height, 2400);
  assert.deepEqual(r.checks.corrected, [{ field: "width", from: 320, to: 3200 }]);
  assert.deepEqual(r.checks.unverified, []);
  assert.deepEqual(r.checks.measures, [3200, 2400]);
});

test("reconcileSpace: valores en metros sin convertir (3.2) o con un cero de más (32000) también se corrigen", () => {
  assert.equal(reconcileSpace({ width: 3.2 }, "3,20 metros").width, 3200);
  assert.equal(reconcileSpace({ width: 32000 }, "3,20 metros").width, 3200);
});

test("reconcileSpace: las medidas correctas se conservan sin avisos", () => {
  const r = reconcileSpace({ width: 3200, depth: 600, obstacles: [{ type: "columna", x: 800, width: 250, y: 0, height: null }] },
    "pared de 3,20 m, fondo 60 cm, columna de 25 cm a 80 cm de la esquina");
  assert.equal(r.width, 3200);
  assert.equal(r.depth, 600);
  assert.deepEqual(r.obstacles[0], { type: "columna", x: 800, width: 250, y: 0, height: null });
  assert.deepEqual(r.checks.corrected, []);
  assert.deepEqual(r.checks.unverified, []);
});

test("reconcileSpace: sin unidad explícita no se aplica (null) y queda para el carpintero", () => {
  const r = reconcileSpace({ width: 320, obstacles: [{ type: "columna", x: 80, width: 25 }] }, "la pared mide 320 y la columna 25 a 80");
  assert.equal(r.width, null);
  assert.equal(r.obstacles[0].x, null);
  assert.equal(r.obstacles[0].width, null);
  assert.deepEqual(r.checks.unverified.map((u) => u.field), ["width", "obstacles.0.x", "obstacles.0.width"]);
});

test("reconcileSpace: posiciones en 0 se conservan; obstáculo en cm se corrige a mm", () => {
  const r = reconcileSpace({ obstacles: [{ type: "columna", x: 80, width: 25, y: 0 }] }, "column 25 cm wide, 80 cm from the corner");
  assert.deepEqual([r.obstacles[0].x, r.obstacles[0].width, r.obstacles[0].y], [800, 250, 0]);
  assert.equal(r.checks.corrected.length, 2);
});

test("reconcileSpace: no modifica la entrada y deja lo que no es número para validate()", () => {
  const data = { width: 320, height: "alto", obstacles: "x" };
  const r = reconcileSpace(data, "3.20 meters");
  assert.deepEqual(data, { width: 320, height: "alto", obstacles: "x" });
  assert.equal(r.height, "alto");
  assert.deepEqual(r.obstacles, []);
  assert.equal(r.depth, undefined);
  assert.deepEqual(reconcileSpace(null, "").checks, { measures: [], corrected: [], unverified: [] });
});
