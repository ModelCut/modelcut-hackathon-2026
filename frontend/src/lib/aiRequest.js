/**
 * Control de tiempo y de solicitudes de la IA híbrida (DEV-028c). Funciones puras, probadas con `node --test`.
 *
 * - withTimeout: tiempo máximo para Gemini Nano / Firebase. Si se agota, quien llama pasa al respaldo del servidor y el
 *   resultado tardío se descarta (su error, si llega, se ignora para no dejar promesas rechazadas sin atender).
 * - createRequestGate: solo la última solicitud puede mostrar su resultado; una respuesta tardía de una solicitud
 *   anterior (o descartada) no sobrescribe nada. También impide lanzar otra mientras una está en curso.
 */
// Provisional (BuildHybridAI, 2026-11-29): 45 s para el primer intento (Gemini Nano o Firebase); 20 s daba firebase_timeout.
export const AI_LOCAL_TIMEOUT_MS = 45000;
// Reintento solo en la nube de Firebase cuando Gemini Nano falla o se agota (el SDK no lo hace con PREFER_ON_DEVICE).
export const AI_CLOUD_TIMEOUT_MS = 25000;

/**
 * ¿Reintentar en Firebase (nube) antes del servidor? Solo si el primer intento pudo ser de Gemini Nano: el navegador lo
 * tiene disponible y el fallo no es una respuesta HTTP de la nube (esas ya vienen de Firebase y repetirlas no ayuda).
 */
export function shouldRetryInCloud(error, device) {
  if (device !== "available") return false; // sin Nano disponible, el SDK ya usó la nube
  const status = error?.response?.status || Number((String(error?.message || "").match(/\[(\d{3})\s*\]/) || [])[1] || 0);
  return !status;
}

export class AiTimeoutError extends Error {
  constructor(ms) {
    super(`timeout ${ms} ms`); // i18n-ignore: motivo técnico para el registro, no se muestra
    this.code = "ai_timeout";
    this.ms = ms;
  }
}

export function withTimeout(promise, ms = AI_LOCAL_TIMEOUT_MS) {
  let timer;
  const p = Promise.resolve(promise);
  p.catch(() => {}); // si gana el tiempo máximo, un fallo posterior no debe quedar sin atender
  const limit = new Promise((_, reject) => { timer = setTimeout(() => reject(new AiTimeoutError(ms)), ms); });
  return Promise.race([p, limit]).finally(() => clearTimeout(timer));
}

export function createRequestGate() {
  let seq = 0;
  let running = null;
  return {
    /** Nueva solicitud: devuelve su id, o null si ya hay una en curso (no se duplica). */
    start() { if (running !== null) return null; seq += 1; running = seq; return seq; },
    /** ¿Puede esta solicitud mostrar su resultado? */
    isCurrent(id) { return id !== null && id === seq; },
    /** Fin de la solicitud `id` (con éxito o error). */
    finish(id) { if (running === id) running = null; },
    /** Invalida cualquier resultado pendiente (p. ej. «Descartar» o cambio de espacio). */
    cancel() { seq += 1; running = null; },
    get busy() { return running !== null; },
  };
}
