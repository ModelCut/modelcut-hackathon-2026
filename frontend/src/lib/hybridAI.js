// Hybrid AI (Firebase AI Logic): Gemini Nano on-device when available, Gemini cloud fallback.
// Falls back to the ModelCut backend (multi-provider layer) when Firebase is not configured or fails.
import { initializeApp } from "firebase/app";
import { initializeAppCheck, ReCaptchaEnterpriseProvider } from "firebase/app-check";
import { getAI, getGenerativeModel, GoogleAIBackend, InferenceMode, InferenceSource } from "firebase/ai";
import { api } from "./api";
import { appCheckDebugAllowed } from "./apiBase";
import { SCHEMAS, toChromeSchema } from "./aiSchemas";
import { DIAG_ENABLED, PROVIDER_LABEL, diag, httpStatus, safeReason, trace } from "./aiDiagnostics";
import { getLang, t } from "./i18n";
import { buildPrompt } from "./aiPrompts";
import { reconcileSpace } from "./measureParse";
import { AI_CLOUD_TIMEOUT_MS, AI_LOCAL_TIMEOUT_MS, shouldRetryInCloud, withTimeout } from "./aiRequest";
import { validDrawerPosition } from "./drawerPosition";

const env = process.env;
const firebaseConfig = {
  apiKey: env.REACT_APP_FIREBASE_API_KEY, authDomain: env.REACT_APP_FIREBASE_AUTH_DOMAIN, projectId: env.REACT_APP_FIREBASE_PROJECT_ID,
  storageBucket: env.REACT_APP_FIREBASE_STORAGE_BUCKET, messagingSenderId: env.REACT_APP_FIREBASE_MESSAGING_SENDER_ID,
  appId: env.REACT_APP_FIREBASE_APP_ID, measurementId: env.REACT_APP_FIREBASE_MEASUREMENT_ID,
};
// DEV-029b: el modo depuración de App Check solo vale en la propia máquina (lib/apiBase.js). Publicado se ignora aunque la
// compilación lo traiga activado, para que nadie use Firebase AI Logic sin una verificación real (reCAPTCHA Enterprise).
const DEBUG = appCheckDebugAllowed(env.REACT_APP_APPCHECK_DEBUG, typeof window !== "undefined" ? window.location.hostname : "");
const SITE_KEY = env.REACT_APP_RECAPTCHA_ENTERPRISE_SITE_KEY;
const CLOUD_MODEL = env.REACT_APP_FIREBASE_CLOUD_MODEL;
export const hybridConfigured = Boolean(firebaseConfig.apiKey && firebaseConfig.appId && CLOUD_MODEL && (DEBUG || SITE_KEY));

// ---------- status store (driven only by real SDK signals) ----------
let status = { state: "idle", progress: null, device: "unknown" };
const subs = new Set();
const setStatus = (patch) => { status = { ...status, ...patch }; subs.forEach((f) => f(status)); };
export const subscribe = (f) => { subs.add(f); f(status); return () => subs.delete(f); };

export async function checkDevice() {
  if (!window.LanguageModel?.availability) { setStatus({ device: "unsupported" }); return "unsupported"; }
  try { const a = await window.LanguageModel.availability(); setStatus({ device: a }); return a; } catch (e) { setStatus({ device: "unsupported" }); return "unsupported"; }
}

// ---------- Firebase init ----------
let ai = null;
const models = {};
function init() {
  if (ai) return ai;
  const app = initializeApp(firebaseConfig, "modelcut-ai");
  if (DEBUG) self.FIREBASE_APPCHECK_DEBUG_TOKEN = true; // eslint-disable-line no-restricted-globals
  initializeAppCheck(app, { provider: new ReCaptchaEnterpriseProvider(SITE_KEY || "debug-only"), isTokenAutoRefreshEnabled: true });
  ai = getAI(app, { backend: new GoogleAIBackend() });
  return ai;
}

function model(task) {
  if (models[task]) return models[task];
  const schema = SCHEMAS[task];
  models[task] = getGenerativeModel(init(), {
    mode: InferenceMode.PREFER_ON_DEVICE,
    // Nube: el Schema del SDK, igual que antes.
    inCloudParams: { model: CLOUD_MODEL, generationConfig: { responseMimeType: "application/json", responseSchema: schema } },
    // Gemini Nano: JSON Schema estándar (el SDK pasa promptOptions a Chrome sin convertir el Schema).
    onDeviceParams: { promptOptions: { responseConstraint: toChromeSchema(schema) } },
  });
  models[task]._init = false;
  return models[task];
}

