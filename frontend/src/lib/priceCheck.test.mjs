import { test } from "node:test";
import assert from "node:assert/strict";
import { nextStep, priceErrorDetail, statusSummary, REASON_LABEL } from "./priceCheck.js";

const neg = { key: "hw:hd", label: "Manija × 2", reason: "negative" };
const zero = { key: "hw:hg", label: "Bisagra × 4", reason: "zero" };

test("precios válidos: se continúa sin preguntar", () => {
  assert.equal(nextStep({ blocking: [], incomplete: [], confirmed: false }), "proceed");
  assert.equal(statusSummary({ blocking: [], incomplete: [] }), null);
});

test("negativo bloquea aunque haya confirmación o incompletos", () => {
  assert.equal(nextStep({ blocking: [neg], incomplete: [], confirmed: false }), "blocked");
  assert.equal(nextStep({ blocking: [neg], incomplete: [zero], confirmed: true }), "blocked");
  assert.equal(statusSummary({ blocking: [neg], incomplete: [zero] }).tone, "red");
});

test("incompleto pide confirmación una vez; confirmado se continúa", () => {
  assert.equal(nextStep({ blocking: [], incomplete: [zero], confirmed: false }), "confirm");
  assert.equal(nextStep({ blocking: [], incomplete: [zero], confirmed: true }), "proceed");
  assert.equal(statusSummary({ blocking: [], incomplete: [zero], confirmed: false }).tone, "amber");
  assert.equal(statusSummary({ blocking: [], incomplete: [zero], confirmed: true }).tone, "slate");
});

test("sin datos de comprobación no bloquea en el cliente (el backend decide)", () => {
  assert.equal(nextStep(null), "proceed");
});

test("detecta los 409 de precios y deja pasar los demás errores", () => {
  const e = (status, detail) => ({ response: { status, data: { detail } } });
  assert.equal(priceErrorDetail(e(409, { code: "price_blocked", blocking: [neg] })).code, "price_blocked");
  assert.equal(priceErrorDetail(e(409, { code: "price_confirmation_required" })).code, "price_confirmation_required");
  assert.equal(priceErrorDetail(e(409, "Esta cotización ya fue compartida.")), null);
  assert.equal(priceErrorDetail(e(400, { code: "price_blocked" })), null);
  assert.equal(priceErrorDetail(new Error("red")), null);
});

test("todas las razones del backend tienen texto", () => {
  for (const r of ["negative", "negative_cost", "negative_total", "zero", "missing", "invalid", "pending", "zero_total"]) assert.ok(REASON_LABEL[r], r);
});
