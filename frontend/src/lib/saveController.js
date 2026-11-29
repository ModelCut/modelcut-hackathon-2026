/**
 * Guardado del proyecto en serie con detección de conflictos de versión (DEV-021). Sin React: lo usa Editor.jsx y
 * se prueba con node --test.
 *
 * - Los guardados van de uno en uno; si llega otro mientras uno está en curso, se repite al terminar con el estado más
 *   reciente (como antes).
 * - HTTP 409 (el proyecto cambió en otro dispositivo o pestaña): se entra en «conflicto». Los cambios locales se
 *   conservan en el borrador de este dispositivo y NO se vuelven a enviar automáticamente. Nada sobrescribe el servidor
 *   hasta que el usuario elige, con confirmación explícita:
 *     - keepLocal(): guarda los cambios locales con `force` (el servidor guarda antes una copia de su versión en el
 *       historial de versiones del proyecto);
 *     - useServer(): descarta el borrador; quien llama recarga la versión del servidor.
 *   Después de resolver, los guardados siguen con normalidad.
 * - Sin red: borrador "offline" y estado offline (como antes).
 * - Otros errores (p. ej. 400 de validación): estado error, sin borrador (como antes).
 */

export const SAVE_STATES = ["saved", "pending", "saving", "offline", "error", "conflict"];

/** "offline" (sin respuesta), "conflict" (409) o "error" (cualquier otra respuesta de error). */
export function classifySaveError(e) {
  if (!e?.response) return "offline";
  return e.response.status === 409 ? "conflict" : "error";
}

/** Borrador guardado en el dispositivo. base_version: versión del servidor sobre la que se hicieron los cambios. */
export const draftRecord = (body, kind, baseVersion, now = () => new Date().toISOString()) =>
  ({ saved_at: now(), kind, base_version: baseVersion ?? null, data: body });

/** Lee un borrador; null si falta o está dañado (antes un JSON dañado impedía abrir el proyecto). */
export function readDraft(raw) {
  if (!raw) return null;
  try {
    const d = JSON.parse(raw);
    return d && typeof d === "object" && d.data && typeof d.data === "object" ? d : null;
  } catch {
    return null;
  }
}

/** Estados con cambios que todavía no están en el servidor (DEV-022). "saved" no avisa al salir. */
export const UNSAVED_STATES = ["pending", "saving", "offline", "error", "conflict"];
export const hasUnsavedChanges = (state) => UNSAVED_STATES.includes(state);

/**
 * Borrador que se guarda en el dispositivo al salir del editor (cerrar, recargar, cambiar de página o de pestaña en
 * el móvil) con cambios sin guardar (DEV-022). null si todo está guardado.
 * - En conflicto: borrador de conflicto (al volver, se pide elegir versión, como en DEV-021).
 * - Si no: borrador "pending" con la versión sobre la que se hicieron los cambios; al volver se guarda con esa versión
 *   y, si el servidor cambió entretanto, da 409 y se entra en conflicto: nunca se sobrescribe sin confirmar.
 */
export function leaveDraft(state, conflict, body, baseVersion, now) {
  if (!body || !hasUnsavedChanges(state)) return null;
  return draftRecord(body, conflict || state === "conflict" ? "conflict" : "pending", baseVersion, now);
}

// JSON con las claves ordenadas, para comparar contenido sin depender del orden de las claves.
const stable = (v) => (Array.isArray(v) ? `[${v.map(stable).join(",")}]`
  : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${stable(v[k])}`).join(",")}}`
    : JSON.stringify(v ?? null));

/** true si el borrador no aporta nada: su contenido ya es el del servidor (p. ej. el último guardado sí terminó). */
export const draftMatchesServer = (project, data) => Object.keys(data || {}).every((k) => stable(project?.[k]) === stable(data[k]));