// Solo nube de Firebase: reintento cuando Gemini Nano falla o se agota (con PREFER_ON_DEVICE el SDK no pasa a la nube
// si el modelo local estaba disponible). Mismo modelo y mismo esquema que la parte de nube de model(task).
const cloudModels = {};
function cloudModel(task) {
  if (cloudModels[task]) return cloudModels[task];
  cloudModels[task] = getGenerativeModel(init(), {
    mode: InferenceMode.ONLY_IN_CLOUD,
    inCloudParams: { model: CLOUD_MODEL, generationConfig: { responseMimeType: "application/json", responseSchema: SCHEMAS[task] } },
  });
  return cloudModels[task];
}

// Instrucciones para el modelo: aiPrompts.js (iguales en ES y EN salvo la frase de idioma de la respuesta).

// ---------- validation before anything reaches the design ----------
const num = (v) => (typeof v === "number" && Number.isFinite(v) && v > 0 && v < 20000 ? Math.round(v) : undefined);
const strs = (a) => (Array.isArray(a) ? a.filter((x) => typeof x === "string" && x.trim()).slice(0, 12) : []);
export function validate(task, d, allowed = []) {
  if (!d || typeof d !== "object") throw new Error(t("Respuesta de IA sin estructura válida"));
  if (task === "space") {
    return { width: num(d.width) ?? null, height: num(d.height) ?? null, depth: num(d.depth) ?? null,
      obstacles: (Array.isArray(d.obstacles) ? d.obstacles : []).filter((o) => o && typeof o === "object").slice(0, 20)
        .map((o) => ({ type: ["columna", "viga", "ventana", "puerta", "toma", "agua", "desague"].includes(o.type) ? o.type : "otro", label: String(o.label || ""), x: num(o.x) ?? (o.x === 0 ? 0 : null), width: num(o.width) ?? null, y: num(o.y) ?? (o.y === 0 ? 0 : null), height: num(o.height) ?? null })),
      irregularities: strs(d.irregularities), missing_info: strs(d.missing_info), questions: strs(d.questions) };
  }
  if (task === "interpret") {
    const mods = (Array.isArray(d.modules) ? d.modules : []).filter((m) => m && allowed.includes(m.template)).slice(0, 20)
      .map((m) => ({ template: m.template, name: String(m.name || m.template), width: num(m.width) ?? null, reason: String(m.reason || ""),
        ...(validDrawerPosition(m.drawer_position) ? { drawer_position: m.drawer_position } : {}) }));
    const dropped = (d.modules?.length || 0) - mods.length;
    return { summary: String(d.summary || ""), needs: strs(d.needs), modules: mods, missing_info: [...strs(d.missing_info), ...(dropped > 0 ? [t("{n} módulo(s) descartado(s): plantilla no válida", { n: dropped })] : [])], questions: strs(d.questions) };
  }
  return { description: String(d.description || ""), features: strs(d.features), possible_issues: strs(d.possible_issues), questions: strs(d.questions) };
}

// Respaldo en el servidor: mismo idioma que la interfaz (routes/ai.py, parámetro `lang`).
const SERVER = {
  space: (p) => api.post("/ai/parse-space", { text: p.text, lang: getLang() }),
  interpret: (p) => api.post("/ai/interpret", { text: p.text, category: p.category, lang: getLang() }),
  photo: (p) => api.post("/ai/analyze-photo", { file_id: p.file_id, note: p.note, lang: getLang() }),
};

// Métricas por proveedor (sin contenido): origen, resultado y tiempo de respuesta en ms.
const log = (task, source, ok, error, ms) => api.post("/ai/hybrid-log", { task, source, ok, model: source === "on_device" ? "gemini-nano" : CLOUD_MODEL, error, ms }).catch(() => {});

// Espacio: las medidas de la IA se comprueban contra las medidas con unidad del texto (measureParse.reconcileSpace)
// antes de validar; el resultado lleva `checks` (corregidas y sin comprobar) para mostrarlo al carpintero.
function finish(task, raw, payload, allowed) {
  if (task !== "space") return validate(task, raw, allowed);
  const rec = reconcileSpace(raw && typeof raw === "object" ? raw : {}, payload?.text);
  return { ...validate(task, rec, allowed), checks: rec.checks };
}

// Solo en desarrollo: estado del modelo local tal como lo ve el SDK (adaptador creado y disponibilidad con las mismas
// opciones que usa al decidir). availability() no es una solicitud de IA. No se registra ningún contenido.
async function localState(m, task, payload) {
  const st = { languageModel: typeof window !== "undefined" && !!window.LanguageModel, adapter: !!m?.chromeAdapter, availability: null };
  try {
    const a = m?.chromeAdapter;
    if (a?.languageModelProvider?.availability) st.availability = await a.languageModelProvider.availability(a.onDeviceParams?.createOptions);
  } catch (e) { st.availability = `error: ${safeReason(e)}`; }
  const mime = task === "photo" ? payload?.image?.mimeType : null;
  // Diagnóstico de consola solo en desarrollo (aiDiagnostics.js): no es interfaz, no se traduce.
  st.reasonIfCloud = !st.languageModel ? "Chrome no expone LanguageModel en esta página" // i18n-ignore: consola de desarrollo
    // i18n-ignore: consola de desarrollo
    : !st.adapter ? "el modelo de Firebase se creó cuando LanguageModel no existía: recarga la página"
    // i18n-ignore: consola de desarrollo
    : st.availability !== "available" ? `disponibilidad local = ${st.availability}`
    // i18n-ignore: consola de desarrollo
    : mime && !["image/jpeg", "image/png"].includes(mime) ? `imagen ${mime}: el modelo local solo admite JPEG y PNG`
    : null;
  return st;
}

