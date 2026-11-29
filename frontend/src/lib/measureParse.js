/**
 * Medidas con unidad explícita en un texto dictado o escrito, en español o en inglés (DEV-028c). Función pura y
 * determinista: no usa IA. Sirve para comprobar (y, si hace falta, corregir) las medidas que propone la IA.
 *
 * - Unidades: mm (mm, milímetro/s, millimeter/s, millimetre/s), cm (cm, centímetro/s, centimeter/s, centimetre/s) y
 *   m (m, mt/s, metro/s, meter/s, metre/s).
 * - Decimal con coma o con punto: «3,20 m» = «3.20 m» = 3200 mm. Con ambos separadores, el último es el decimal
 *   («1.234,5 mm»). En milímetros, grupos de tres cifras son miles («3.200 mm» = «3,200 mm» = 3200 mm).
 * - Un número sin unidad no se convierte: es ambiguo y lo decide el carpintero.
 * El motor de fabricación no interviene: esto solo afecta a la propuesta de la IA, que el carpintero aplica o descarta.
 */
/* i18n-ignore-start: expresiones regulares de unidades (no son interfaz) */
const UNIT = [
  ["mm", 1, "mm|mil[ií]metros?|millimet(?:er|re)s?"],
  ["cm", 10, "cm|cent[ií]metros?|centimet(?:er|re)s?"],
  ["m", 1000, "metros?|met(?:er|re)s?|mts?|m"],
];
/* i18n-ignore-end */
const UNIT_RE = UNIT.map(([, , re]) => `(?:${re})`).join("|");
const MEASURE_RE = new RegExp(`(?<![\\d.,])(\\d+(?:[.,]\\d+)*)\\s*(${UNIT_RE})(?![a-zA-ZÀ-ÿ])`, "gi");

const unitOf = (word) => UNIT.find(([, , re]) => new RegExp(`^(?:${re})$`, "i").test(word));

/** Número escrito con coma o punto decimal (ver reglas arriba). null si no se puede leer sin ambigüedad. */
export function parseNumber(raw, unit) {
  const s = String(raw);
  if (unit === "mm" && /^\d{1,3}(?:[.,]\d{3})+$/.test(s)) return Number(s.replace(/[.,]/g, ""));
  const seps = s.match(/[.,]/g) || [];
  if (seps.length === 0) return Number(s);
  if (seps.length === 1) return Number(s.replace(",", "."));
  const last = Math.max(s.lastIndexOf("."), s.lastIndexOf(","));
  const int = s.slice(0, last).replace(/[.,]/g, "");
  const n = Number(`${int}.${s.slice(last + 1)}`);
  return Number.isFinite(n) ? n : null;
}

/** Medidas con unidad del texto: [{ raw, value, unit, mm, index }] en orden de aparición. `mm` redondeado a 0,1 mm. */
export function explicitMeasures(text = "") {
  const out = [];
  for (const m of String(text || "").matchAll(MEASURE_RE)) {
    const u = unitOf(m[2]);
    if (!u) continue;
    const value = parseNumber(m[1], u[0]);
    if (value === null || !Number.isFinite(value)) continue;
    out.push({ raw: m[0], value, unit: u[0], mm: Math.round(value * u[1] * 10) / 10, index: m.index });
  }
  return out;
}

