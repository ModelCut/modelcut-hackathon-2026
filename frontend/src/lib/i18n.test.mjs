import test from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_LANG, LANGUAGES, STORAGE_KEYS, getLang, getLocale, normalizeLang, readStoredLang, scopeForPath, setLang, subscribeLang, t, tServer } from "./i18n.js";
import { ES } from "./i18n/es.js";
import { EN } from "./i18n/en.js";
import { CATEGORIES, QSTATUS, STATUS, categoryLabel, fmtDate, quoteStatusLabel, statusLabel } from "./format.js";
import { DIM_MODES } from "./pieceInfo.js";
import { CAMERA_VIEWS } from "./cameraViews.js";
import { localizeItemDetail } from "./portalViewer.js";

// Almacenamiento local simulado (en Node no existe localStorage).
const fakeStorage = () => {
  const m = new Map();
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), _m: m };
};
const withStorage = (fn) => {
  const prev = globalThis.localStorage;
  globalThis.localStorage = fakeStorage();
  try { return fn(globalThis.localStorage); } finally {
    setLang("es", { persist: false });
    if (prev === undefined) delete globalThis.localStorage; else globalThis.localStorage = prev;
  }
};
const holes = (s) => [...String(s).matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

test("español predeterminado; idioma desconocido → español", () => {
  assert.equal(DEFAULT_LANG, "es");
  assert.equal(getLang(), "es");
  assert.equal(getLocale(), "es-CO");
  for (const l of [undefined, null, "", "fr", "EN", "constructor", "__proto__"]) assert.equal(normalizeLang(l), "es", String(l));
  assert.equal(normalizeLang("en"), "en");
});

test("t(): claves con nombre, texto español como clave y valores entre llaves", () => {
  assert.equal(t("nav.home"), "Inicio");
  assert.equal(t("nav.home", null, "en"), "Home");
  assert.equal(t("Guardar cliente"), "Guardar cliente");
  assert.equal(t("Guardar cliente", null, "en"), "Save client");
  assert.equal(t("Hola, {name}", { name: "Ana" }), "Hola, Ana");
  assert.equal(t("Hola, {name}", { name: "Ana" }, "en"), "Hi, Ana");
  assert.equal(t("Hola, {name}", {}, "en"), "Hi, {name}"); // sin valor: el hueco queda visible, no se inventa nada
  assert.equal(t("Pared {wall}", { wall: "B" }, "en"), "Wall B");
});

test("sin traducción se conserva el texto original", () => {
  assert.equal(t("Texto que aún no está traducido", null, "en"), "Texto que aún no está traducido");
  assert.equal(t("Cotización de {n}", { n: 3 }, "en"), "Cotización de 3");
  assert.equal(t(""), "");
  assert.equal(t(undefined), undefined);
  assert.equal(tServer("Correo o contraseña incorrectos", "en"), "Incorrect email or password");
  assert.equal(tServer("Mensaje nuevo del servidor", "en"), "Mensaje nuevo del servidor");
  assert.deepEqual(tServer({ code: "x" }, "en"), { code: "x" });
});

test("selector: preferencia por dispositivo, independiente en el portal", () => {
  withStorage((s) => {
    assert.equal(readStoredLang("app"), "es");
    assert.equal(readStoredLang("portal"), "es");
    setLang("en", { scope: "app" });
    assert.equal(getLang(), "en");
    assert.equal(getLocale(), "en-US");
    assert.equal(s.getItem(STORAGE_KEYS.app), "en");
    assert.equal(readStoredLang("portal"), "es"); // el portal no hereda la preferencia de la aplicación
    setLang("es", { scope: "portal" });
    assert.equal(s.getItem(STORAGE_KEYS.portal), "es");
    assert.equal(s.getItem(STORAGE_KEYS.app), "en");
    setLang("fr", { scope: "app" });
    assert.equal(s.getItem(STORAGE_KEYS.app), "es"); // valor no válido: se guarda el predeterminado
    s.setItem(STORAGE_KEYS.app, "zz");
    assert.equal(readStoredLang("app"), "es");
    setLang("en", { persist: false });
    assert.equal(s.getItem(STORAGE_KEYS.app), "zz"); // persist: false no escribe nada
  });
  assert.equal(getLang(), "es");
});

test("los componentes suscritos se enteran del cambio", () => {
  const seen = [];
  const off = subscribeLang((l) => seen.push(l));
  setLang("en", { persist: false });
  setLang("en", { persist: false }); // mismo idioma: sin aviso
  setLang("es", { persist: false });
  off();
  setLang("en", { persist: false });
  setLang("es", { persist: false });
  assert.deepEqual(seen, ["en", "es"]);
});

test("ámbito según la ruta: /p/… es el portal", () => {
  assert.equal(scopeForPath("/p/abc"), "portal");
  assert.equal(scopeForPath("/proyecto/1"), "app");
  assert.equal(scopeForPath(""), "app");
  assert.equal(scopeForPath(undefined), "app");
});

test("diccionarios: inglés con todas las claves con nombre y los mismos huecos {…}", () => {
  for (const k of Object.keys(ES)) assert.ok(typeof EN[k] === "string" && EN[k], `falta en inglés: ${k}`);
  for (const [k, v] of Object.entries(EN)) {
    assert.ok(typeof v === "string" && v.trim(), `vacío: ${k}`);
    const source = ES[k] ?? k;
    assert.deepEqual(holes(v), holes(source), `huecos distintos en «${k}»`);
  }
  for (const [code, l] of Object.entries(LANGUAGES)) assert.ok(l.dict && l.locale && l.short, code);
});

test("estados, categorías, cotas y vistas de cámara: traducidos sin cambiar sus claves internas", () => {
  for (const v of [...Object.values(STATUS), ...Object.values(QSTATUS), ...CATEGORIES.map((c) => c[1]),
    ...DIM_MODES.map((d) => d[1]), ...CAMERA_VIEWS.flatMap((c) => [c[1], c[2]]).filter((x) => x !== "3D")]) {
    assert.ok(EN[v], `sin traducción: ${v}`);
  }
  assert.equal(statusLabel("fabricacion"), "En fabricación");
  assert.equal(quoteStatusLabel("approved"), "Aprobada");
  assert.equal(categoryLabel("cocinas"), "Cocinas");
  setLang("en", { persist: false });
  try {
    assert.equal(statusLabel("fabricacion"), "In production");
    assert.equal(quoteStatusLabel("approved"), "Approved");
    assert.equal(categoryLabel("banos"), "Bathroom cabinets");
    assert.equal(statusLabel("estado_inexistente"), "estado_inexistente");
  } finally { setLang("es", { persist: false }); }
  assert.deepEqual(Object.keys(QSTATUS), ["draft", "shared", "sent", "viewed", "approved", "rejected", "changes_requested", "superseded"]);
});

test("fechas en el idioma de la interfaz", () => {
  const d = "2026-11-24T12:00:00Z";
  const es = fmtDate(d);
  setLang("en", { persist: false });
  let en;
  try { en = fmtDate(d); } finally { setLang("es", { persist: false }); }
  assert.match(en, /Nov/);
  assert.match(en, /2026/);
  assert.notEqual(es, en);
  assert.equal(fmtDate(""), "");
});

test("detalle de la partida: solo cambian las etiquetas, no medidas ni materiales", () => {
  const s = "600 × 870 × 560 mm · Estructura: Melamina blanca · Frentes: Roble";
  assert.equal(localizeItemDetail(s), s);
  assert.equal(localizeItemDetail(s, "en"), "600 × 870 × 560 mm · Carcass: Melamina blanca · Fronts: Roble");
  assert.equal(localizeItemDetail("Otro texto", "en"), "Otro texto");
  assert.equal(localizeItemDetail(null, "en"), null);
});

// ---------------------------------------------------------------- DEV-028b: servidor, datos del sistema y pseudoidioma
import { SERVER_EN } from "./i18n/server.en.js";
import { SYSTEM_TEXTS } from "./i18n/system.js";
import { isSystemText, sysText, decimalSep } from "./i18n.js";

test("mensajes del servidor: frase exacta, patrones y valores traducidos; lo desconocido queda igual", () => {
  assert.equal(tServer("Correo o contraseña incorrectos", "en"), "Incorrect email or password");
  assert.equal(tServer("Correo o contraseña incorrectos", "es"), "Correo o contraseña incorrectos");
  assert.equal(tServer("Has alcanzado el límite de 30 consultas de IA de tu plan este mes. Puedes continuar manualmente.", "en"),
    "You have reached your plan's limit of 30 AI requests this month. You can continue manually.");
  // Varios errores de medidas en un solo mensaje (routes/projects.clean_module_rules): cada frase y su etiqueta.
  assert.equal(tServer("Mueble 1: «Ancho» es obligatorio. Mueble 1: «Separación entre puertas» debe ser un número.", "en"),
    "Mueble 1: “Width” is required. Mueble 1: “Gap between doors” must be a number.");
  assert.equal(tServer("Configuración de la empresa: «Holgura de correderas» no puede ser negativo.", "en"),
    "Company settings: “Slide clearance” cannot be negative.");
  assert.equal(tServer("Etapa: Cliente potencial → Mi etapa propia", "en"), "Stage: Lead → Mi etapa propia");
  assert.equal(tServer("Pago registrado: 1.500.000 (anticipo)", "en"), "Payment recorded: 1.500.000 (deposit)");
  assert.equal(tServer("Cotización COT-0007 R2 enviada por whatsapp (confirmado por el carpintero)", "en"),
    "Quote COT-0007 R2 sent via WhatsApp (confirmed by the carpenter)");
  assert.equal(tServer("El cliente solicitó cambios en la cotización COT-0007 R2: Más alto, por favor", "en"),
    "The client requested changes to quote COT-0007 R2: Más alto, por favor"); // el comentario del cliente no se traduce
  assert.equal(tServer("COT-0007 R2: Aprobada", "en"), "COT-0007 R2: Approved");
  assert.equal(tServer("La cotización puede estar incompleta: confirma antes de compartir la cotización. Herrajes (sin precio)", "en"),
    "The quote may be incomplete: confirm before share the quote. Herrajes (no price)");
  assert.equal(tServer("Un mensaje nuevo que nadie tradujo", "en"), "Un mensaje nuevo que nadie tradujo");
});

test("server.en.js: estructura válida y expresiones que compilan", () => {
  assert.ok(Object.keys(SERVER_EN.exact).length > 50);
  for (const [k, v] of Object.entries(SERVER_EN.exact)) assert.ok(typeof v === "string" && v.trim(), k);
  for (const p of SERVER_EN.patterns) {
    assert.equal(p.length, 3, String(p[0]));
    assert.doesNotThrow(() => new RegExp(p[0], p[1]), p[0]);
    const groups = new RegExp(`${p[0]}|`).exec("").length - 1;
    for (const [, i] of p[2].matchAll(/(?:\$|\{t)(\d)/g)) assert.ok(Number(i) <= groups, `grupo ${i} inexistente en ${p[0]}`);
  }
});

test("datos predeterminados de ModelCut: traducidos solo si no se cambiaron", () => {
  for (const v of Object.values(SYSTEM_TEXTS).flat()) assert.ok(EN[v], `sin traducción: ${v}`);
  assert.ok(isSystemText("Cliente potencial"));
  assert.equal(sysText("Cliente potencial", "en"), "Lead");
  assert.equal(sysText("Melamina Blanco 18 mm", "en"), "White melamine 18 mm");
  assert.equal(sysText("Gratuito", "en"), "Free");
  // Texto propio del carpintero (aunque exista como texto de la interfaz): se respeta.
  assert.equal(sysText("Melamina Blanca Duratex", "en"), "Melamina Blanca Duratex");
  assert.equal(sysText("Guardar", "en"), "Guardar");
  assert.equal(sysText(null, "en"), null);
  assert.equal(sysText("Cliente potencial"), "Cliente potencial"); // español predeterminado
});

test("separador decimal por idioma (solo presentación)", () => {
  assert.equal(decimalSep("es"), ",");
  assert.equal(decimalSep("en"), ".");
});

test("pseudoidioma fuera de desarrollo: no existe ni se puede activar", () => {
  assert.deepEqual(Object.keys(LANGUAGES), ["es", "en"]);
  assert.equal(normalizeLang("xx"), "es");
  assert.equal(t("Guardar cliente", null, "xx"), "Guardar cliente");
  withStorage((s) => {
    assert.equal(setLang("xx", { persist: false }), "es");
    s.setItem(STORAGE_KEYS.app, "xx");
    assert.equal(readStoredLang("app"), "es");
  });
});

test("pseudoidioma y registro de textos sin traducir: solo en desarrollo", async () => {
  const prev = process.env.NODE_ENV;
  process.env.NODE_ENV = "development";
  try {
    const dev = await import("./i18n.js?dev=1");
    assert.equal(dev.I18N_DEV, true);
    // No aparece en el selector (que recorre LANGUAGES) y nunca se guarda en el dispositivo.
    assert.deepEqual(Object.keys(dev.LANGUAGES), ["es", "en"]);
    withStorage((s) => {
      dev.setLang("en", { scope: "app" });
      assert.equal(dev.setPseudo(true), "xx");
      assert.equal(dev.getLang(), "xx");
      assert.equal(s.getItem(dev.STORAGE_KEYS.app), "en");
      dev.setLang("xx", { scope: "app" }); // ni siquiera pidiendo guardarlo
      assert.equal(s.getItem(dev.STORAGE_KEYS.app), "en");
      s.setItem(dev.STORAGE_KEYS.app, "xx");
      assert.equal(dev.readStoredLang("app"), "es"); // un «xx» guardado a mano no se recupera al recargar
      assert.equal(dev.setPseudo(false), "en"); // vuelve al idioma anterior
      dev.setLang("es", { persist: false });
    });
    assert.equal(dev.t("Guardar cliente", null, "xx"), "⟦Save client⟧");
    assert.equal(dev.t("Texto sin traducción de prueba", null, "xx"), "⟦Texto sin traducción de prueba⟧");
    dev.t("Otro texto sin traducción de prueba", null, "en");
    assert.equal(dev.tServer("Sin logo", "xx"), "⟦No logo⟧");
    dev.tServer("Mensaje del servidor sin traducción", "en");
    const missingNow = globalThis.window?.__mcI18nMissing ? globalThis.window.__mcI18nMissing() : null;
    assert.equal(missingNow, null); // en Node no hay window; el registro existe solo en el navegador
  } finally {
    if (prev === undefined) delete process.env.NODE_ENV; else process.env.NODE_ENV = prev;
  }
});

// ---------------------------------------------------------------- DEV-028c: motor, piezas, espacios, IA, dictado, decimales
import { readFileSync } from "node:fs";
import { ENGINE_EN } from "./i18n/engine.en.js";
import { dictationLang, partFunction, partName, spaceName } from "./i18n.js";
import { formatMm, pieceTitle, pieceRows, edgeSummary } from "./pieceInfo.js";
import { alignWithNeighbors, describeChanges } from "./alignModules.js";
import { validateDim } from "./moduleDims.js";
import { effectiveHint, effectiveRule, projectProfile } from "./effectiveRules.js";

const inEnglish = (fn) => { setLang("en", { persist: false }); try { return fn(); } finally { setLang("es", { persist: false }); } };

test("nombres y funciones de piezas del motor: traducidos sin confundir «Fondo» (pieza) con la medida", () => {
  assert.equal(partName("Lateral", "en"), "Side panel");
  assert.equal(partName("Fondo", "en"), "Back panel");
  assert.equal(t("Fondo", null, "en"), "Depth");
  assert.equal(partName("Frente cajón 3", "en"), "Drawer front 3");
  assert.equal(partName("Lateral 2", "en"), "Side panel 2");
  assert.equal(partName("Grupo de veta (3 piezas)", "en"), "Grain group (3 parts)");
  assert.equal(partName("Pieza propia 2", "en"), "Pieza propia 2");
  assert.equal(partName("Lateral", "es"), "Lateral");
  assert.equal(partFunction("Puerta abatible", "en"), "Hinged door");
  assert.equal(partFunction("Función desconocida", "en"), "Función desconocida");
});

test("avisos del motor: traducidos; nombres del usuario, cifras e identificadores sin cambios", () => {
  const cases = [
    ["Colisión entre «Mi alacena» y «Mueble bajo con puertas».", "Collision between “Mi alacena” and “Base cabinet with doors”."],
    ["Mi alacena supera el ancho disponible (2700 > 2400 mm).", "Mi alacena exceeds the available width (2700 > 2400 mm)."],
    ["Mueble bajo con puertas: sin bisagra seleccionada.", "Base cabinet with doors: no hinge selected."],
    ["«Lateral 2» y «Puerta» se superponen (18.0 × 700.0 × 3.5 mm).", "“Side panel 2” and “Door” overlap (18.0 × 700.0 × 3.5 mm)."],
    ["M1: medidas con decimales en Frente cajón 1, Puerta y otras. El centro de corte trabaja en milímetros enteros: corrige estas medidas; mientras tanto no se puede crear la orden de fabricación.",
      "M1: measurements with decimals in Drawer front 1, Door and others. The cutting center works in whole millimeters: fix these measurements; meanwhile the manufacturing order cannot be created."],
    ["M1: falta ancho, alto o no es un número. Escribe la medida del mueble; mientras tanto no se calcula su despiece.",
      "M1: width, height is missing or is not a number. Enter the cabinet measurement; meanwhile its cut list is not calculated."],
    ["Configuración de la empresa: «Separación entre puertas» debe ser un número. Se usa el valor heredado.",
      "Company settings: “Gap between doors” must be a number. The inherited value is used."],
    ["M1 coincide con «ventana». Verifica en obra.", "M1 overlaps “Window”. Check on site."],
    ["Corredera de 450 mm no cabe en profundidad útil 300 mm. Los 450 mm de corredera son el valor predeterminado del motor, no un dato verificado del fabricante: no hay corredera asignada.",
      "A 450 mm slide does not fit in the usable depth of 300 mm. The 450 mm slide length is the engine default, not verified manufacturer data: no slide is assigned."],
  ];
  for (const [es, en] of cases) {
    assert.equal(tServer(es, "en"), en);
    assert.equal(tServer(es, "es"), es);
  }
});

test("engine.en.js: estructura válida y expresiones que compilan", () => {
  for (const group of ["patterns", "part_patterns"]) {
    for (const p of ENGINE_EN[group]) {
      assert.equal(p.length, 3, String(p[0]));
      assert.doesNotThrow(() => new RegExp(p[0], p[1]), p[0]);
      const groups = new RegExp(`${p[0]}|`).exec("").length - 1;
      for (const [, i] of p[2].matchAll(/(?:\$|\{(?:t|s|p|pl|l))(\d)/g)) assert.ok(Number(i) <= groups, `grupo ${i} inexistente en ${p[0]}`);
    }
  }
  for (const [k, v] of [...Object.entries(ENGINE_EN.parts), ...Object.entries(ENGINE_EN.functions)]) assert.ok(v && v !== k, k);
});

test("espacios: nombre predeterminado traducido; nombre propio intacto", () => {
  assert.equal(spaceName("Espacio 2", "en"), "Space 2");
  assert.equal(spaceName("Espacio 2", "es"), "Espacio 2");
  assert.equal(spaceName("Cocina de Ana", "en"), "Cocina de Ana");
  assert.equal(spaceName(undefined, "en"), undefined);
});

test("dictado por voz según el idioma: es-CO y en-US", () => {
  assert.equal(dictationLang("es"), "es-CO");
  assert.equal(dictationLang("en"), "en-US");
  assert.equal(dictationLang("fr"), "es-CO");
});

test("decimales: coma en español y punto en inglés, sin cambiar el valor", () => {
  assert.equal(formatMm(766.1), "766,1");
  assert.equal(formatMm(253.666), "253,67");
  assert.equal(formatMm(600), "600");
  assert.equal(inEnglish(() => formatMm(766.1)), "766.1");
  assert.equal(inEnglish(() => formatMm(0.45, 3)), "0.45");
  assert.equal(formatMm(null), "—");
});

test("tarjeta de pieza, alineación, validación y reglas efectivas en inglés (español igual que antes)", () => {
  const box = { copy: 1, part: { name: "Frente cajón 2", qty: 3, length: 296.5, width: 140, thickness: 18, material_name: "Melamina Blanco 18 mm",
    edges: { L1: 1, L2: 1, W1: 1, W2: 0 }, grain: "length", edge_m: 1.2 } };
  assert.equal(pieceTitle(box), "Frente cajón 2 (2 de 3)");
  assert.equal(edgeSummary(box.part.edges).text, "Largo: 2 lados · ancho: 1 lado");
  inEnglish(() => {
    assert.equal(pieceTitle(box), "Drawer front 2 (2 of 3)");
    const rows = Object.fromEntries(pieceRows(box));
    assert.equal(rows.Largo, "296.5 mm"); // la etiqueta (clave) se traduce al mostrarla; el valor sale ya en inglés
    assert.equal(rows.Material, "White melamine 18 mm");
    assert.equal(rows.Veta, "Lengthwise");
    assert.equal(rows.Cantidad, "3 identical parts");
    assert.equal(edgeSummary(box.part.edges).text, "Length: 2 sides · width: 1 side");
    assert.equal(describeChanges([{ param: "height", from: 900, to: 870.5 }]), "height 900 → 870.5 mm");
    assert.match(alignWithNeighbors([{ id: "a", params: { height: 870, elevation: 0 } }], "a").error, /There is no other base cabinet on wall A/);
    assert.equal(validateDim("", "Ancho").error, "“Width” is required.");
    assert.equal(validateDim("1,5", "Alto").value, 1.5); // coma o punto se aceptan en cualquier idioma
    const e = effectiveRule({ effective_rules: { door_gap: { value: 3, source: "profile" } } }, "door_gap");
    assert.equal(effectiveHint(e), "Effective value · source: calculation profile");
    assert.equal(projectProfile({}).label, "original calculation");
  });
  assert.equal(describeChanges([{ param: "height", from: 900, to: 870.5 }]), "alto 900 → 870,5 mm");
});

test("diccionario inglés sin claves repetidas", () => {
  const src = readFileSync(new URL("./i18n/en.js", import.meta.url), "utf8");
  const keys = [...src.matchAll(/^\s*"((?:[^"\\]|\\.)+)":|, "((?:[^"\\]|\\.)+)":/gm)].map((m) => m[1] ?? m[2]);
  const seen = new Set(), dup = new Set();
  for (const k of keys) (seen.has(k) ? dup : seen).add(k);
  assert.deepEqual([...dup], []);
});
