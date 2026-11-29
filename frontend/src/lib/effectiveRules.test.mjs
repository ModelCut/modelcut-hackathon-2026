import test from "node:test";
import assert from "node:assert/strict";
import { effectiveHint, effectiveRule, projectProfile } from "./effectiveRules.js";

// Respuesta del backend para un proyecto con perfil nuevo (forma de compute.modules[].effective_rules).
const modNew = {
  id: "m1",
  effective_rules: {
    groove_depth: { value: 4, source: "profile" },
    edge_gap: { value: 2.5, source: "company" },
    door_gap: { value: 2, source: "module" },
    slide_length: { value: 400, source: "catalog" },
    shelf_setback: { value: 20, source: "engine" },
  },
};
const modOld = { id: "m1", outer: { width: 600 } }; // proyecto antiguo: sin effective_rules

test("perfil del proyecto: nuevo y original", () => {
  assert.deepEqual(projectProfile({ calc_profile: "ref-2026-11" }), { name: "ref-2026-11", label: "reglas del carpintero de referencia (nov. 2026)" });
  assert.deepEqual(projectProfile({}), { name: "emergent-v1", label: "cálculo original" });
  assert.deepEqual(projectProfile(null), { name: "emergent-v1", label: "cálculo original" });
  assert.equal(projectProfile({ calc_profile: "otro" }).label, "otro");
});

test("la ranura del perfil nuevo se muestra con 4 mm y origen perfil", () => {
  const r = effectiveRule(modNew, "groove_depth");
  assert.deepEqual(r, { value: 4, source: "profile", sourceLabel: "perfil de cálculo" });
  assert.equal(effectiveHint(r), "Valor efectivo · origen: perfil de cálculo");
});

test("muestra tal cual el valor y el origen que devuelve el backend", () => {
  assert.equal(effectiveRule(modNew, "edge_gap").value, 2.5);
  assert.equal(effectiveRule(modNew, "edge_gap").sourceLabel, "configuración de la empresa");
  assert.equal(effectiveRule(modNew, "door_gap").sourceLabel, "ajuste del módulo");
  assert.equal(effectiveRule(modNew, "slide_length").sourceLabel, "catálogo de herrajes");
  assert.equal(effectiveRule(modNew, "shelf_setback").sourceLabel, "valor del motor");
});

test("proyectos antiguos o reglas ausentes: null, sin inventar valores", () => {
  assert.equal(effectiveRule(modOld, "groove_depth"), null);
  assert.equal(effectiveRule(undefined, "groove_depth"), null);
  assert.equal(effectiveRule(modNew, "no_existe"), null);
  assert.equal(effectiveRule({ effective_rules: { edge_gap: { value: null, source: "company" } } }, "edge_gap"), null);
  assert.equal(effectiveHint(null), undefined);
});
