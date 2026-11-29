// Diagnóstico detallado de la IA híbrida en la consola, SOLO en desarrollo (diag); traza mínima siempre (trace).
// Nunca registra prompts, respuestas, datos de clientes, claves ni tokens: solo tarea, proveedor, disponibilidad,
// tiempos y un motivo de error depurado.

export const DIAG_ENABLED = process.env.NODE_ENV === "development";

export const PROVIDER_LABEL = {
  on_device: "Gemini Nano local",
  in_cloud: "Firebase AI Logic (nube)",
  server: "Backend de ModelCut",
};

/** Motivo de error sin URLs, claves ni tokens (cadenas largas), acotado a 200 caracteres. */
export function safeReason(e) {
  const raw = String(e?.code ? `${e.code}: ${e.message || ""}` : e?.message || e || "");
  return raw
    .replace(/https?:\/\/\S+/g, "[url]")
    .replace(/AIza[0-9A-Za-z_-]{10,}/g, "[clave]")
    .replace(/[A-Za-z0-9_\-.]{32,}/g, "[oculto]")
    .slice(0, 200);
}

/** Estado HTTP de un error, si se conoce (axios o mensaje del SDK "[401 ]"). */
export function httpStatus(e) {
  if (e?.response?.status) return e.response.status;
  const m = String(e?.message || "").match(/\[(\d{3})\s*\]/);
  return m ? Number(m[1]) : null;
}

// Traza mínima, también en producción: una línea por intento con solo estos campos. Nunca contenido, imágenes,
// claves ni tokens; el motivo pasa por safeReason.
const TRACE_KEYS = ["tarea", "proveedor", "ms", "resultado", "respaldo", "motivo"];
export function trace(event, data = {}, sink = console) {
  const safe = {};
  for (const k of TRACE_KEYS) if (data[k] !== undefined && data[k] !== null) safe[k] = k === "motivo" ? safeReason(data[k]) : data[k];
  sink.info?.(`[ModelCut IA] ${event}`, safe);
  return safe;
}

export function diag(event, data = {}, sink = console) {
  if (!DIAG_ENABLED) return false;
  sink.info?.(`[ModelCut IA] ${event}`, data);
  return true;
}
