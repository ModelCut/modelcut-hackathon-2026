/**
 * «Alinear con módulos vecinos»: iguala medidas REALES de fabricación (alto, zócalo, elevación) de un mueble con
 * el vecino más cercano de su mismo tipo en la misma pared. No mueve nada solo en el dibujo: después el motor
 * recalcula geometría, despiece y costes, y avisa de colisiones o de exceder la altura.
 *
 * - Bajos (en el suelo, alto ≤ 1000 mm): mismo alto total y mismo zócalo -> misma línea de encimera y de zócalo.
 * - Superiores (elevados del suelo): misma elevación y mismo alto -> misma línea inferior y superior.
 * - Torres y muebles altos de suelo: no se alinean (reglas pendientes de revisar con el carpintero de referencia).
 * Función pura: devuelve los módulos nuevos, los cambios y los avisos; no modifica los recibidos.
 * DEV-028c: los textos se devuelven en el idioma activo (t()); los cálculos no cambian.
 */
import { t } from "./i18n.js";
import { formatMm } from "./pieceInfo.js";

export const BASE_MAX_HEIGHT = 1000;
export const TALL_MIN_HEIGHT = 1500;
const n = (v) => (Number.isFinite(Number(v)) ? Number(v) : 0);

export function moduleKind(m) {
  const p = m?.params || {};
  const el = n(p.elevation), h = n(p.height);
  if (m?.template === "tall" || (el === 0 && h > BASE_MAX_HEIGHT)) return h >= TALL_MIN_HEIGHT || m?.template === "tall" ? "tall" : "other";
  if (el === 0) return "base";
  return "upper";
}

/** Vecino de referencia: el más cercano a lo largo de la pared, del mismo tipo, que no sea solo visualización. */
export function findReference(modules, id) {
  const m = modules.find((x) => x.id === id);
  if (!m) return null;
  const kind = moduleKind(m);
  const wall = m.wall || "A";
  const cx = n(m.x) + n(m.params?.width) / 2;
  const cands = modules.filter((x) => x.id !== id && (x.wall || "A") === wall && moduleKind(x) === kind && !x.visual_only);
  if (!cands.length) return null;
  return cands.reduce((best, x) => {
    const d = Math.abs(n(x.x) + n(x.params?.width) / 2 - cx);
    return !best || d < best.d ? { m: x, d } : best;
  }, null).m;
}

export function alignWithNeighbors(modules = [], id) {
  const m = modules.find((x) => x.id === id);
  if (!m) return { error: t("Selecciona un mueble.") };
  const kind = moduleKind(m);
  if (kind === "tall") return { error: t("La alineación de torres con los módulos vecinos aún no está disponible: sus reglas de construcción están pendientes de revisión.") };
  if (kind === "other") return { error: t("Este mueble no es bajo ni superior: ajusta sus medidas manualmente.") };
  const ref = findReference(modules, id);
  if (!ref) {
    const msg = kind === "base" ? "No hay otro mueble bajo en la pared {wall} con el que alinear." : "No hay otro mueble superior en la pared {wall} con el que alinear.";
    return { error: t(msg, { wall: m.wall || "A" }) };
  }
  const p = m.params || {}, rp = ref.params || {};
  const patch = kind === "base" ? { height: n(rp.height), plinth: n(rp.plinth) } : { elevation: n(rp.elevation), height: n(rp.height) };
  const changes = Object.entries(patch).filter(([k, v]) => n(p[k]) !== v).map(([k, v]) => ({ param: k, from: n(p[k]), to: v }));
  const warnings = [];
  if (!changes.length) return { modules, changes, warnings, reference: ref, kind };
  const dh = patch.height - n(p.height);
  if (n(p.height) && Math.abs(dh) / n(p.height) > 0.25) {
    warnings.push(t("El alto cambia {delta} mm (más del 25 %): revisa cajones, puertas y estantes.", { delta: `${dh > 0 ? "+" : ""}${formatMm(dh)}` }));
  }
  if (kind === "base" && patch.height - patch.plinth <= 0) return { error: t("El vecino tiene un zócalo igual o mayor que su alto: no se puede alinear.") };
  if (n(p.drawers) > 0 && dh < 0) warnings.push(t("El mueble tiene cajones y pierde altura: comprueba que las correderas y los frentes siguen cabiendo."));
  const next = modules.map((x) => (x.id === id ? { ...x, params: { ...p, ...patch } } : x));
  return { modules: next, changes, warnings, reference: ref, kind };
}

const LABEL = { height: "alto", plinth: "zócalo", elevation: "elevación" };
export const describeChanges = (changes) => changes.map((c) => `${LABEL[c.param] ? t(LABEL[c.param]) : c.param} ${formatMm(c.from)} → ${formatMm(c.to)} mm`).join(", ");
