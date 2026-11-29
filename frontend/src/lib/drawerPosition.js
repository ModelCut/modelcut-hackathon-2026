/**
 * Posición de los cajones de un módulo (params.drawer_position del motor, autorizado 2026-11-26): "top" o "bottom".
 * Sin valor, el motor usa "top" (cálculo de siempre); los clósets nuevos se crean con "bottom" (servidor,
 * /modules/default). Aquí solo se valida lo que propone la IA antes de aplicarlo: un valor desconocido se ignora.
 */
export const DRAWER_POSITIONS = ["top", "bottom"];
export const validDrawerPosition = (v) => (DRAWER_POSITIONS.includes(v) ? v : null);

/** Módulo con la posición propuesta por la IA, si es válida; si no, el módulo tal cual (posición predeterminada). */
export function withDrawerPosition(module, value) {
  const v = validDrawerPosition(value);
  if (!v || !module) return module;
  return { ...module, params: { ...(module.params || {}), drawer_position: v } };
}

/**
 * Acción `set_param` de la IA (asistente o revisión): drawer_position solo con "top" o "bottom". Devuelve null si
 * la acción no es válida (no se ofrece). Las demás acciones, tal cual.
 */
export function cleanParamAction(a) {
  if (!a || a.param !== "drawer_position") return a;
  return validDrawerPosition(a.value) ? a : null;
}

