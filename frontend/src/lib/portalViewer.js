/**
 * Visor del enlace compartido (cliente): qué herramientas se pueden ofrecer con la geometría guardada.
 * Las cotizaciones anteriores no guardaban qué piezas son puertas o cajones: en ellas esos botones se ocultan.
 */
import { DIM_MODES } from "./pieceInfo.js";
import { sysText, t } from "./i18n.js";

/**
 * Detalle de una partida de la cotización en el idioma activo (DEV-028). El servidor lo guardó en español con la forma
 * «600 × 870 × 560 mm · Estructura: <material> · Frentes: <material>»: se traducen las dos etiquetas y (DEV-028d) los
 * materiales del catálogo genérico de ModelCut; las medidas y los materiales del carpintero no cambian. Con otra forma,
 * solo las etiquetas.
 */
export const localizeItemDetail = (s, l) => {
  if (typeof s !== "string") return s;
  const m = /^(.*) · Estructura: (.*) · Frentes: (.*)$/.exec(s);
  if (m) return `${m[1]} · ${t("Estructura", null, l)}: ${sysText(m[2], l)} · ${t("Frentes", null, l)}: ${sysText(m[3], l)}`;
  return s.replace(/ · Estructura: /g, ` · ${t("Estructura", null, l)}: `).replace(/ · Frentes: /g, ` · ${t("Frentes", null, l)}: `);
};

export function viewerCapabilities(geometry = []) {
  const mods = (geometry || []).filter((g) => g && g.visible !== false);
  return {
    doors: mods.some((g) => (g.boxes || []).some((b) => b.door === true)),
    drawers: mods.some((g) => (g.drawers || []).some((d) => d.complete && d.travel > 0)),
    modules: mods.length > 0,
  };
}

const WALL_ORDER = ["A", "B", "C"];

/**
 * Paredes del 2D del cliente (DEV-026): las que tienen algún módulo visible, en orden A, B, C (otra pared guardada,
 * al final). Un módulo sin pared es de la A, como en el editor. Sin módulos visibles: solo la A.
 */
export function availableWalls(geometry = []) {
  const set = new Set((geometry || []).filter((g) => g && g.visible).map((g) => String(g.wall || "A")));
  const walls = [...WALL_ORDER.filter((w) => set.has(w)), ...[...set].filter((w) => !WALL_ORDER.includes(w)).sort()];
  return walls.length ? walls : ["A"];
}

/** Pared que se muestra: la elegida si sigue disponible; si no, la primera disponible. */
export const currentWall = (walls, chosen) => (walls.includes(chosen) ? chosen : walls[0]);

/** Cotas del cliente: sin «por pieza» (datos de taller). */
export const PORTAL_DIM_MODES = DIM_MODES.filter(([k]) => k !== "piece");
