import test from "node:test";
import assert from "node:assert/strict";
import { dimValidator, fieldCommit, REQUIRED_DIMS, validateDim } from "./moduleDims.js";

test("medidas válidas: se aceptan tal cual, sin redondear", () => {
  assert.deepEqual(validateDim("600", "Ancho"), { ok: true, value: 600, error: null });
  assert.deepEqual(validateDim(" 601.5 ", "Ancho"), { ok: true, value: 601.5, error: null });
  assert.deepEqual(validateDim("599,75", "Ancho"), { ok: true, value: 599.75, error: null }); // coma decimal
  assert.deepEqual(validateDim(870, "Alto"), { ok: true, value: 870, error: null });
});

test("mismas reglas que el servidor (DEV-020): obligatorio, número, mayor que 0", () => {
  for (const raw of ["", "   ", null, undefined]) assert.equal(validateDim(raw, "Ancho").error, "«Ancho» es obligatorio.");
  for (const raw of ["abc", "6a", true, NaN, Infinity, "Infinity"]) assert.equal(validateDim(raw, "Alto").error, "«Alto» debe ser un número.");
  for (const raw of ["0", 0, "-1", -600]) assert.equal(validateDim(raw, "Fondo").error, "«Fondo» debe ser mayor que 0.");
  for (const raw of ["", "abc", "-1"]) assert.equal(validateDim(raw, "Ancho").ok, false);
});

test("validador por medida con su etiqueta", () => {
  assert.deepEqual(Object.keys(REQUIRED_DIMS), ["width", "height", "depth"]);
  assert.equal(dimValidator("height")("").error, "«Alto» es obligatorio.");
  assert.equal(dimValidator("depth")("-5").error, "«Fondo» debe ser mayor que 0.");
});

test("vaciar el campo mientras se escribe: no se confirma ni se envía", () => {
  const v = dimValidator("width");
  assert.deepEqual(fieldCommit("", 600, v), { action: "error", error: "«Ancho» es obligatorio." });
  assert.deepEqual(fieldCommit("-1", 600, v), { action: "error", error: "«Ancho» debe ser mayor que 0." });
});

test("al corregir, se confirma la nueva medida y el guardado sigue", () => {
  const v = dimValidator("width");
  assert.deepEqual(fieldCommit("650", 600, v), { action: "commit", value: 650 });
  assert.deepEqual(fieldCommit("600", 600, v), { action: "none" }); // volver a la medida actual: nada que guardar
  assert.deepEqual(fieldCommit("600,0", 600, v), { action: "none" });
});

test("campos sin validador: comportamiento anterior", () => {
  assert.deepEqual(fieldCommit("", 3, undefined), { action: "commit", value: null });
  assert.deepEqual(fieldCommit("2.5", 3, undefined), { action: "commit", value: 2.5 });
  assert.deepEqual(fieldCommit("3", 3, undefined), { action: "none" });
});
