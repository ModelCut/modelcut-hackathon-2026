/**
 * Medidas obligatorias del mueble en el editor (DEV-023): ancho, alto y fondo.
 *
 * Mismas reglas que el servidor (DEV-020, backend/engine/rule_values.clean_dims): vacío o null = obligatorio; texto no
 * numérico o no finito = debe ser un número; 0 o negativo = debe ser mayor que 0. Se acepta coma decimal. Ninguna
 * medida se corrige ni se redondea: un valor válido se envía tal cual; uno inválido no se envía.
 */
import { t } from "./i18n.js";

export const REQUIRED_DIMS = { width: "Ancho", height: "Alto", depth: "Fondo" };

/** { ok, value, error } para una medida obligatoria. `raw`: lo que hay escrito en el campo. */
export function validateDim(raw, label) {
  // DEV-028c: mensajes en el idioma activo; las reglas no cambian. Se acepta coma o punto decimal en cualquier idioma.
  const L = t(label);
  if (raw === null || raw === undefined || (typeof raw === "string" && !raw.trim())) {
    return { ok: false, value: null, error: t("«{label}» es obligatorio.", { label: L }) };
  }
  if (typeof raw === "boolean") return { ok: false, value: null, error: t("«{label}» debe ser un número.", { label: L }) };
  const n = typeof raw === "number" ? raw : Number(String(raw).trim().replace(",", "."));
  if (!Number.isFinite(n)) return { ok: false, value: null, error: t("«{label}» debe ser un número.", { label: L }) };
  if (n <= 0) return { ok: false, value: null, error: t("«{label}» debe ser mayor que 0.", { label: L }) };
  return { ok: true, value: n, error: null };
}

/** Validador para NumField de una medida obligatoria (width, height o depth). */
export const dimValidator = (key) => (raw) => validateDim(raw, REQUIRED_DIMS[key]);

/**
 * Qué hacer al confirmar un campo numérico (salir del campo o Enter). Sin validador: comportamiento anterior
 * ("" -> null). Con validador: un valor inválido no se confirma y se devuelve el aviso; el campo conserva lo escrito
 * y el diseño sigue con la última medida válida.
 * Devuelve { action: "none" | "commit" | "error", value?, error? }.
 */
export function fieldCommit(raw, current, validate) {
  if (String(raw) === String(current ?? "")) return { action: "none" };
  if (!validate) return { action: "commit", value: raw === "" ? null : Number(raw) };
  const r = validate(raw);
  if (!r.ok) return { action: "error", error: r.error };
  if (String(r.value) === String(current ?? "")) return { action: "none" };
  return { action: "commit", value: r.value };
}
