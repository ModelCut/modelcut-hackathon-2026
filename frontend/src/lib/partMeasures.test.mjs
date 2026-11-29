import test from "node:test";
import assert from "node:assert/strict";
import { deviations, edgingMode, finalText, formatDeviation, hasDecimalCut, hasMeasures, measureRows, mm, providerOnly } from "./partMeasures.js";

// Forma de part.measures que devuelve el backend (valores del lateral 600x800x400 en taller, canto 0,45).
const side = {
  id: "m-side", name: "Lateral",
  measures: {
    mode: "taller", estimated: true, edge_thickness: 0.45,
    length: { design: 800, cut: 800, finished: 800, deviation: 0, edged_sides: 0, cut_integer: true },
    width: { design: 400, cut: 399.6, finished: 400.05, deviation: 0.05, edged_sides: 1, cut_integer: false },
  },
};
const neg = { measures: { mode: "taller", length: { deviation: -0.55, cut_integer: true }, width: { deviation: null, cut_integer: true } } };
const old = { id: "m-side", name: "Lateral", length: 800, width: 400 }; // proyecto antiguo: sin measures

test("formato en mm con coma y hasta 3 decimales", () => {
  assert.equal(mm(399.6), "399,6");
  assert.equal(mm(400.05), "400,05");
  assert.equal(mm(380.3333), "380,333");
  assert.equal(mm(null), "—");
});

test("desviaciones con signo explícito, sin tolerancia", () => {
  assert.equal(formatDeviation(0.05), "+0,05");
  assert.equal(formatDeviation(-0.55), "−0,55");
  assert.equal(formatDeviation(0), "0");
  assert.equal(formatDeviation(0.0001), "0"); // por debajo de 0,001 mm (precisión del backend)
  assert.equal(formatDeviation(null), "—");
  assert.deepEqual(deviations(neg).map((d) => [d.text, d.sign]), [["−0,55", "neg"], ["—", "none"]]);
});

test("filas de diseño, corte y terminada estimada tal como las envía el backend", () => {
  assert.deepEqual(measureRows(side), [
    { key: "design", label: "Diseño", text: "800 × 400" },
    { key: "cut", label: "Corte", text: "800 × 399,6" },
    { key: "finished", label: "Terminada (est.)", text: "800 × 400,05" },
  ]);
  assert.deepEqual(deviations(side).map((d) => d.text), ["0", "+0,05"]);
});

test("corte con decimales y modo de canteado", () => {
  assert.equal(hasDecimalCut(side), true);
  assert.equal(hasDecimalCut({ measures: { length: { cut_integer: true }, width: { cut_integer: true } } }), false);
  assert.equal(edgingMode([side]), "taller");
  assert.equal(edgingMode([side, { measures: { mode: "proveedor" } }]), "mixto");
});

test("proyectos antiguos: sin medidas nuevas", () => {
  assert.equal(measureRows(old), null);
  assert.equal(deviations(old), null);
  assert.equal(hasDecimalCut(old), false);
  assert.equal(hasMeasures([old]), false);
  assert.equal(edgingMode([old]), null);
});

// Modo proveedor (alcance del MVP): una sola medida final por pieza.
const prov = (l, w, intL = true, intW = true) => ({
  measures: { mode: "proveedor", length: { design: l, cut: l, finished: l, deviation: 0, cut_integer: intL },
    width: { design: w, cut: w, finished: w, deviation: 0, cut_integer: intW } },
});

test("modo proveedor: una sola medida final", () => {
  assert.equal(finalText(prov(797, 597)), "797 × 597");
  assert.equal(finalText(prov(565.5, 400, false)), "565,5 × 400");
  assert.equal(hasDecimalCut(prov(565.5, 400, false)), true);
  assert.equal(finalText(side), null); // taller: no aplica
  assert.equal(finalText(old), null);
});

test("despiece solo de proveedor o mixto", () => {
  assert.equal(providerOnly([prov(1, 1), prov(2, 2)]), true);
  assert.equal(providerOnly([prov(1, 1), side]), false);
  assert.equal(providerOnly([old]), false);
});
