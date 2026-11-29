// Validación comercial de cotizaciones (fase 8C). La regla está en el backend (engine/quote_checks.py), que es
// quien bloquea; esto solo decide qué mostrar antes de enviar, compartir o exportar.
// DEV-028d: los textos se muestran en el idioma activo (t); las claves (reason, code) no cambian.
import { t } from "./i18n.js";

export const REASON_LABEL = {
  negative: "Precio unitario negativo",
  negative_cost: "Costo negativo",
  negative_total: "Total negativo",
  zero: "Precio 0",
  missing: "Sin precio",
  invalid: "Precio no válido",
  pending: "Pendiente de definir",
  zero_total: "Total 0",
};
/** Motivo del problema de precio en el idioma activo; un motivo desconocido, tal cual. */
export const reasonLabel = (reason) => t(REASON_LABEL[reason] ?? reason);

/** "blocked" (precios negativos), "confirm" (incompletos sin confirmar) o "proceed". */
export function nextStep(check) {
  if (!check) return "proceed";
  if (check.blocking?.length) return "blocked";
  if (check.incomplete?.length && !check.confirmed) return "confirm";
  return "proceed";
}

/** El backend respondió 409 por precios: devuelve el detalle para mostrar el diálogo, o null si es otro error. */
export function priceErrorDetail(err) {
  const d = err?.response?.status === 409 ? err.response.data?.detail : null;
  return d && typeof d === "object" && ["price_blocked", "price_confirmation_required", "price_changed"].includes(d.code) ? d : null;
}

/** Texto corto del estado para la tarjeta de la cotización. */
export function statusSummary(check) {
  if (!check) return null;
  if (check.blocking?.length) return { tone: "red", text: t("{n} concepto(s) con precio negativo: no se puede enviar ni exportar.", { n: check.blocking.length }) };
  if (check.incomplete?.length)
    return check.confirmed
      ? { tone: "slate", text: t("{n} concepto(s) en 0 o sin precio, confirmados como posiblemente incompletos.", { n: check.incomplete.length }) }
      : { tone: "amber", text: t("{n} concepto(s) en 0 o sin precio sin justificar: se pedirá confirmación antes de enviar o exportar.", { n: check.incomplete.length }) };
  return null;
}
