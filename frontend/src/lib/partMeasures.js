/**
 * Medidas por pieza que devuelve el backend (paso 1.4-3): diseño, corte, terminada estimada y desviación.
 *
 * Solo da formato. No calcula ninguna medida ni aplica tolerancias: el backend envía, para los proyectos con perfil
 * nuevo, `part.measures = { mode, estimated, edge_thickness, length: {design, cut, finished, deviation, cut_integer},
 * width: {...} }`. Los proyectos antiguos no traen `measures` y el despiece se muestra como antes.
 * DEV-028d: etiquetas en el idioma activo y separador decimal del idioma (coma en español, punto en inglés; solo
 * presentación, el valor no cambia).
 */
import { decimalSep, t } from "./i18n.js";

/** Número en mm con el separador decimal del idioma, hasta 3 decimales y sin ceros sobrantes. null -> "—". */
export function mm(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  const n = Math.round(Number(v) * 1000) / 1000;
  return String(n).replace(".", decimalSep());
}

/** Desviación con signo explícito: «+0,45», «−0,55», «0». Sin dato: «—». */
export function formatDeviation(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  const n = Math.round(Number(v) * 1000) / 1000;
  if (n === 0) return "0";
  return `${n > 0 ? "+" : "−"}${mm(Math.abs(n))}`;
}

/** Signo de la desviación, solo para el estilo (no es una tolerancia): "pos" | "neg" | "zero" | "none". */
export function deviationSign(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "none";
  const n = Math.round(Number(v) * 1000) / 1000;
  return n > 0 ? "pos" : n < 0 ? "neg" : "zero";
}

export const hasMeasures = (parts = []) => parts.some((p) => p?.measures);

/** Modo de canteado del despiece: "proveedor", "taller", "mixto" (módulos distintos) o null (proyecto antiguo). */
export function edgingMode(parts = []) {
  const modes = new Set(parts.filter((p) => p?.measures).map((p) => p.measures.mode));
  if (!modes.size) return null;
  return modes.size > 1 ? "mixto" : [...modes][0];
}

export const EDGING_LABELS = {
  proveedor: "el centro de corte aplica el canto y entrega cada pieza con su medida final",
  taller: "el canto se aplica en el taller (corte = final − espesor del canto). Modo en desarrollo: se validará después del concurso",
  mixto: "según el módulo: centro de corte o taller (el modo taller está en desarrollo)",
};
/** Descripción del modo de canteado en el idioma activo. */
export const edgingLabel = (mode) => t(EDGING_LABELS[mode] ?? mode);

/** Filas para la celda de medidas de una pieza: [{ key, label, text }]. null si el backend no envía medidas. */
export function measureRows(part) {
  const m = part?.measures;
  if (!m) return null;
  const pair = (k) => `${mm(m.length?.[k])} × ${mm(m.width?.[k])}`;
  return [
    { key: "design", label: t("Diseño"), text: pair("design") },
    { key: "cut", label: t("label.cutSize"), text: pair("cut") },
    { key: "finished", label: t("Terminada (est.)"), text: pair("finished") },
  ];
}

/** Desviaciones de la pieza por dimensión, para mostrarlas con signo. */
export function deviations(part) {
  const m = part?.measures;
  if (!m) return null;
  return ["length", "width"].map((dim) => ({
    dim, label: dim === "length" ? t("dim.L") : t("dim.A"), value: m[dim]?.deviation ?? null,
    text: formatDeviation(m[dim]?.deviation), sign: deviationSign(m[dim]?.deviation),
  }));
}

/**
 * Modo proveedor (alcance del MVP, 2026-11-23): el centro de corte recibe y entrega la medida FINAL, con o sin canto.
 * Se muestra una sola medida por pieza. true si todas las piezas con medidas están en modo proveedor.
 */
export const providerOnly = (parts = []) => edgingMode(parts) === "proveedor";

/** Medida final de la pieza en modo proveedor: «797 × 597». null si no hay medidas o no es modo proveedor. */
export function finalText(part) {
  const m = part?.measures;
  if (!m || m.mode !== "proveedor") return null;
  return `${mm(m.length?.design)} × ${mm(m.width?.design)}`;
}

/** true si alguna medida de corte de la pieza tiene decimales (según el backend). */
export const hasDecimalCut = (part) => !!part?.measures && !(part.measures.length?.cut_integer && part.measures.width?.cut_integer);