/**
 * Qué hacer con un borrador al abrir el proyecto. Devuelve { project, conflict, flush, recovered, discard, kind }.
 * - Sin borrador, o con el mismo contenido que el servidor: el proyecto del servidor (discard: se puede borrar).
 * - Borrador de conflicto: se muestran los cambios locales y se entra en conflicto; no se guarda nada solo.
 * - Borrador sin conexión o pendiente al salir: se aplican y se guardan con la versión sobre la que se hicieron
 *   (base_version). Si el servidor cambió entretanto, el guardado devuelve 409 y se entra en conflicto.
 *   Los "pending" se recuperan aunque el servidor tenga una fecha posterior (un guardado anterior pudo terminar
 *   después de cerrar): su versión base decide si hay conflicto. Los demás, solo si son más recientes que el servidor.
 *   Borradores antiguos sin base_version: la versión actual del servidor (comportamiento anterior).
 */
export function recoverDraft(project, draft) {
  const none = { project, conflict: false, flush: false, recovered: false, discard: false, kind: null };
  if (!draft) return none;
  if (draftMatchesServer(project, draft.data)) return { ...none, discard: true };
  if (draft.kind !== "pending" && !(draft.saved_at > project.updated_at)) return none;
  const version = draft.base_version ?? project.version;
  const merged = { ...project, ...draft.data, version };
  if (draft.kind === "conflict") return { project: merged, conflict: true, flush: false, recovered: true, discard: false, kind: "conflict" };
  return { project: merged, conflict: false, flush: true, recovered: true, discard: false, kind: draft.kind || "offline" };
}

/**
 * send(body, { force }) -> datos del servidor; onSaved(data); onState(estado); onError(e) (errores no 409);
 * storeDraft(body, kind); clearDraft(). getBody() devuelve el cuerpo actual a guardar (o null).
 */
export function createSaveController({ send, onSaved = () => {}, onState = () => {}, onError = () => {},
  storeDraft = () => {}, clearDraft = () => {} }) {
  let inflight = null;
  let again = false;
  let conflict = false;

  async function once(getBody, force = false) {
    const body = getBody();
    if (!body) return;
    if (conflict && !force) { // en conflicto: nunca se envía solo; los cambios se guardan en el dispositivo
      storeDraft(body, "conflict");
      onState("conflict");
      return;
    }
    onState("saving");
    try {
      const data = await send(body, { force });
      conflict = false;
      clearDraft();
      onSaved(data);
      onState("saved");
    } catch (e) {
      const kind = classifySaveError(e);
      if (kind === "conflict") {
        conflict = true;
        storeDraft(body, "conflict");
        onState("conflict");
      } else if (kind === "offline") {
        storeDraft(body, "offline");
        onState("offline");
      } else {
        onState("error");
        onError(e);
      }
    }
  }

  let forceNext = false;

  /** Guardado normal (en serie). En conflicto solo guarda el borrador local. */
  function save(getBody) {
    if (inflight) { again = true; return inflight; } // se repite al terminar, con el estado más reciente
    const job = (async () => {
      do {
        again = false;
        const force = forceNext;
        forceNext = false;
        await once(getBody, force);
      } while (again);
    })();
    inflight = job;
    return job.finally(() => { if (inflight === job) inflight = null; });
  }

  /** Resolver el conflicto conservando los cambios locales. Llamar SOLO tras confirmación explícita del usuario. */
  function keepLocal(getBody) {
    forceNext = true; // la próxima vuelta del bucle de guardado envía con force (una sola vez)
    return save(getBody);
  }

  /** Resolver el conflicto quedándose con la versión del servidor (quien llama la recarga). */
  function useServer() {
    conflict = false;
    clearDraft();
    onState("saved");
  }

  return {
    save, keepLocal, useServer,
    isConflict: () => conflict,
    /** Entrar en conflicto al abrir el proyecto con un borrador de conflicto. */
    markConflict: () => { conflict = true; onState("conflict"); },
  };
}
