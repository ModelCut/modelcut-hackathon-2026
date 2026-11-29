import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { BASELINE_FILE, isProse, scanAll, scanSource } from "./i18n/coverage.mjs";

// ---------------------------------------------------------------- reglas del detector (DEV-028b)
const rules = (code) => scanSource(code, "x.jsx").map((f) => `${f.rule}:${f.text}`);

test("detecta texto JSX, atributos visibles, toasts y errores sin t()", () => {
  assert.deepEqual(rules(`const A = () => <p>Guardar cambios</p>;`), ["jsx-text:Guardar cambios"]);
  assert.deepEqual(rules(`const A = () => <input placeholder="Buscar proyecto" />;`), ['attr:placeholder="Buscar proyecto"']);
  assert.deepEqual(rules(`toast.success("Guardado");`), ["direct:Guardado"]);
  assert.deepEqual(rules(`if (x) throw new Error("Respuesta no válida");`), ["direct:Respuesta no válida"]);
  assert.deepEqual(rules(`const A = ({ on }) => <b>{on ? "Abrir puertas" : "Cerrar puertas"}</b>;`), ["direct:Abrir puertas", "direct:Cerrar puertas"]);
  assert.deepEqual(rules("const A = ({ n }) => <b>{`${n} piezas iguales`}</b>;"), ["direct:{x} piezas iguales"]);
});

test("acepta lo que ya pasa por t() y lo que no es interfaz", () => {
  assert.deepEqual(rules(`const A = () => <p>{t("Guardar cambios")}</p>;`), []);
  assert.deepEqual(rules(`const A = () => <input placeholder={t("Buscar proyecto")} className="h-10 bg-white pl-9" data-testid="works-search" />;`), []);
  assert.deepEqual(rules(`const A = () => <p className={\`rounded-full px-3 \${x ? "bg-white" : ""}\`}>{t("Hola")}</p>;`), []);
  assert.deepEqual(rules(`if (e.key === "Enter") go(); api.get("/projects?q=a b"); X.displayName = "Mi Componente";`), []);
  assert.deepEqual(rules(`const A = () => <p>ModelCut · 3D · mm</p>;`), []);
  // Listas de etiquetas: basta con que existan en el diccionario inglés (se traducen con t(variable)).
  assert.deepEqual(rules(`const S = [["lista", "Lista"], ["embudo", "Embudo"]];`), []);
  assert.deepEqual(rules(`const S = [["x", "Texto todavía sin traducción alguna"]];`), ["dict:Texto todavía sin traducción alguna"]);
});

test("excepción justificada con i18n-ignore", () => {
  assert.deepEqual(rules(`// i18n-ignore: error de programación\nthrow new Error("Uso incorrecto del componente");`), []);
  assert.deepEqual(rules(`// i18n-ignore\nthrow new Error("Uso incorrecto del componente");`), ["direct:Uso incorrecto del componente"]); // sin motivo no vale
});

test("isProse: prosa y etiquetas sí; clases, rutas e identificadores no", () => {
  for (const s of ["Guardar", "Sin teléfono", "o con correo", "¿Para quién es?"]) assert.ok(isProse(s), s);
  for (const s of ["flex items-center gap-1", "text-[#92400E] ring-amber-200", "cotizacion_enviada", "/api/projects", "https://wa.me/57", "mm", "3D", "borrador"]) {
    assert.ok(!isProse(s), s);
  }
});

// ---------------------------------------------------------------- cobertura real de la aplicación
const BASE = JSON.parse(readFileSync(BASELINE_FILE, "utf8"));
const REPORT = scanAll();

test("ningún archivo tiene más textos sin traducir que en la referencia (solo puede bajar)", (t) => {
  const over = [];
  for (const [file, n] of Object.entries(REPORT.byFile)) {
    const max = BASE.files[file] ?? 0;
    if (n > max) over.push(`${file}: ${n} > ${max}\n${REPORT.findings.filter((f) => f.file === file).map((f) => `  ${f.line} [${f.rule}] ${f.text}`).join("\n")}`);
  }
  t.diagnostic(`Textos de interfaz pendientes: ${REPORT.findings.length} en ${Object.keys(REPORT.byFile).length} archivos (referencia ${BASE.total}).`);
  assert.deepEqual(over, [], `Textos nuevos sin traducir:\n${over.join("\n")}`);
});

test("DEV-028d: ningún texto de interfaz pendiente en toda la aplicación", () => {
  assert.equal(BASE.total, 0);
  assert.deepEqual(BASE.files, {});
  assert.equal(REPORT.findings.length, 0, REPORT.findings.map((x) => `${x.file}:${x.line} [${x.rule}] ${x.text}`).join("\n"));
});

test("pantallas de DEV-028a, 28b, 28c y 28d: sin textos pendientes", () => {
  const DONE = [
    // DEV-028d: despiece, plano de corte, costes, cotización y fabricación
    "pages/QuoteView.jsx", "pages/editor/PartsPanel.jsx", "pages/editor/CostsPanel.jsx", "pages/editor/QuotesPanel.jsx", "components/CutPlan.jsx",
    "lib/priceCheck.js", "lib/costLines.js", "lib/partMeasures.js",
    // DEV-028c: editor 2D/3D, módulos, IA y dictado
    "pages/Editor.jsx", "pages/editor/ModulePanel.jsx", "pages/editor/SpacePanel.jsx", "pages/editor/AddModule.jsx", "pages/editor/Assistant.jsx",
    "pages/AiStart.jsx", "components/StageNav.jsx", "components/Warnings.jsx", "lib/hybridAI.js", "lib/alignModules.js", "lib/effectiveRules.js",
    "lib/pieceInfo.js", "lib/spaceTypes.js", "lib/moduleDims.js", "lib/aiPrompts.js", "lib/aiRequest.js", "lib/measureParse.js",
    // DEV-028a y 28b
    "App.js", "components/AppShell.jsx", "components/AiSourceBadge.jsx", "components/Elevation2D.jsx", "components/Field.jsx",
    "components/LanguageSwitch.jsx", "components/SharedViewer.jsx", "components/Viewer3D.jsx", "components/VoiceButton.jsx",
    "lib/api.js", "lib/format.js", "lib/portalViewer.js", "lib/cameraViews.js",
    "pages/Admin.jsx", "pages/AuthCallback.jsx", "pages/AuthTokens.jsx", "pages/Catalog.jsx", "pages/ClientDetail.jsx", "pages/Clients.jsx",
    "pages/Home.jsx", "pages/Login.jsx", "pages/NewQuote.jsx", "pages/Onboarding.jsx", "pages/Portal.jsx", "pages/Profile.jsx", "pages/Works.jsx"];
  const ui = REPORT.files.filter((f) => f.startsWith("components/ui/"));
  assert.ok(ui.length > 10, "se analizan los componentes reutilizables (components/ui)");
  for (const f of [...DONE, ...ui]) {
    assert.ok(REPORT.files.includes(f), `no se analizó ${f}`);
    assert.equal(REPORT.byFile[f] ?? 0, 0, `${f}:\n${REPORT.findings.filter((x) => x.file === f).map((x) => `  ${x.line} [${x.rule}] ${x.text}`).join("\n")}`);
  }
});