/* i18n-ignore-start: palabras clave para leer el texto del usuario (no son interfaz) */
const NORMALIZE = {
  top: "top", arriba: "top", superior: "top", alto: "top", up: "top", upper: "top",
  bottom: "bottom", abajo: "bottom", inferior: "bottom", bajo: "bottom", down: "bottom", lower: "bottom",
};
const DRAWER_WORD = /\b(?:gavetas?|caj[oó]n|cajones|cajoneras?|drawers?)\b/gi;
// «mueble superior» / «upper cabinet» son nombres de mueble (de cocina), no una posición de las gavetas.
const TOP_WORD = /\b(?:arriba|(?<!mueble\s)superior(?:es)?|parte\s+(?:de\s+)?arriba|parte\s+alta|zona\s+alta|en\s+lo\s+alto|encima|top|upper(?!\s+cabinet)|up\s+high|above)\b/i;
const BOTTOM_WORD = /\b(?:abajo|(?<!mueble\s)inferior(?:es)?|parte\s+(?:de\s+)?abajo|parte\s+baja|zona\s+baja|debajo|bottom|lower(?!\s+cabinet)|below|down\s+low)\b/i;
// Negación justo antes de la posición: «no arriba», «nunca abajo», «en lugar de arriba», «not at the top», «instead of the bottom».
// Alcance: hasta 5 palabras, sin cruzar una coma («no tengo espacio, gavetas arriba» no niega «arriba»).
const NEGATION = /(?:^|[^\p{L}])(?:no|ni|nunca|jam[aá]s|sin|evita(?:r|ndo)?|en\s+lugar\s+de|en\s+vez\s+de|not|never|avoid(?:ing)?|instead\s+of|rather\s+than|don'?t|do\s+not|without)(?:\s+[^\s,]+){0,5}\s*$/iu;
const MODULES = [
  ["closet", /\b(?:cl[oó]set|closets?|armarios?|roperos?|vestidor(?:es)?|wardrobes?)\b/i],
  ["shoe", /\b(?:zapateros?|shoe\s+(?:rack|cabinet)s?)\b/i],
  ["kitchen", /\b(?:cocina|kitchen|mueble\s+bajo|base\s+cabinets?)\b/i],
  ["bath", /\b(?:baño|bano|lavamanos|bath(?:room)?|vanity)\b/i],
  ["desk", /\b(?:escritorio|desk)\b/i],
  ["tv", /\b(?:mueble\s+de\s+tv|centro\s+de\s+entretenimiento|tv\s+(?:unit|stand)|entertainment\s+(?:center|unit))\b/i],
];
/* i18n-ignore-end */

/** Valor de la IA o del usuario normalizado a "top" | "bottom" ("arriba", "lower"…); desconocido: null. */
export const normalizeDrawerPosition = (v) => (typeof v === "string" ? NORMALIZE[v.trim().toLowerCase()] || null : null);

/** Módulo al que se refiere una mención de gavetas: el más cercano antes de ella en la frase (si no, el primero). */
function moduleFor(clause, at) {
  let best = null;
  for (const [k, re] of MODULES) {
    for (const m of clause.matchAll(new RegExp(re.source, "gi"))) {
      const d = at - m.index;
      const score = d >= 0 ? d : 1000 - d; // preferir los que van antes de «gavetas»
      if (!best || score < best.score) best = { k, score };
    }
  }
  return best ? best.k : null;
}

/** Posición expresada cerca de una mención de gavetas, teniendo en cuenta la negación. */
function positionNear(clause, at, len) {
  const win = clause.slice(Math.max(0, at - 50), at + len + 50);
  const rel = Math.min(at, 50);
  const hits = [];
  for (const [pos, re] of [["top", TOP_WORD], ["bottom", BOTTOM_WORD]]) {
    const g = new RegExp(re.source, "gi");
    for (const m of win.matchAll(g)) {
      const negated = NEGATION.test(win.slice(0, m.index));
      hits.push({ pos: negated ? (pos === "top" ? "bottom" : "top") : pos, dist: Math.abs(m.index - rel), negated });
    }
  }
  hits.sort((a, b) => a.dist - b.dist);
  return hits[0] || null;
}

/**
 * Posición de las gavetas pedida EXPRESAMENTE por el usuario en sus textos (ES o EN, sea cual sea el idioma de la
 * interfaz). Sin IA: se lee frase a frase, con negaciones («no arriba», «not at the top» = abajo).
 * - { position: "top" | "bottom" }: una sola posición para todo → prevalece sobre los valores predeterminados;
 * - { mixed: true, byModule }: posiciones distintas para módulos distintos → no se aplica una posición global;
 * - { ambiguous: true }: posiciones contradictorias sin distinguir módulos → hay que preguntar;
 * - { position: null }: no lo pidió → se conservan los valores predeterminados.
 */
export function drawerIntent(...texts) {
  const text = texts.filter(Boolean).join(". ");
  const mentions = [];
  for (const clause of text.split(/[.;\n!?]+/)) {
    for (const d of clause.matchAll(DRAWER_WORD)) {
      const hit = positionNear(clause, d.index, d[0].length);
      if (!hit) continue;
      const mod = moduleFor(clause, d.index);
      mentions.push({ position: hit.pos, module: mod, negated: hit.negated });
    }
  }
  const positions = [...new Set(mentions.map((m) => m.position))];
  if (positions.length === 0) return { position: null, mentions };
  if (positions.length === 1) return { position: positions[0], mentions };
  const byModule = {};
  let clash = false;
  for (const m of mentions) {
    const k = m.module || "*";
    if (byModule[k] && byModule[k] !== m.position) clash = true;
    byModule[k] = m.position;
  }
  // Posiciones distintas para módulos distintos (sin una posición general que choque): se respetan por módulo.
  if (!clash && !byModule["*"] && Object.keys(byModule).length > 1) return { position: null, mixed: true, byModule, mentions };
  return { position: null, ambiguous: true, mentions };
}

/** Plantillas que traen cajones por defecto (las demás solo si el carpintero se los añade). */
export const DRAWER_TEMPLATES = ["closet", "base_drawers", "floating"];

/**
 * Aplica el requisito explícito del usuario a los módulos de una propuesta (validación antes de mostrarla y al
 * convertirla). Solo módulos con cajones. Devuelve { modules, corrected } (cuántos no lo cumplían).
 */
export function enforceDrawerRequirement(modules = [], position) {
  const v = validDrawerPosition(position);
  if (!v) return { modules, corrected: 0 };
  let corrected = 0;
  const out = modules.map((m) => {
    if (!DRAWER_TEMPLATES.includes(m?.template)) return m;
    if (normalizeDrawerPosition(m.drawer_position) !== v) corrected += 1;
    return { ...m, drawer_position: v };
  });
  return { modules: out, corrected };
}
