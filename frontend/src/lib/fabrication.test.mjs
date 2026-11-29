// DEV-028d: presentación de la aptitud para fabricar, la aprobación manual y el origen de las órdenes (lib/fabrication.js).
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { setLang } from "./i18n.js";
import { APPROVAL_CHANNELS, approvedByCarpenter, canApproveManually, channelLabel, fabricationErrorDetail, fabricationOf, orderFor,
  issueParts, issueText, issueWhere, moOriginText, moPrintHtml, moSource, notFabricable } from "./fabrication.js";

const inEnglish = (fn) => { setLang("en", { persist: false }); try { return fn(); } finally { setLang("es", { persist: false }); } };
const ISSUE = { code: "shelves_no_space", space_name: "Espacio 2", module_name: "Mueble bajo con puertas", parts: ["Estante", "Frente cajón 2"],
  msg: "Medidas sin confirmar en obra en «Cocina»." };

test("aptitud: solo se avisa si se conoce y no es apta (cotizaciones anteriores, sin aviso)", () => {
  assert.equal(notFabricable(null), false);
  assert.equal(notFabricable({ ok: true, issues: [] }), false);
  assert.equal(notFabricable({ ok: false, issues: [] }), true);
  assert.equal(fabricationOf({ fabrication: { ok: false, issues: [{ code: "collision" }] } }).ok, false);
  assert.equal(fabricationOf({ fabricable: false }), null);
});

test("medidas sin confirmar: ya no hacen no apta una revisión guardada antes del cambio", () => {
  const old = { fabrication: { ok: false, issues: [{ code: "measurements_unconfirmed", msg: "x" }] } };
  assert.deepEqual(fabricationOf(old), { ok: true, issues: [], design_fingerprint: null });
  assert.equal(fabricationOf({ fabrication: { ok: true, issues: [], design_fingerprint: "fp" } }).design_fingerprint, "fp");
  assert.equal(notFabricable(fabricationOf(old)), false);
  const mixed = { fabrication: { ok: false, issues: [{ code: "measurements_unconfirmed" }, { code: "cut_decimal" }] } };
  assert.deepEqual(fabricationOf(mixed).issues.map((i) => i.code), ["cut_decimal"]);
});

test("orden de fabricación: origen, documento imprimible escapado y traducido", () => {
  assert.equal(moOriginText({ source: "direct" }), "Fabricación directa, sin cotización");
  assert.equal(moOriginText({ quote_number: "COT-1", revision: 2 }), "Desde la cotización aprobada COT-1 R2");
  assert.equal(inEnglish(() => moOriginText({ source: "direct", design_quote: { number: "COT-1", revision: 1 } })),
    "Direct manufacturing, without commercial approval (design of COT-1 R1)");
  const mo = { source: "direct", project_name: "<b>Ana</b>", project_version: 3, parts_count: 2, boards: 1,
    parts: [{ id: "p1", module_name: "Mueble bajo con puertas", name: "Lateral", qty: 2, length: 720, width: 560, cut_length: 720, cut_width: 560,
      thickness: 18, material_id: "m1", grain: "length", edges: { L1: 1, W2: 1 } }],
    names: { materials: { m1: { name: "Melamina Blanco 18 mm" } }, edgebands: {} }, stages: [{ name: "Corte", done: true }] };
  const es = moPrintHtml(mo);
  assert.ok(es.includes("&lt;b&gt;Ana&lt;/b&gt;") && !es.includes("<b>Ana</b>"));
  assert.ok(es.includes("Lateral") && es.includes("720 × 560") && es.includes("☑ Corte") && es.includes("L1 A2"));
  const en = inEnglish(() => moPrintHtml(mo, { lang: "en" }));
  assert.ok(en.includes("Side panel") && en.includes("Base cabinet with doors") && en.includes("White melamine 18 mm") && en.includes("☑ Cutting"));
  assert.ok(en.includes("Manufacturing order") && en.includes("L1 W2") && en.includes('lang="en"'));
});

test("motivo: espacio, módulo y piezas en el idioma activo; nombres propios intactos", () => {
  assert.equal(issueWhere(ISSUE), "Espacio 2 › Mueble bajo con puertas");
  assert.equal(inEnglish(() => issueWhere(ISSUE)), "Space 2 › Base cabinet with doors");
  assert.equal(issueWhere({ space_name: "Cocina de Ana", module_name: "Mi torre" }), "Cocina de Ana › Mi torre");
  assert.equal(issueWhere({}), "");
  assert.deepEqual(inEnglish(() => issueParts(ISSUE)), ["Shelf", "Drawer front 2"]);
  assert.equal(inEnglish(() => issueText(ISSUE)), "Measurements not confirmed on site in “Cocina”.");
  assert.equal(issueText(ISSUE), ISSUE.msg);
});

test("aprobación manual: canales, revisión congelada y origen distinto del portal", () => {
  assert.deepEqual(APPROVAL_CHANNELS.map(([k]) => k), ["whatsapp", "telefono", "correo", "presencial", "otro"]);
  assert.deepEqual(inEnglish(() => APPROVAL_CHANNELS.map(([k]) => channelLabel(k))), ["WhatsApp", "Phone", "Email", "In person", "Other"]);
  for (const s of ["draft", "shared", "sent", "viewed", "changes_requested"]) assert.ok(canApproveManually({ status: s }), s);
  for (const s of ["approved", "rejected", "superseded"]) assert.ok(!canApproveManually({ status: s }), s);
  assert.ok(approvedByCarpenter({ response: { source: "carpenter" } }));
  assert.ok(!approvedByCarpenter({ response: { name: "Ana" } }));
});

test("órdenes: origen (las anteriores vienen de una cotización) y una por diseño en los dos recorridos", () => {
  assert.equal(moSource({}), "quote");
  assert.equal(moSource({ source: "direct" }), "direct");
  const mos = [{ source: "direct", project_version: 10, design_fingerprint: "fpA" }, { quote_id: "q1", project_version: 14, design_fingerprint: "fpB" }, { quote_id: "q0" }];
  assert.equal(orderFor(mos, "fpA"), mos[0]);
  assert.equal(orderFor(mos, "fpB"), mos[1]); // la de una cotización también cuenta para la fabricación directa
  assert.equal(orderFor(mos, "fpC"), null); // otro diseño técnico: se puede fabricar
  assert.equal(orderFor(mos, null), null); // sin huella no se compara por versión
  assert.equal(orderFor(mos, null, "q0"), mos[2]); // cotización anterior sin huella
});

test("error del servidor: solo el aviso de fabricación abre su diálogo", () => {
  const err = (detail, status = 409) => ({ response: { status, data: { detail } } });
  assert.equal(fabricationErrorDetail(err({ code: "fabrication_confirmation_required", issues: [] })).code, "fabrication_confirmation_required");
  assert.equal(fabricationErrorDetail(err({ code: "price_blocked" })), null);
  assert.equal(fabricationErrorDetail(err("texto")), null);
  assert.equal(fabricationErrorDetail(err({ code: "fabrication_confirmation_required" }, 400)), null);
});

test("navegación: «Volver a Cotización» lleva a la etapa 5 del editor; «Abrir diseño» se conserva", () => {
  const src = readFileSync(new URL("../pages/QuoteView.jsx", import.meta.url), "utf8");
  assert.match(src, /quote-back-btn/);
  assert.match(src, /\?tab=quotes`\)\} data-testid="quote-back-btn"/);
  assert.match(src, /data-testid="quote-open-project"/);
});
