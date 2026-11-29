/**
 * Sesión temporal de «Desde cero con IA» (navegación): espacio, medidas, descripción, necesidades, fotos, instrucción
 * de combinar, propuestas y el proyecto ya creado con una de ellas. Vive en sessionStorage (solo esta pestaña; se
 * borra al cerrarla) y solo vale para la empresa que la creó. Permite volver a las propuestas desde el diseño o con
 * «Atrás» y elegir otra sin volver a llamar a la IA ni crear otro proyecto.
 */
export const AI_SESSION_KEY = "mc:aistart";

const store = () => { try { return typeof window !== "undefined" ? window.sessionStorage : null; } catch (e) { return null; } };

export function loadAiSession(companyId, storage = store()) {
  try {
    const s = JSON.parse(storage?.getItem(AI_SESSION_KEY) || "null");
    return s && s.companyId === companyId ? s : null;
  } catch (e) { return null; }
}

export function saveAiSession(companyId, data, storage = store()) {
  try { storage?.setItem(AI_SESSION_KEY, JSON.stringify({ ...data, companyId })); } catch (e) { /* almacenamiento lleno o desactivado */ }
}

export function clearAiSession(storage = store()) {
  try { storage?.removeItem(AI_SESSION_KEY); } catch (e) { /* sin almacenamiento */ }
}

/** ¿Este proyecto se creó desde la sesión de IA abierta en esta pestaña? (botón «Volver a las propuestas»). */
export const isAiSessionProject = (companyId, projectId, storage = store()) => !!projectId && loadAiSession(companyId, storage)?.applied?.projectId === projectId;

/** Ruta del diseño asociado a la sesión («Volver a mi diseño»): solo navega, no escribe nada ni llama a la IA. */
export const designPath = (applied) => (applied?.projectId ? `/proyecto/${applied.projectId}?tab=space` : null);

/**
 * Qué hacer al pulsar «Usar esta propuesta» (sin escribir nada todavía):
 * - "create": no hay proyecto asociado (o se borró): se crea uno.
 * - "ask": el carpintero cambió el diseño: diálogo con «Cancelar», «Volver a mi diseño» y «Sustituir diseño»,
 *   también si elige otra vez la propuesta de origen (sustituir = volver a la propuesta original).
 * - "open": sin cambios y es la misma propuesta: se abre el diseño tal cual.
 * - "replace": sin cambios y es otra propuesta: se sustituye en el mismo proyecto.
 */
export function selectionAction(applied, project, proposalKey) {
  if (!applied?.projectId || !project) return "create";
  if (designKey(project.spaces) !== applied.appliedKey) return "ask";
  return proposalKey === applied.proposalKey ? "open" : "replace";
}

const stable = (v) => (Array.isArray(v) ? v.map(stable)
  : v && typeof v === "object" ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, stable(v[k])])) : v);

/**
 * Huella del diseño (medidas del espacio, obstáculos y módulos con sus parámetros, materiales, herrajes y reglas).
 * Si la del proyecto guardado no coincide con la de la propuesta aplicada, el carpintero cambió el diseño y hay que
 * avisar antes de sustituirlo. Guardar solo la etapa visitada o el estado no cuenta como cambio.
 */
export function designKey(spaces = []) {
  const s = (spaces || []).map((sp) => ({
    width: sp.width ?? null, height: sp.height ?? null, depth: sp.depth ?? null, obstacles: sp.obstacles || [],
    modules: (sp.modules || []).map((m) => ({ template: m.template, name: m.name, x: m.x ?? 0, wall: m.wall || "A", params: m.params || {},
      materials: m.materials || {}, hardware: m.hardware || {}, rules: m.rules || {} })),
  }));
  return JSON.stringify(stable(s));
}
