/**
 * Tipos de espacio y su relación con las categorías de las plantillas de módulos. Funciones puras.
 *
 * Los proyectos creados desde «Nueva cotización» guardaban en el espacio la categoría del proyecto en plural
 * ("cocinas", "banos", "closets"…), mientras la pantalla Espacio usa tipos en singular ("cocina", "bano"…).
 * `normalizeSpaceType` lee ambos sin modificar los datos guardados.
 */
export const SPACE_TYPES = [
  ["cocina", "Cocina"], ["habitacion", "Habitación / clóset"], ["bano", "Baño"], ["sala", "Sala"],
  ["estudio", "Estudio"], ["comercial", "Local comercial"], ["otro", "Otro"],
];
const KNOWN = new Set(SPACE_TYPES.map(([k]) => k));

/** Categoría de proyecto (plural) -> tipo de espacio. */
const FROM_CATEGORY = {
  cocinas: "cocina", closets: "habitacion", vestidores: "habitacion", banos: "bano", bibliotecas: "sala",
  entretenimiento: "sala", escritorios: "estudio", comerciales: "comercial", almacenamiento: "otro", personalizado: "otro",
};

export const normalizeSpaceType = (t) => {
  const k = String(t || "").trim().toLowerCase();
  if (KNOWN.has(k)) return k;
  return FROM_CATEGORY[k] || "otro";
};

/**
 * Categorías de plantilla que se ofrecen por defecto en cada tipo de espacio. `null` = todas.
 * "personalizado" (módulo libre) se ofrece siempre.
 */
export const TEMPLATE_CATEGORIES = {
  cocina: ["cocinas"],
  habitacion: ["closets", "vestidores"],
  bano: ["banos"],
  sala: ["bibliotecas", "entretenimiento"],
  estudio: ["bibliotecas", "escritorios"],
  comercial: null,
  otro: null,
};

/** ¿La plantilla corresponde al tipo de espacio? Las plantillas sin categoría se muestran siempre. */
export const templateFitsSpace = (tpl, spaceType) => {
  const cats = TEMPLATE_CATEGORIES[normalizeSpaceType(spaceType)];
  if (!cats) return true;
  const c = tpl?.category;
  return !c || c === "personalizado" || cats.includes(c);
};

/** Plantillas del espacio (sin conjuntos). Devuelve { shown, hidden } para poder ofrecer «Ver todos». */
export const templatesForSpace = (templates = [], spaceType, showAll = false) => {
  const list = templates.filter((t) => t.type !== "set");
  if (showAll) return { shown: list, hidden: 0 };
  const shown = list.filter((t) => templateFitsSpace(t, spaceType));
  return { shown, hidden: list.length - shown.length };
};
