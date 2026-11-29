/**
 * Precios por proyecto en Costes. Funciones puras que devuelven un `pricing` nuevo (no mutan el recibido).
 * El cálculo lo hace el backend (engine/pricing.py); esto solo prepara lo que se guarda en el proyecto.
 *
 * project.pricing:
 * - overrides[key]: ajuste del TOTAL de una línea (formato anterior). Se sigue leyendo; al editar se migra.
 * - line_settings[key] = { unit?, justification? }:
 *   - unit: precio unitario del proyecto (líneas con cantidad) o importe del concepto (servicios, encimera).
 *   - justification: not_applicable | included | client_supplied (coste 0 justificado) | pending (pendiente).
 * El catálogo general no se toca nunca.
 */
export const JUSTIFICATIONS = [
  ["", "Se cobra"],
  ["client_supplied", "Suministrado por el cliente"],
  ["not_applicable", "No aplica"],
  ["included", "Incluido en otro coste"],
  ["pending", "Pendiente de definir"],
];
export const JUSTIFIED_ZERO = new Set(["not_applicable", "included", "client_supplied"]);
export const CATALOG_PREFIXES = ["board:", "edge:", "hw:", "ct:"];

/** Línea con cantidad y precio unitario (tableros, cantos, herrajes): se edita el precio unitario. */
export const hasUnitPrice = (line) => !!line && line.unit !== undefined && line.qty !== undefined && line.qty !== null;
export const isCatalogLine = (line) => CATALOG_PREFIXES.some((p) => String(line?.key || "").startsWith(p));
/** «Suministrado por el cliente» solo tiene sentido en materiales, cantos, herrajes y encimera. */
export const justificationsFor = (line) => JUSTIFICATIONS.filter(([k]) => k !== "client_supplied" || isCatalogLine(line));

const settingsOf = (pricing) => ({ ...((pricing && pricing.line_settings) || {}) });
const overridesOf = (pricing) => ({ ...((pricing && pricing.overrides) || {}) });

function withSetting(pricing, key, patch) {
  const ls = settingsOf(pricing);
  const cur = { ...(ls[key] || {}) };
  Object.entries(patch).forEach(([k, v]) => { if (v === null || v === undefined || v === "") delete cur[k]; else cur[k] = v; });
  if (Object.keys(cur).length) ls[key] = cur; else delete ls[key];
  return { ...(pricing || {}), line_settings: ls };
}

/** Precio unitario (o importe) del proyecto. `null` vuelve al precio del catálogo o al cálculo automático. */
export function setLineUnit(pricing, key, value) {
  const ov = overridesOf(pricing);
  delete ov[key]; // el ajuste anterior del total queda sustituido por el precio del proyecto
  const v = value === null || value === undefined || value === "" || !Number.isFinite(Number(value)) ? null : Number(value);
  return { ...withSetting(pricing, key, { unit: v }), overrides: ov };
}

/** Justificación del coste. "" o null la quita. */
export function setLineJustification(pricing, key, justification) {
  const j = JUSTIFICATIONS.some(([k]) => k && k === justification) ? justification : null;
  return withSetting(pricing, key, { justification: j });
}

/** Restablece la línea: precio del catálogo (o cálculo automático), sin ajuste ni justificación. */
export function resetLine(pricing, key) {
  const ov = overridesOf(pricing);
  const ls = settingsOf(pricing);
  delete ov[key];
  delete ls[key];
  return { ...(pricing || {}), overrides: ov, line_settings: ls };
}

/** ¿La línea tiene algo propio del proyecto? */
export const isCustomized = (pricing, key) => key in overridesOf(pricing) || key in settingsOf(pricing);

/** Estado de la línea para la interfaz: "justified" | "pending" | "zero" | "ok". */
export function lineState(line) {
  if (JUSTIFIED_ZERO.has(line?.justification)) return "justified";
  if (line?.justification === "pending") return "pending";
  return Number(line?.cost) > 0 ? "ok" : "zero";
}

/** Marca como «No aplica» los servicios en 0 sin justificar (atajo; no cambia ningún importe). */
export function markZeroServicesNotApplicable(pricing, lines = []) {
  let next = pricing || {};
  lines.filter((l) => !isCatalogLine(l) && lineState(l) === "zero").forEach((l) => { next = setLineJustification(next, l.key, "not_applicable"); });
  return next;
}
