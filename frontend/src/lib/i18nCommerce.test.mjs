// DEV-028d: despiece, plano de corte, costes, cotización y fabricación en español e inglés.
// Solo cambia la presentación: claves internas, medidas, importes y datos del carpintero no cambian.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { costLabel, setLang, sysText, t } from "./i18n.js";
import { EN } from "./i18n/en.js";
import { ES } from "./i18n/es.js";
import { SYSTEM_TEXTS } from "./i18n/system.js";
import { localizeItemDetail } from "./portalViewer.js";
import { REASON_LABEL, reasonLabel, statusSummary } from "./priceCheck.js";
import { JUSTIFICATIONS } from "./costLines.js";
import { EDGING_LABELS, deviations, edgingLabel, measureRows, mm } from "./partMeasures.js";

const inEnglish = (fn) => { setLang("en", { persist: false }); try { return fn(); } finally { setLang("es", { persist: false }); } };

test("conceptos de coste del motor: catálogo genérico traducido, nombres del carpintero intactos", () => {
  inEnglish(() => {
    assert.equal(costLabel("Melamina Blanco 18 mm — 3 tablero(s)"), "White melamine 18 mm — 3 board(s)");
    assert.equal(costLabel("Tablero ficticio roble 18 — 2 tablero(s)"), "Tablero ficticio roble 18 — 2 board(s)");
    assert.equal(costLabel("Canto PVC Blanco 0.45 mm — 12.4 m"), "White PVC edge banding 0.45 mm — 12.4 m");
    assert.equal(costLabel("Bisagra cazoleta 35 mm recta × 8"), "Straight 35 mm cup hinge × 8");
    assert.equal(costLabel("Encimera granito — 2.5 m"), "Countertop granite — 2.5 m");
    assert.equal(costLabel("Corte"), "Cutting");
    assert.equal(costLabel("Mano de obra"), "Labor");
    assert.equal(costLabel("Tableros"), "Boards");
    assert.equal(costLabel("Subtotal de venta"), "Sale subtotal");
    assert.equal(costLabel("Concepto propio"), "Concepto propio");
  });
  assert.equal(costLabel("Melamina Blanco 18 mm — 3 tablero(s)"), "Melamina Blanco 18 mm — 3 tablero(s)");
  assert.equal(costLabel("Corte"), "Corte");
  assert.equal(costLabel(null), null);
});

test("detalle de la partida: etiquetas y materiales genéricos; medidas y materiales propios intactos", () => {
  const d = "600 × 870 × 560 mm · Estructura: Melamina Blanco 18 mm · Frentes: Roble del carpintero";
  assert.equal(localizeItemDetail(d), d);
  assert.equal(inEnglish(() => localizeItemDetail(d)), "600 × 870 × 560 mm · Carcass: White melamine 18 mm · Fronts: Roble del carpintero");
  assert.equal(inEnglish(() => localizeItemDetail("Otro formato")), "Otro formato");
});

test("etapas de la orden de fabricación: predeterminadas traducidas, propias intactas", () => {
  for (const s of SYSTEM_TEXTS.manufacturing_stages) assert.equal(inEnglish(() => sysText(s)), EN[s], s);
  assert.equal(sysText("Corte"), "Corte");
  assert.equal(inEnglish(() => sysText("Lacado especial")), "Lacado especial");
});

test("precios: motivos, justificaciones y resumen en inglés", () => {
  for (const v of Object.values(REASON_LABEL)) assert.ok(EN[v], `falta en en.js: ${v}`);
  for (const [, v] of JUSTIFICATIONS) assert.ok(EN[v], `falta en en.js: ${v}`);
  for (const v of Object.values(EDGING_LABELS)) assert.ok(EN[v], `falta en en.js: ${v}`);
  assert.equal(inEnglish(() => reasonLabel("negative")), "Negative unit price");
  assert.equal(reasonLabel("desconocido"), "desconocido");
  assert.equal(inEnglish(() => statusSummary({ blocking: [{}, {}] }).text), "2 item(s) with a negative price: the quote cannot be sent or exported.");
  assert.equal(statusSummary({ incomplete: [{}], confirmed: true }).text, "1 concepto(s) en 0 o sin precio, confirmados como posiblemente incompletos.");
});

test("medidas del despiece: separador decimal del idioma y etiquetas; el valor no cambia", () => {
  const part = { measures: { mode: "taller", length: { design: 600, cut: 599.1, finished: 600, deviation: 0.45 }, width: { design: 400, cut: 399.1, finished: 400, deviation: -0.55 } } };
  assert.equal(mm(399.1), "399,1");
  assert.equal(inEnglish(() => mm(399.1)), "399.1");
  assert.deepEqual(measureRows(part).map((r) => r.label), ["Diseño", "Corte", "Terminada (est.)"]);
  assert.deepEqual(inEnglish(() => measureRows(part).map((r) => r.label)), ["Design", "Cut", "Finished (est.)"]);
  assert.deepEqual(inEnglish(() => deviations(part).map((d) => [d.label, d.text])), [["L", "+0.45"], ["W", "−0.55"]]);
  assert.deepEqual(deviations(part).map((d) => [d.label, d.text]), [["L", "+0,45"], ["A", "−0,55"]]);
  assert.equal(inEnglish(() => edgingLabel("proveedor")), "the cutting center applies the edge banding and delivers each part at its final size");
});

test("WhatsApp: mensaje en el idioma del carpintero, con nombres y enlace tal cual", () => {
  const p = { name: "Ana", number: "COT-0001", company: "Taller Uno", link: "https://x/p/tok" };
  const k = "Hola {name}, te comparto la cotización {number} de {company}: {link}";
  assert.equal(t(k, p), "Hola Ana, te comparto la cotización COT-0001 de Taller Uno: https://x/p/tok");
  assert.equal(inEnglish(() => t(k, p)), "Hi Ana, here is quote COT-0001 from Taller Uno: https://x/p/tok");
});

test("claves con nombre del despiece: en los dos diccionarios", () => {
  for (const k of ["label.cutSize", "dim.L", "dim.A", "head.edges", "head.edgesBanded", "head.final", "head.measures", "head.finalLA", "head.cutLA"]) {
    assert.ok(ES[k] && EN[k], k);
  }
});

test("CSV y texto de cotización con IA piden el idioma de la interfaz", () => {
  const parts = readFileSync(new URL("../pages/editor/PartsPanel.jsx", import.meta.url), "utf8");
  assert.match(parts, /export\/parts\.csv\?lang=\$\{getLang\(\)\}/);
  const quote = readFileSync(new URL("../pages/QuoteView.jsx", import.meta.url), "utf8");
  assert.match(quote, /\/ai\/quote-text", \{ project_id: q\.project_id, lang: getLang\(\) \}/);
  assert.match(quote, /pdf\?lang=\$\{getLang\(\)\}/);
});
