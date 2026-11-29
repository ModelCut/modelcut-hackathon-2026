/**
 * Internacionalización de ModelCut (DEV-028). Sin dependencias ni React: funciones puras más un pequeño almacén
 * del idioma activo (el hook para React está en lib/useLang.js).
 *
 * Claves:
 * - Claves con nombre («nav.home», «home.quote»…): su texto en español está en i18n/es.js.
 * - El propio texto en español como clave: t("Guardar cliente"). Si un idioma no tiene la traducción, se muestra
 *   el texto original. Así nunca falta un texto y el español sigue siendo la fuente.
 * - Valores entre llaves: t("Hola, {name}", { name }).
 *
 * Añadir un idioma: crear i18n/<código>.js con las mismas claves que en.js y registrarlo en LANGUAGES.
 * Solo se traduce lo que se muestra: identificadores, claves internas, medidas y cálculos no pasan por aquí.
 */
import { ES } from "./i18n/es.js";
import { EN } from "./i18n/en.js";
import { SERVER_EN } from "./i18n/server.en.js";
import { SYSTEM_TEXTS } from "./i18n/system.js";
import { ENGINE_EN } from "./i18n/engine.en.js";

/** Solo en desarrollo: pseudoidioma de comprobación y registro de textos sin traducir (DEV-028b). */
export const I18N_DEV = process.env.NODE_ENV === "development";
/**
 * Pseudoidioma de diagnóstico: marca cada texto que pasa por t() con ⟦…⟧ (un texto sin marca no está traducido).
 * No es un idioma de la interfaz: no aparece en el selector (LANGUAGES) ni se guarda en el dispositivo. Solo existe en
 * desarrollo y se activa desde la consola del navegador: __mcI18nPseudo(true) / __mcI18nPseudo(false).
 * En producción no se reconoce: cualquier intento («xx» guardado, setLang("xx")…) usa el español.
 */
export const PSEUDO = "xx";
const PSEUDO_LANG = I18N_DEV
  ? { label: "Pseudo (diagnóstico)", short: "XX", locale: "en-US", decimal: ".", dict: EN, server: SERVER_EN, engine: ENGINE_EN, pseudo: true }
  : null;

/** Idiomas de la interfaz (los del selector). */
export const LANGUAGES = {
  es: { label: "Español", short: "ES", locale: "es-CO", decimal: ",", dict: ES },
  en: { label: "English", short: "EN", locale: "en-US", decimal: ".", dict: EN, server: SERVER_EN, engine: ENGINE_EN },
};
export const DEFAULT_LANG = "es";
/** Preferencia por dispositivo: una para la aplicación y otra, independiente, para el portal del cliente. */
export const STORAGE_KEYS = { app: "mc:lang", portal: "mc:lang:portal" };

const isPseudo = (l) => PSEUDO_LANG !== null && l === PSEUDO;
export const normalizeLang = (l) => (Object.prototype.hasOwnProperty.call(LANGUAGES, l) || isPseudo(l) ? l : DEFAULT_LANG);
const langDef = (code) => (isPseudo(code) ? PSEUDO_LANG : LANGUAGES[code]);

const storage = () => {
  try { return typeof localStorage !== "undefined" ? localStorage : null; } catch (e) { return null; }
};

/** Idioma guardado en este dispositivo para `scope` ("app" o "portal"); sin preferencia, español. */
export function readStoredLang(scope = "app") {
  try {
    const stored = storage()?.getItem(STORAGE_KEYS[scope] || STORAGE_KEYS.app);
    return Object.prototype.hasOwnProperty.call(LANGUAGES, stored) ? stored : DEFAULT_LANG; // el pseudoidioma nunca se guarda
  } catch (e) { return DEFAULT_LANG; }
}

/** Ámbito según la ruta: el portal del cliente (/p/…) tiene su propia preferencia. */
export const scopeForPath = (path = "") => (String(path).startsWith("/p/") ? "portal" : "app");

let lang = readStoredLang(scopeForPath(typeof window !== "undefined" ? window.location?.pathname : ""));
const subs = new Set();

