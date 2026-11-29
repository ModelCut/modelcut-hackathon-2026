// «Desde cero con IA»: sesión temporal para volver a las propuestas sin llamar otra vez a la IA ni duplicar proyectos.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { AI_SESSION_KEY, clearAiSession, designKey, designPath, isAiSessionProject, loadAiSession, saveAiSession, selectionAction } from "./aiSession.js";
import { EN } from "./i18n/en.js";

const memory = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };

test("guardar y recuperar todo: medidas, descripción, necesidades, instrucción, propuestas y proyecto", () => {
  const st = memory();
  const data = { space: { width: 3200, height: null, depth: 600, description: "La pared mide 3,20 m" }, auto: ["width"], photos: ["f1"],
    needs: "clóset con gavetas arriba", instr: "A con colores de B", res: { proposals: [{ key: "A" }, { key: "B" }, { key: "C" }] },
    applied: { projectId: "prj1", appliedKey: "k", title: "Propuesta A", proposalKey: "A" } };
  saveAiSession("co1", data, st);
  assert.deepEqual(loadAiSession("co1", st), { ...data, companyId: "co1" });
  assert.ok(isAiSessionProject("co1", "prj1", st));
  assert.ok(!isAiSessionProject("co1", "prj2", st));
  assert.equal(loadAiSession("otra", st), null); // otra empresa (otro usuario en el mismo navegador): nada
  assert.ok(!isAiSessionProject("otra", "prj1", st));
  clearAiSession(st);
  assert.equal(loadAiSession("co1", st), null);
});

test("datos dañados o sin almacenamiento: sin sesión, sin errores", () => {
  const st = memory();
  st.setItem(AI_SESSION_KEY, "{no es json");
  assert.equal(loadAiSession("co1", st), null);
  assert.equal(loadAiSession("co1", null), null);
  saveAiSession("co1", {}, null);
  clearAiSession(null);
});

test("huella del diseño: cambian módulos o medidas; no cuentan ids, orden de claves ni datos fuera del diseño", () => {
  const sp = [{ id: "s1", name: "Espacio 1", width: 3200, height: 2400, depth: 600, notes: "x", obstacles: [],
    modules: [{ id: "m1", template: "closet", name: "Clóset", x: 0, wall: "A", params: { width: 1000, drawers: 2, drawer_position: "top" } }] }];
  const same = [{ ...sp[0], id: "otro", notes: "otra nota", modules: [{ ...sp[0].modules[0], id: "m9", params: { drawer_position: "top", drawers: 2, width: 1000 } }] }];
  assert.equal(designKey(sp), designKey(same));
  assert.notEqual(designKey(sp), designKey([{ ...sp[0], modules: [{ ...sp[0].modules[0], params: { width: 1100, drawers: 2, drawer_position: "top" } }] }]));
  assert.notEqual(designKey(sp), designKey([{ ...sp[0], width: 3000 }]));
  assert.notEqual(designKey(sp), designKey([{ ...sp[0], modules: [] }]));
});

test("elegir propuesta: con cambios siempre se pregunta (también la de origen); sin cambios, abrir o sustituir", () => {
  const spaces = [{ width: 3200, height: 2400, depth: 600, modules: [{ template: "closet", params: { width: 1000 } }] }];
  const applied = { projectId: "prj1", appliedKey: designKey(spaces), title: "Propuesta A", proposalKey: "A" };
  const edited = [{ ...spaces[0], modules: [{ template: "closet", params: { width: 1200 } }] }];
  // Sin proyecto asociado o borrado: se crea (nunca se sustituye otro).
  assert.equal(selectionAction(null, null, "A"), "create");
  assert.equal(selectionAction(applied, null, "B"), "create");
  // Sin cambios del carpintero.
  assert.equal(selectionAction(applied, { id: "prj1", spaces }, "A"), "open"); // misma propuesta: se abre tal cual, sin escribir
  assert.equal(selectionAction(applied, { id: "prj1", spaces }, "B"), "replace"); // otra: mismo proyecto
  // Con cambios: nunca se sustituye sin preguntar, tampoco al volver a elegir la propuesta de origen.
  assert.equal(selectionAction(applied, { id: "prj1", spaces: edited }, "B"), "ask");
  assert.equal(selectionAction(applied, { id: "prj1", spaces: edited }, "A"), "ask");
  // Guardar solo la etapa visitada no cuenta como cambio.
  assert.equal(selectionAction(applied, { id: "prj1", spaces, last_step: "costs", version: 9 }, "A"), "open");
});

test("«Volver a mi diseño»: solo la ruta del proyecto asociado, sin datos que escribir", () => {
  assert.equal(designPath({ projectId: "prj1" }), "/proyecto/prj1?tab=space");
  assert.equal(designPath(null), null);
  assert.equal(designPath({}), null);
});

test("pantallas: volver desde el diseño y a mi diseño, sustituir sin duplicar y avisar si hay cambios (ES/EN)", () => {
  const ai = readFileSync(new URL("../pages/AiStart.jsx", import.meta.url), "utf8");
  assert.match(ai, /loadAiSession\(companyId\)/);
  assert.match(ai, /api\.put\(`\/projects\/\$\{project\.id\}`/); // sustituye en el mismo proyecto
  assert.match(ai, /selectionAction\(applied, project, p\.key\)/); // aviso antes de sustituir cambios
  assert.match(ai, /base_version: project\.version/);
  // Volver a mi diseño: solo navega (sin api, sin IA, sin crear ni sustituir).
  const back = ai.match(/const backToDesign = \(\) => \{([^}]*)\};/);
  assert.ok(back, "backToDesign");
  assert.doesNotMatch(back[1], /api\.|replace\(|create\(|generate|refine/);
  assert.match(back[1], /nav\(designPath\(applied\)\)/);
  // Botón visible en la pantalla de propuestas y tres acciones en el diálogo.
  assert.match(ai, /data-testid="ai-back-to-design"/);
  for (const id of ["ai-replace-cancel", "ai-replace-back", "ai-replace-confirm"]) assert.match(ai, new RegExp(`data-testid="${id}"`));
  assert.match(ai, /onClick=\{backToDesign\}[^>]*data-testid="ai-replace-back"/);
  // Propuesta de origen identificada.
  assert.match(ai, /p\.key === applied\.proposalKey/);
  assert.match(ai, /ai-proposal-origin-/);
  // Móvil: botones a todo el ancho en pantallas estrechas.
  assert.match(ai, /w-full sm:w-auto[^>]*data-testid="ai-replace-back"/);
  const ed = readFileSync(new URL("../pages/Editor.jsx", import.meta.url), "utf8");
  assert.match(ed, /back-to-proposals-btn/);
  for (const k of ["Volver a las propuestas", "Volver a mi diseño", "Origen de tu diseño", "Empezar de nuevo", "¿Sustituir el diseño?", "Sustituir diseño", "Diseño sustituido por la propuesta {key}.",
    "Cambiaste el diseño creado con la propuesta {from}. Si la aplicas otra vez, tus cambios se reemplazan por la propuesta original (quedan en el historial de versiones del proyecto)."]) assert.ok(EN[k], k);
});
