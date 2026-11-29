// DEV-028c: instrucciones de la IA híbrida iguales en ES y EN (salvo la frase de idioma), unidades de ambos idiomas,
// tiempo máximo de Gemini Nano y control de solicitudes duplicadas o tardías.
import test from "node:test";
import assert from "node:assert/strict";
import { LANGUAGE_SENTENCE, UNITS_RULE, buildPrompt, measuresLine } from "./aiPrompts.js";
import { AI_LOCAL_TIMEOUT_MS, AiTimeoutError, createRequestGate, withTimeout } from "./aiRequest.js";

const TEXTS = { es: "La pared mide 3,20 metros de ancho y 2,40 metros de alto", en: "The wall is 3.20 meters wide and 2.40 meters high" };
const neutral = (p, lang) => p.replace(LANGUAGE_SENTENCE[lang], "<LANG>");

for (const ui of ["es", "en"]) {
  for (const said of ["es", "en"]) {
    test(`espacio: interfaz ${ui} × instrucción ${said}`, () => {
      const p = buildPrompt("space", { text: TEXTS[said] }, ui);
      assert.ok(p.includes(LANGUAGE_SENTENCE[ui]));
      assert.ok(!p.includes(LANGUAGE_SENTENCE[ui === "es" ? "en" : "es"]));
      assert.ok(p.includes(UNITS_RULE));
      assert.ok(p.includes(TEXTS[said]));
      // Medidas ya convertidas de forma determinista, sea cual sea el idioma.
      assert.match(p, /= 3200 mm; .*= 2400 mm\./);
      // Mismas instrucciones en los dos idiomas de interfaz: solo cambia la frase de idioma.
      const other = ui === "es" ? "en" : "es";
      assert.equal(neutral(p, ui), neutral(buildPrompt("space", { text: TEXTS[said] }, other), other));
    });
  }
}

test("interpretar y foto: mismas instrucciones en ES y EN salvo la frase de idioma", () => {
  for (const [task, payload] of [["interpret", { text: TEXTS.en, templates: "- base: Base", category: "cocinas" }], ["photo", { note: "n" }]]) {
    assert.equal(neutral(buildPrompt(task, payload, "es"), "es"), neutral(buildPrompt(task, payload, "en"), "en"));
  }
  assert.ok(buildPrompt("interpret", { text: "x" }, "en").includes(UNITS_RULE));
  assert.ok(buildPrompt("photo", {}, "en").includes("NO estimes medidas numéricas"));
});

test("idioma desconocido: español; tarea desconocida: error", () => {
  assert.ok(buildPrompt("space", { text: "" }, "fr").includes(LANGUAGE_SENTENCE.es));
  assert.throws(() => buildPrompt("otra", {}, "es"));
});

test("sin medidas con unidad: el prompt pide no convertir y preguntar", () => {
  assert.match(measuresLine("la pared mide 320"), /ninguna/);
  assert.match(buildPrompt("space", { text: "wall 320" }, "en"), /ninguna/);
});

test("withTimeout: respuesta a tiempo pasa; si tarda, error ai_timeout y la respuesta tardía se descarta", async () => {
  assert.equal(AI_LOCAL_TIMEOUT_MS, 45000);
  assert.equal(await withTimeout(Promise.resolve("ok"), 50), "ok");
  const slow = new Promise((resolve) => setTimeout(() => resolve("tarde"), 80));
  await assert.rejects(withTimeout(slow, 10), (e) => e instanceof AiTimeoutError && e.code === "ai_timeout" && e.ms === 10);
  // Un fallo posterior al tiempo máximo no queda como promesa rechazada sin atender.
  const late = new Promise((_, reject) => setTimeout(() => reject(new Error("tarde")), 30));
  await assert.rejects(withTimeout(late, 5), { code: "ai_timeout" });
  await new Promise((r) => setTimeout(r, 100));
  await assert.rejects(withTimeout(Promise.reject(new Error("x")), 50), /x/);
});

test("createRequestGate: sin duplicados y solo la última solicitud muestra su resultado", () => {
  const g = createRequestGate();
  const a = g.start();
  assert.equal(a, 1);
  assert.equal(g.start(), null); // en curso: no se duplica
  assert.ok(g.busy && g.isCurrent(a));
  g.finish(a);
  assert.ok(!g.busy);
  const b = g.start();
  assert.ok(!g.isCurrent(a) && g.isCurrent(b));
  g.cancel(); // «Descartar» o cambio de espacio
  assert.ok(!g.isCurrent(b) && !g.busy);
  const c = g.start();
  g.finish(b); // la solicitud anulada termina tarde: no libera la nueva
  assert.ok(g.busy && g.isCurrent(c));
  assert.equal(g.isCurrent(null), false);
});