const applyDocumentLang = (l) => {
  try { if (typeof document !== "undefined") document.documentElement.lang = l; } catch (e) { /* sin DOM */ }
};
applyDocumentLang(lang);

export const getLang = () => lang;
export const getLocale = () => langDef(lang).locale;

/**
 * Cambia el idioma activo. `persist` guarda la elección en el dispositivo para `scope`.
 * Avisa a los componentes suscritos (lib/useLang.js) para que se vuelvan a dibujar.
 */
export function setLang(l, { scope = "app", persist = true } = {}) {
  const next = normalizeLang(l);
  if (persist && !isPseudo(next)) {
    try { storage()?.setItem(STORAGE_KEYS[scope] || STORAGE_KEYS.app, next); } catch (e) { /* almacenamiento no disponible */ }
  }
  if (next !== lang) {
    lang = next;
    applyDocumentLang(lang);
    subs.forEach((f) => f(lang));
  }
  return lang;
}

export function subscribeLang(f) {
  subs.add(f);
  return () => subs.delete(f);
}

const fill = (s, params) => (params ? s.replace(/\{(\w+)\}/g, (m, k) => (params[k] === undefined || params[k] === null ? m : String(params[k]))) : s);

// Solo en desarrollo: claves pedidas en un idioma distinto del español que no tienen traducción.
const missing = new Set();
let beforePseudo = DEFAULT_LANG;
/** Solo desarrollo: activa (true) o desactiva (false) el pseudoidioma sin guardarlo. Devuelve el idioma activo. */
export function setPseudo(on) {
  if (!PSEUDO_LANG) return lang;
  if (on) {
    if (!isPseudo(lang)) beforePseudo = lang;
    return setLang(PSEUDO, { persist: false });
  }
  return setLang(isPseudo(lang) ? beforePseudo : lang, { persist: false });
}
if (I18N_DEV && typeof window !== "undefined") {
  window.__mcI18nMissing = () => [...missing].sort();
  window.__mcI18nPseudo = (on = true) => setPseudo(on);
}
const mark = (s, L) => (L.pseudo ? `⟦${s}⟧` : s);

/** Texto en el idioma activo (o en `l`). Sin traducción: el texto en español; sin él, la propia clave. */
export function t(key, params, l) {
  if (key === null || key === undefined || key === "") return key;
  const code = normalizeLang(l ?? lang);
  const L = langDef(code);
  const k = String(key);
  const found = L.dict[k];
  if (found === undefined && code !== DEFAULT_LANG && I18N_DEV && ES[k] === undefined) missing.add(k);
  return mark(fill(found ?? ES[k] ?? k, params), L);
}

/**
 * Texto que llega del servidor (errores, actividad, notificaciones): frase exacta o patrones de lib/i18n/server.en.js.
 * Lo que no se reconoce se muestra tal cual (en español). Los valores ({t1}…) se traducen si son textos conocidos.
 */
export function tServer(msg, l) {
  if (typeof msg !== "string" || !msg) return msg;
  const code = normalizeLang(l ?? lang);
  const L = langDef(code);
  if (!L.server) return msg;
  if (L.dict[msg] !== undefined) return t(msg, null, code);
  if (L.server.exact[msg] !== undefined) return mark(L.server.exact[msg], L);
  // DEV-028c: también los avisos del motor (lib/i18n/engine.en.js), que llegan en compute.warnings o dentro de un error.
  const out = applyPatterns(msg, [...L.server.patterns, ...(L.engine?.patterns || [])], code);
  if (out === msg && I18N_DEV && code !== DEFAULT_LANG) missing.add(`[servidor] ${msg}`);
  return out === msg ? msg : mark(out, L);
}

