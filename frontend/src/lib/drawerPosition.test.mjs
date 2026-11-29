// Posición de los cajones propuesta por la IA (params.drawer_position): solo "top" o "bottom" se aplican.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { cleanParamAction, validDrawerPosition, withDrawerPosition } from "./drawerPosition.js";
import { DRAWER_RULE, LANGUAGE_SENTENCE, buildPrompt } from "./aiPrompts.js";
import { SCHEMAS, toChromeSchema } from "./aiSchemas.js";
import { EN } from "./i18n/en.js";

test("valores válidos y desconocidos", () => {
  assert.equal(validDrawerPosition("top"), "top");
  assert.equal(validDrawerPosition("bottom"), "bottom");
  for (const v of ["abajo", "", null, undefined, 1]) assert.equal(validDrawerPosition(v), null);
});

test("aplicar la posición pedida sin tocar lo demás; sin valor válido, la predeterminada", () => {
  const m = { id: "m1", template: "closet", params: { width: 1000, drawers: 2, drawer_position: "bottom" } };
  assert.deepEqual(withDrawerPosition(m, "top").params, { width: 1000, drawers: 2, drawer_position: "top" });
  assert.equal(withDrawerPosition(m, "arriba"), m);
  assert.equal(withDrawerPosition(m, undefined), m);
  assert.deepEqual(m.params.drawer_position, "bottom"); // no se modifica el original
});

test("acciones de la IA: drawer_position solo con top o bottom", () => {
  assert.equal(cleanParamAction({ param: "drawer_position", value: "middle" }), null);
  assert.deepEqual(cleanParamAction({ param: "drawer_position", value: "bottom" }), { param: "drawer_position", value: "bottom" });
  assert.deepEqual(cleanParamAction({ param: "width", value: 900 }), { param: "width", value: 900 });
});

test("instrucción de cajones en ES y EN (idéntica salvo el idioma) y esquema con el campo opcional", () => {
  for (const lang of ["es", "en"]) assert.ok(buildPrompt("interpret", { text: "clóset con gavetas arriba" }, lang).includes(DRAWER_RULE));
  const es = buildPrompt("interpret", { text: "x" }, "es").replace(LANGUAGE_SENTENCE.es, "");
  const en = buildPrompt("interpret", { text: "x" }, "en").replace(LANGUAGE_SENTENCE.en, "");
  assert.equal(es, en);
  const mod = toChromeSchema(SCHEMAS.interpret).properties.modules.items;
  assert.deepEqual(mod.properties.drawer_position.enum, ["top", "bottom"]);
  assert.ok(!mod.required.includes("drawer_position"));
});

test("selector del editor y conversión de propuestas", () => {
  for (const k of ["Posición de los cajones", "Arriba", "Abajo (altura accesible)"]) assert.ok(EN[k], k);
  const panel = readFileSync(new URL("../pages/editor/ModulePanel.jsx", import.meta.url), "utf8");
  assert.match(panel, /module-drawer-position-select/);
  for (const f of ["../pages/AiStart.jsx", "../pages/NewQuote.jsx", "../pages/editor/Assistant.jsx"]) {
    assert.match(readFileSync(new URL(f, import.meta.url), "utf8"), /withDrawerPosition\(/, f);
  }
});
