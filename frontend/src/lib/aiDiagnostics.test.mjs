import { test } from "node:test";
import assert from "node:assert/strict";
import { diag, safeReason, httpStatus, PROVIDER_LABEL, DIAG_ENABLED } from "./aiDiagnostics.js";

test("el motivo de error no incluye URLs, claves ni tokens", () => {
  const e = new Error("AI: Error fetching from https://firebasevertexai.googleapis.com/v1beta/projects/x:generateContent?key=AIzaSyA1234567890abcdefghijklmnopqrstu: [401 ] Firebase App Check token is invalid. eyJhbGciOiJSUzI1NiIsImtpZCI6IjEyMzQ1Njc4OTAifQ");
  const r = safeReason(e);
  assert.ok(!r.includes("http") && !r.includes("AIza") && !r.includes("eyJ"), r);
  assert.ok(r.includes("App Check token is invalid"));
  assert.ok(r.length <= 200);
  assert.equal(httpStatus(e), 401);
  assert.equal(httpStatus({ response: { status: 503 } }), 503);
  assert.equal(httpStatus(new Error("otro")), null);
});

test("los diagnósticos solo se escriben en desarrollo", () => {
  const seen = [];
  const sink = { info: (...a) => seen.push(a) };
  const wrote = diag("respuesta", { task: "space", proveedor: PROVIDER_LABEL.on_device }, sink);
  assert.equal(wrote, DIAG_ENABLED);
  assert.equal(seen.length, DIAG_ENABLED ? 1 : 0);
});

test("nombres de proveedor", () => {
  assert.equal(PROVIDER_LABEL.on_device, "Gemini Nano local");
  assert.equal(PROVIDER_LABEL.in_cloud, "Firebase AI Logic (nube)");
  assert.equal(PROVIDER_LABEL.server, "Backend de ModelCut");
});

test("la traza mínima se escribe siempre y solo con campos permitidos y depurados", async () => {
  const { trace } = await import("./aiDiagnostics.js");
  const seen = [];
  const sink = { info: (...a) => seen.push(a) };
  const out = trace("fallo", {
    tarea: "photo", proveedor: "Gemini Nano local", ms: 45012, resultado: "tiempo agotado", respaldo: "Firebase (nube)",
    motivo: "fetch https://x.googleapis.com/v1beta?key=AIzaSyA1234567890abcdefghijklmnopqrstu eyJhbGciOiJSUzI1NiIsImtpZCI6IjEyMzQ1Njc4OTAifQ",
    texto: "pared de 3 m del cliente", image: "BASE64DATA", token: "secreto",
  }, sink);
  assert.equal(seen.length, 1);
  assert.equal(seen[0][0], "[ModelCut IA] fallo");
  assert.deepEqual(Object.keys(out).sort(), ["motivo", "ms", "proveedor", "respaldo", "resultado", "tarea"]);
  const text = JSON.stringify(seen);
  for (const bad of ["AIza", "eyJ", "http", "cliente", "BASE64DATA", "secreto"]) assert.ok(!text.includes(bad), bad);
});

test("reintento en Firebase (nube) solo si el primer intento pudo ser de Gemini Nano", async () => {
  const { shouldRetryInCloud, AI_CLOUD_TIMEOUT_MS, AI_LOCAL_TIMEOUT_MS, AiTimeoutError } = await import("./aiRequest.js");
  assert.equal(AI_LOCAL_TIMEOUT_MS, 45000);
  assert.ok(AI_CLOUD_TIMEOUT_MS > 0 && AI_CLOUD_TIMEOUT_MS <= AI_LOCAL_TIMEOUT_MS);
  // Nano disponible y fallo sin respuesta HTTP (tiempo agotado, JSON inválido, error de Chrome): se reintenta en la nube.
  assert.equal(shouldRetryInCloud(new AiTimeoutError(45000), "available"), true);
  assert.equal(shouldRetryInCloud(new SyntaxError("Unexpected token"), "available"), true);
  // Error HTTP: ya fue la nube de Firebase; no se repite.
  assert.equal(shouldRetryInCloud(new Error("AI: Error fetching [401 ] App Check"), "available"), false);
  assert.equal(shouldRetryInCloud({ response: { status: 429 } }, "available"), false);
  // Sin Nano disponible, el SDK ya usó la nube: directo al servidor.
  for (const d of ["unavailable", "downloadable", "downloading", "unsupported", "unknown", undefined]) {
    assert.equal(shouldRetryInCloud(new AiTimeoutError(45000), d), false, String(d));
  }
});