const unmark = (s) => String(s).replace(/^⟦|⟧$/g, "");
/** Sustituciones de las plantillas de patrones (ver lib/i18n/engine.en.js). */
function expand(tpl, m, code) {
  const v = (i) => m[Number(i)];
  const list = (i, f) => (v(i) === undefined ? "" : v(i).split(", ").map(f).join(", "));
  return tpl
    .replace(/\{pl(\d)\}/g, (x, i) => list(i, (s) => unmark(partName(s, code))))
    .replace(/\{l(\d)\}/g, (x, i) => list(i, (s) => unmark(t(s, null, code))))
    .replace(/\{p(\d)\}/g, (x, i) => (v(i) === undefined ? "" : unmark(partName(v(i), code))))
    .replace(/\{s(\d)\}/g, (x, i) => (v(i) === undefined ? "" : unmark(sysText(v(i), code))))
    .replace(/\{t(\d)\}/g, (x, i) => (v(i) === undefined ? "" : unmark(t(v(i), null, code))))
    .replace(/\$(\d)/g, (x, i) => (v(i) === undefined ? "" : v(i)));
}
function applyPatterns(msg, patterns, code) {
  let out = msg;
  for (const [re, flags, tpl] of patterns) out = out.replace(new RegExp(re, flags), (...m) => expand(tpl, m, code));
  return out;
}

/**
 * Nombre de una pieza que genera el motor («Lateral», «Frente cajón 2», «Grupo de veta (3 piezas)») en el idioma activo.
 * Un nombre desconocido se muestra tal cual. Las medidas y los identificadores no cambian.
 */
export function partName(name, l) {
  if (typeof name !== "string" || !name) return name;
  const code = normalizeLang(l ?? lang);
  const E = langDef(code).engine;
  if (!E) return name;
  if (E.parts[name] !== undefined) return mark(E.parts[name], langDef(code));
  // Solo el primer patrón que coincida (el de número llama a partName con la base, sin repetirse).
  const out = applyPatterns(name, E.part_patterns.filter(([re]) => new RegExp(re).test(name)).slice(0, 1), code);
  return out === name || unmark(out).startsWith(`${name} `) ? name : mark(unmark(out), langDef(code));
}
/** Función de una pieza del motor («Puerta abatible»…) en el idioma activo; desconocida, tal cual. */
export function partFunction(fn, l) {
  const code = normalizeLang(l ?? lang);
  const E = langDef(code).engine;
  return E?.functions[fn] !== undefined ? mark(E.functions[fn], langDef(code)) : fn;
}

/**
 * Concepto de coste que arma el motor (DEV-028d): «Melamina Blanco 18 mm — 3 tablero(s)», «Bisagra … × 8», servicios
 * («Corte», «Mano de obra») y grupos («Tableros»). Frase exacta del diccionario o el primer patrón de
 * ENGINE_EN.cost_patterns; los nombres del catálogo pasan por sysText (los del carpintero no cambian). Desconocido: tal cual.
 */
export function costLabel(label, l) {
  if (typeof label !== "string" || !label) return label;
  const code = normalizeLang(l ?? lang);
  const L = langDef(code);
  if (L.dict[label] !== undefined) return t(label, null, code);
  const pats = (L.engine?.cost_patterns || []).filter(([re, flags]) => new RegExp(re, flags).test(label)).slice(0, 1);
  if (!pats.length) return label;
  return mark(unmark(applyPatterns(label, pats, code)), L);
}

/** Nombre de un espacio: «Espacio 3» (predeterminado de ModelCut) en el idioma activo; un nombre propio, tal cual. */
export function spaceName(name, l) {
  const m = typeof name === "string" && /^Espacio (\d+)$/.exec(name);
  return m ? t("Espacio {n}", { n: m[1] }, l) : name;
}

const SYSTEM_SET = new Set(Object.values(SYSTEM_TEXTS).flat());
/** ¿Es un texto predeterminado de ModelCut sin cambios? (etapas, medios de pago, planes, catálogo, plantillas…) */
export const isSystemText = (v) => SYSTEM_SET.has(v);
/** Dato que puede ser predeterminado: se traduce solo si conserva el texto original; si el usuario lo cambió, igual. */
export const sysText = (v, l) => (typeof v === "string" && SYSTEM_SET.has(v) ? t(v, null, l) : v);

/** Idioma del dictado por voz (Web Speech API): es-CO en español, en-US en inglés (DEV-028c). */
export const dictationLang = (l) => langDef(normalizeLang(l ?? lang)).locale;

/** Número con el separador decimal del idioma (coma en español, punto en inglés). El valor no cambia. */
export const decimalSep = (l) => langDef(normalizeLang(l ?? lang)).decimal;