/* i18n-ignore-start: palabras clave para leer el texto del usuario (no son interfaz) */
// Medida del ESPACIO a la que se refiere cada medida con unidad (ES y EN). Antes de la medida («ancho de 3 m», «width
// 3.2 m», «la pared mide 3,20 m») o justo después («3,20 m de ancho», «3.2 m wide»).
const FIELD_BEFORE = [
  ["width", /\b(?:ancho|anchura|largo|longitud|la pared mide|pared de|width|length|wall is|wall measures)\b[^\d]*$/i],
  ["height", /\b(?:alto|altura|height|tall|high)\b[^\d]*$/i],
  ["depth", /\b(?:fondo|profundidad|depth|deep)\b[^\d]*$/i],
];
const FIELD_AFTER = [
  ["width", /^\s*(?:de\s+(?:ancho|anchura|largo)|wide|long|in width|of width)\b/i],
  ["height", /^\s*(?:de\s+(?:alto|altura)|high|tall|in height|of height)\b/i],
  ["depth", /^\s*(?:de\s+(?:fondo|profundidad)|deep|in depth|of depth)\b/i],
];
// Medidas de un obstáculo o de un mueble, no del espacio: «una columna de 25 cm», «a 80 cm de la esquina».
const OBSTACLE = "(?:columna|viga|ventana|puerta|toma|enchufe|tubo|tuber[ií]a|desag[uü]e|hueco|nicho|m[oó]dulo|mueble|caj[oó]n|cajones|gaveta|column|beam|window|door|outlet|pipe|drain|niche|module|cabinet|drawer)s?";
const NOT_SPACE = new RegExp(`\\b${OBSTACLE}\\b[^.;\\n]*$`, "i");
// «a 90 cm wide door»: el obstáculo va justo después de la medida.
const OBSTACLE_AFTER = new RegExp(`^\\s*(?:\\S+\\s+){0,2}${OBSTACLE}\\b`, "i");
const FROM_CORNER = /^\s*(?:de|desde|from)\s+(?:la\s+|the\s+)?(?:esquina|pared|suelo|piso|techo|corner|wall|floor|ceiling)\b/i;
/* i18n-ignore-end */
const CLAUSE_END = /[.;\n]/;
const SPACE_FIELDS = ["width", "height", "depth"];

/**
 * Medidas del espacio (ancho, alto y fondo) escritas en la descripción, con su unidad (conversor de arriba). Solo se
 * asigna una medida a un campo si una palabra clave lo indica en la misma frase; las de obstáculos o muebles y las que
 * no tienen palabra clave no se usan (se devuelven en `unassigned`). Si un campo recibe dos valores distintos, no se
 * rellena: queda en `conflicts`. Nunca se inventa un valor.
 * Devuelve { values: {width, height, depth} (mm o null), sources: {campo: "3,20 m"}, conflicts: [{field, values}], unassigned: [raw] }.
 */
export function spaceFieldsFromText(text = "") {
  const s = String(text || "");
  const found = { width: [], height: [], depth: [] };
  const unassigned = [];
  for (const m of explicitMeasures(s)) {
    const beforeAll = s.slice(Math.max(0, m.index - 60), m.index);
    const cut = Math.max(beforeAll.lastIndexOf("."), beforeAll.lastIndexOf(";"), beforeAll.lastIndexOf("\n"), beforeAll.lastIndexOf(","));
    const before = cut >= 0 ? beforeAll.slice(cut + 1) : beforeAll;
    const afterAll = s.slice(m.index + m.raw.length, m.index + m.raw.length + 30);
    const end = afterAll.search(CLAUSE_END);
    const after = end >= 0 ? afterAll.slice(0, end) : afterAll;
    // Palabra clave del campo más cercana antes de la medida (sin otra cifra en medio: «[^\d]*$»).
    const near = FIELD_BEFORE.map(([f, re]) => [f, re.exec(before)?.index ?? -1]).filter(([, i]) => i >= 0).sort((a, b) => b[1] - a[1])[0];
    const obstacleAt = NOT_SPACE.exec(before)?.index ?? -1;
    const afterField = FIELD_AFTER.find(([, re]) => re.test(after))?.[0];
    let field;
    if (FROM_CORNER.test(after) || OBSTACLE_AFTER.test(after)) field = undefined; // posición o medida de un obstáculo
    else if (afterField) field = obstacleAt >= 0 ? undefined : afterField; // «una ventana de 1,2 m de ancho»: del obstáculo
    else if (near && near[1] > obstacleAt) field = near[0]; // la palabra del campo está más cerca que la del obstáculo
    if (field) found[field].push(m); else unassigned.push(m.raw.trim());
  }
  const values = {}, sources = {}, conflicts = [];
  for (const f of SPACE_FIELDS) {
    const distinct = found[f].filter((m, i, all) => all.findIndex((x) => Math.abs(x.mm - m.mm) <= 0.5) === i);
    if (distinct.length === 1) { values[f] = distinct[0].mm; sources[f] = distinct[0].raw.trim(); }
    else {
      values[f] = null;
      if (distinct.length > 1) conflicts.push({ field: f, values: distinct.map((m) => m.mm) });
    }
  }
  return { values, sources, conflicts, unassigned };
}