// Must be called from a user interaction (click) so Chrome allows the on-device model download.
// Un intento con un modelo de Firebase: tiempo máximo, validación y registro. La respuesta tardía de un intento agotado
// se descarta (withTimeout); nada se aplica al proyecto sin la acción «Aplicar» del carpintero.
async function attempt(task, m, parts, payload, allowed, ms) {
  const t0 = Date.now();
  const res = await withTimeout(m.generateContent(parts), ms);
  const source = res.response.inferenceSource;
  const data = finish(task, JSON.parse(res.response.text()), payload, allowed);
  setStatus({ state: source === InferenceSource.ON_DEVICE ? "local" : "cloud", lastSource: source });
  log(task, source, true, undefined, Date.now() - t0);
  trace("respuesta", { tarea: task, proveedor: PROVIDER_LABEL[source] || source, ms: Date.now() - t0, resultado: "ok" });
  return { data, source };
}

// Registro de un intento fallido (métrica del servidor y traza): solo el tipo y un motivo depurado.
function failed(task, e, ms, next) {
  const timedOut = e?.code === "ai_timeout";
  log(task, timedOut ? "firebase_timeout" : "firebase_error", false, safeReason(e), ms);
  // i18n-ignore: traza de consola, no es interfaz
  trace("fallo", { tarea: task, ms, resultado: timedOut ? "tiempo agotado" : "error", respaldo: next, motivo: `${httpStatus(e) || ""} ${safeReason(e)}`.trim() });
}

// Must be called from a user interaction (click) so Chrome allows the on-device model download.
// Orden: Gemini Nano (si está disponible) → Firebase en la nube → servidor de ModelCut.
export async function runHybrid(task, payload, allowed) {
  const t0 = Date.now();
  if (hybridConfigured) {
    if (navigator.onLine) await api.get("/ai/hybrid-quota"); // plan quota applies to the hybrid path too (429 -> manual)
    const device = status.device === "unknown" ? await checkDevice() : status.device;
    const parts = [buildPrompt(task, payload, getLang())];
    if (task === "photo" && payload.image) parts.push({ inlineData: { data: payload.image.data, mimeType: payload.image.mimeType } });
    try {
      const m = model(task);
      if (!m._init) {
        m._init = true;
        m.initializeDeviceModel?.((v) => setStatus({ state: v < 1 ? "downloading" : status.state, progress: v }));
      }
      if (DIAG_ENABLED) diag("inicio", { task, ...(await localState(m, task, payload)) });
      return await attempt(task, m, parts, payload, allowed, AI_LOCAL_TIMEOUT_MS);
    } catch (e) {
      const retry = shouldRetryInCloud(e, device);
      failed(task, e, Date.now() - t0, retry ? "Firebase (nube)" : "servidor");
      if (retry && navigator.onLine) {
        const t1 = Date.now();
        try {
          return await attempt(task, cloudModel(task), parts, payload, allowed, AI_CLOUD_TIMEOUT_MS);
        } catch (e2) {
          failed(task, e2, Date.now() - t1, "servidor");
        }
      }
      if (!navigator.onLine) { setStatus({ state: "unavailable" }); throw new Error(t("IA no disponible sin conexión en este dispositivo. Continúa manualmente.")); }
    }
  } else {
    // i18n-ignore: traza de consola, no es interfaz
    trace("Firebase no configurado", { tarea: task, respaldo: "servidor" });
  }
  const ts = Date.now();
  try {
    const { data } = await SERVER[task](payload);
    setStatus({ state: "cloud", lastSource: "server" });
    trace("respuesta", { tarea: task, proveedor: PROVIDER_LABEL.server, ms: Date.now() - ts, resultado: "ok" });
    return { data: finish(task, data, payload, allowed), source: "server" };
  } catch (e) {
    setStatus({ state: "unavailable" });
    trace("fallo", { tarea: task, proveedor: PROVIDER_LABEL.server, ms: Date.now() - ts, resultado: "error", motivo: `${httpStatus(e) || ""} ${safeReason(e)}`.trim() });
    throw e;
  }
}

export const fileToPart = (file) => new Promise((resolve) => {
  const r = new FileReader();
  r.onloadend = () => resolve({ data: String(r.result).split(",")[1], mimeType: file.type });
  r.readAsDataURL(file);
});
