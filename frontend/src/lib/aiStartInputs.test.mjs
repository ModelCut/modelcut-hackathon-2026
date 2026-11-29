// «Desde cero con IA»: medidas del espacio escritas en la descripción y posición de gavetas pedida expresamente.
// Sin IA: funciones deterministas, iguales en español e inglés y sea cual sea el idioma de la interfaz.
import test from "node:test";
import assert from "node:assert/strict";
import { setLang } from "./i18n.js";
import { mergeSpaceFields, spaceFieldsFromText } from "./measureParse.js";
import { drawerIntent, enforceDrawerRequirement, normalizeDrawerPosition } from "./drawerPosition.js";

const bothUi = (fn) => { for (const l of ["es", "en"]) { setLang(l, { persist: false }); try { fn(l); } finally { setLang("es", { persist: false }); } } };
const vals = (text) => spaceFieldsFromText(text).values;

test("medidas del espacio en ES y EN, con su unidad", () => bothUi(() => {
  assert.deepEqual(vals("La pared mide 3,20 m de ancho y 2,40 m de alto, fondo 60 cm"), { width: 3200, height: 2400, depth: 600 });
  assert.deepEqual(vals("The wall is 3.20 meters wide and 2.40 meters high; depth 60 cm"), { width: 3200, height: 2400, depth: 600 });
  assert.deepEqual(vals("Ancho 320 cm, altura 2400 mm, profundidad 0,6 m"), { width: 3200, height: 2400, depth: 600 });
  assert.deepEqual(vals("Width 3.2 m, height 240 cm, 600 mm deep"), { width: 3200, height: 2400, depth: 600 });
  assert.deepEqual(vals("La pared mide 3,20 m"), { width: 3200, height: null, depth: null });
}));

test("no se inventa: obstáculos, posiciones y números sin unidad no son medidas del espacio", () => {
  const r = spaceFieldsFromText("La pared mide 3,20 m pero hay una columna de 25 cm a 80 cm de la esquina");
  assert.deepEqual(r.values, { width: 3200, height: null, depth: null });
  assert.deepEqual(r.unassigned, ["25 cm", "80 cm"]);
  assert.deepEqual(vals("Hay una ventana de 1,2 m de ancho"), { width: null, height: null, depth: null });
  assert.deepEqual(vals("There is a 90 cm wide door"), { width: null, height: null, depth: null });
  assert.deepEqual(vals("ancho 320, alto 240"), { width: null, height: null, depth: null });
  assert.deepEqual(vals(""), { width: null, height: null, depth: null });
});

test("medidas contradictorias en la descripción: no se rellena y se pide aclaración", () => {
  const r = spaceFieldsFromText("Ancho 3 m. Luego dice que la pared mide 3,20 m. Alto 2,4 m");
  assert.equal(r.values.width, null);
  assert.deepEqual(r.conflicts, [{ field: "width", values: [3000, 3200] }]);
  assert.equal(r.values.height, 2400);
  assert.deepEqual(spaceFieldsFromText("ancho 3,20 m; width 320 cm").conflicts, []); // la misma medida dos veces
});

test("unir con el formulario: rellena vacíos, no sobrescribe y detecta contradicciones", () => {
  const ex = spaceFieldsFromText("La pared mide 3,20 m de ancho y 2,40 m de alto");
  const a = mergeSpaceFields({ width: null, height: null, depth: null }, ex);
  assert.deepEqual([a.space.width, a.space.height, a.space.depth], [3200, 2400, null]);
  assert.deepEqual(a.filled, ["width", "height"]);
  const b = mergeSpaceFields({ width: 3000, height: null, depth: 500 }, ex);
  assert.equal(b.space.width, 3000); // escrito a mano: no se toca
  assert.deepEqual(b.contradictions, [{ field: "width", reason: "form", form: 3000, values: [3200] }]);
  assert.equal(b.space.depth, 500);
  // Un campo rellenado desde la descripción se actualiza si cambia la descripción, y se vacía si la medida desaparece
  const c = mergeSpaceFields({ width: 3200, height: 2400 }, spaceFieldsFromText("La pared mide 3,5 m de ancho"), ["width", "height"]);
  assert.deepEqual([c.space.width, c.space.height, c.contradictions.length], [3500, null, 0]);
  const d = mergeSpaceFields({ width: null }, spaceFieldsFromText("Ancho 3 m. Ancho 3,2 m"));
  assert.equal(d.space.width, null);
  assert.equal(d.contradictions[0].reason, "description");
});

test("posición de gavetas pedida expresamente, en ES y EN", () => bothUi(() => {
  assert.equal(drawerIntent("Quiero un clóset con las gavetas arriba").position, "top");
  assert.equal(drawerIntent("Closet with the drawers at the top").position, "top");
  assert.equal(drawerIntent("clóset con gavetas en la parte superior").position, "top");
  assert.equal(drawerIntent("Wardrobe, drawers in the upper part").position, "top");
  assert.equal(drawerIntent("clóset con cajones abajo").position, "bottom");
  assert.equal(drawerIntent("closet with lower drawers").position, "bottom");
}));

test("negaciones", () => {
  assert.equal(drawerIntent("No quiero las gavetas arriba").position, "bottom");
  assert.equal(drawerIntent("gavetas abajo, no arriba").position, "bottom");
  assert.equal(drawerIntent("Drawers not at the top").position, "bottom");
  assert.equal(drawerIntent("I don't want the drawers at the bottom").position, "top");
  assert.equal(drawerIntent("cajones en lugar de abajo, arriba").position, "top");
  assert.equal(drawerIntent("No tengo mucho espacio en la habitación, gavetas arriba").position, "top"); // «no» lejos: no niega
});

test("sin instrucción explícita, se conservan los valores predeterminados", () => {
  for (const s of ["Clóset para una habitación con gavetas", "closet with drawers and a hanging rail", "sin cajones", "una cocina con mueble superior y cajonera", ""]) {
    assert.equal(drawerIntent(s).position, null, s);
    assert.ok(!drawerIntent(s).ambiguous, s);
  }
});

test("posiciones distintas por mueble: no se aplica una global; contradicciones: se pregunta", () => {
  const m = drawerIntent("Clóset con gavetas arriba y zapatero con cajones abajo");
  assert.equal(m.position, null);
  assert.ok(m.mixed);
  assert.deepEqual(m.byModule, { closet: "top", shoe: "bottom" });
  const en = drawerIntent("Wardrobe with drawers at the top; shoe cabinet with drawers at the bottom");
  assert.ok(en.mixed && en.byModule.closet === "top" && en.byModule.shoe === "bottom");
  const amb = drawerIntent("Gavetas arriba. Mejor gavetas abajo");
  assert.ok(amb.ambiguous && amb.position === null);
});

test("requisito en las propuestas y al convertir: solo módulos con cajones", () => {
  const mods = [{ template: "closet", drawer_position: "bottom" }, { template: "closet" }, { template: "base" }, { template: "floating", drawer_position: "top" }];
  const r = enforceDrawerRequirement(mods, "top");
  assert.deepEqual(r.modules.map((x) => x.drawer_position), ["top", "top", undefined, "top"]);
  assert.equal(r.corrected, 2);
  assert.equal(enforceDrawerRequirement(mods, null).modules, mods); // sin requisito, sin cambios
  assert.equal(normalizeDrawerPosition(" Arriba "), "top");
  assert.equal(normalizeDrawerPosition("lower"), "bottom");
  assert.equal(normalizeDrawerPosition("middle"), null);
});