/**
 * Une los campos del formulario con las medidas de la descripción, sin sobrescribir nada escrito a mano:
 * - campo vacío (o rellenado antes automáticamente, `auto`) + medida en la descripción → se rellena (`filled`);
 * - campo escrito a mano distinto de la descripción → contradicción, el campo no cambia;
 * - dos medidas distintas para el mismo campo en la descripción → contradicción, el campo no se rellena.
 * Devuelve { space, filled: [campo], auto: [campo], contradictions: [{field, reason, form?, values}] }.
 */
export function mergeSpaceFields(form = {}, extracted, auto = []) {
  const space = { ...form };
  const filled = [], nextAuto = [], contradictions = [];
  for (const c of extracted?.conflicts || []) contradictions.push({ field: c.field, reason: "description", values: c.values });
  for (const f of SPACE_FIELDS) {
    const v = extracted?.values?.[f];
    const cur = form[f];
    const manual = cur !== null && cur !== undefined && cur !== "" && !auto.includes(f);
    if (manual) {
      if (v != null && Math.abs(Number(cur) - v) > 0.5) contradictions.push({ field: f, reason: "form", form: Number(cur), values: [v] });
      continue;
    }
    if (v != null && !contradictions.some((c) => c.field === f)) { space[f] = v; filled.push(f); nextAuto.push(f); }
    else if (auto.includes(f)) space[f] = null; // la medida que se había tomado de la descripción ya no está
  }
  return { space, filled, auto: nextAuto, contradictions };
}

const FIELDS = ["width", "height", "depth"];
const OB_FIELDS = ["x", "width", "y", "height"];
const near = (a, b) => Math.abs(a - b) <= 0.5;

/**
 * Comprueba las medidas de una propuesta de espacio de la IA (ya validada con hybridAI.validate) contra las medidas
 * explícitas del texto:
 * - coincide con una medida del texto → se conserva;
 * - es la misma cifra con un error de unidad (×10, ×100 o ×1000), como 320 en lugar de 3200 → se corrige al valor del
 *   texto y se informa en `checks.corrected`;
 * - no se puede comprobar (sin unidad en el texto o sin relación) → queda en null (no se aplica) y se informa en
 *   `checks.unverified` para que el carpintero la confirme o la escriba.
 * Posiciones en 0 (x o y, «en la esquina», «desde el suelo») son inequívocas y se conservan.
 * Se aplica a la respuesta en bruto, antes de hybridAI.validate (que redondea y filtra): así un 3.2 de la IA para
 * «3,20 m» se compara sin redondear. Lo que no es un número se deja tal cual para que validate lo descarte.
 * Devuelve una copia; no modifica `data`.
 */
export function reconcileSpace(data, text) {
  const known = explicitMeasures(text).map((m) => m.mm);
  const checks = { measures: known, corrected: [], unverified: [] };
  const check = (field, v, allowZero) => {
    if (typeof v !== "number" || !Number.isFinite(v)) return v;
    if (allowZero && v === 0) return 0;
    if (known.some((k) => near(k, v))) return v;
    for (const f of [10, 100, 1000]) {
      const hit = known.find((k) => near(k, v * f) || near(k, v / f));
      if (hit !== undefined) { checks.corrected.push({ field, from: v, to: hit }); return hit; }
    }
    checks.unverified.push({ field, value: v });
    return null;
  };
  const out = { ...data };
  for (const k of FIELDS) out[k] = check(k, data?.[k], false);
  out.obstacles = (Array.isArray(data?.obstacles) ? data.obstacles : []).map((o, i) => {
    if (!o || typeof o !== "object") return o;
    const r = { ...o };
    for (const k of OB_FIELDS) r[k] = check(`obstacles.${i}.${k}`, o[k], k === "x" || k === "y");
    return r;
  });
  out.checks = checks;
  return out;
}
