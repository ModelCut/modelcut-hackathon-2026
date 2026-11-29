import { test } from "node:test";
import assert from "node:assert/strict";
import { setLineUnit, setLineJustification, resetLine, isCustomized, lineState, hasUnitPrice, justificationsFor,
  markZeroServicesNotApplicable } from "./costLines.js";

test("precio unitario del proyecto: sustituye el ajuste anterior del total y no muta el original", () => {
  const p0 = { overrides: { "hw:hg": 0, labor: 10 }, line_settings: {} };
  const p1 = setLineUnit(p0, "hw:hg", 4500);
  assert.deepEqual(p1.line_settings, { "hw:hg": { unit: 4500 } });
  assert.deepEqual(p1.overrides, { labor: 10 });
  assert.deepEqual(p0.overrides, { "hw:hg": 0, labor: 10 }); // sin mutar
});

test("un 0 escrito se guarda como 0; vacío vuelve al catálogo", () => {
  const p1 = setLineUnit({}, "board:m1", 0);
  assert.deepEqual(p1.line_settings, { "board:m1": { unit: 0 } });
  const p2 = setLineUnit(p1, "board:m1", null);
  assert.deepEqual(p2.line_settings, {});
});

test("justificación y restablecer", () => {
  let p = setLineJustification({}, "transport", "not_applicable");
  assert.deepEqual(p.line_settings, { transport: { justification: "not_applicable" } });
  p = setLineUnit(p, "transport", 0);
  assert.deepEqual(p.line_settings.transport, { justification: "not_applicable", unit: 0 });
  p = setLineJustification(p, "transport", "");
  assert.deepEqual(p.line_settings.transport, { unit: 0 });
  assert.equal(setLineJustification({}, "x", "inventada").line_settings.x, undefined);
  p = resetLine({ ...p, overrides: { transport: 5 } }, "transport");
  assert.ok(!isCustomized(p, "transport"));
});

test("estado de la línea", () => {
  assert.equal(lineState({ cost: 0 }), "zero");
  assert.equal(lineState({ cost: 0, justification: "client_supplied" }), "justified");
  assert.equal(lineState({ cost: 10, justification: "pending" }), "pending");
  assert.equal(lineState({ cost: 10 }), "ok");
});

test("líneas con precio unitario y opciones de justificación", () => {
  assert.ok(hasUnitPrice({ key: "board:a", qty: 2, unit: 100, cost: 200 }));
  assert.ok(!hasUnitPrice({ key: "labor", cost: 0 }));
  assert.ok(justificationsFor({ key: "board:a" }).some(([k]) => k === "client_supplied"));
  assert.ok(!justificationsFor({ key: "labor" }).some(([k]) => k === "client_supplied"));
});

test("atajo: servicios en 0 como «No aplica» sin tocar materiales ni importes", () => {
  const lines = [{ key: "machining", cost: 0 }, { key: "labor", cost: 50 }, { key: "board:a", qty: 1, unit: 0, cost: 0 }];
  const p = markZeroServicesNotApplicable({}, lines);
  assert.deepEqual(p.line_settings, { machining: { justification: "not_applicable" } });
});
