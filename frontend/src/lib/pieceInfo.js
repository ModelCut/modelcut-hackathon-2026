/**
 * Selección de piezas y cotas del visor 3D. Funciones puras, sin Three.js ni React.
 *
 * Solo PRESENTAN datos que ya calculó el motor de despiece (backend/engine): no recalculan
 * medidas. Las cotas miden la caja que dibuja el visor, que es la misma que entrega el motor.
 */
import { decimalSep, partName, sysText, t } from "./i18n.js";

/** Identificador de una caja en la escena: módulo + posición de la caja en `g.boxes`. */
export const pieceKey = (moduleId, boxIndex) => `${moduleId}#${boxIndex}`;

/** Busca la caja seleccionada. Devuelve { module, box, index } o null si ya no existe (por ejemplo, tras recalcular). */
export function findPiece(geometry, key) {
  if (!key) return null;
  const [mid, idx] = String(key).split("#");
  const module = geometry.find((g) => g.id === mid);
  const index = Number(idx);
  const box = module?.boxes?.[index];
  return box ? { module, box, index } : null;
}

/** Una caja es seleccionable si trae los datos de su pieza (las cotizaciones antiguas no los traen). */
export const isSelectable = (box) => !!box?.part;

/**
 * Número con hasta `decimals` decimales, sin separador de miles, con el separador decimal del idioma (DEV-028c):
 * coma en español (766.1 → "766,1"), punto en inglés ("766.1"). Solo presentación: el valor no cambia.
 */
export function formatMm(v, decimals = 2) {
  if (v === null || v === undefined || v === "" || Number.isNaN(Number(v))) return "—";
  const f = 10 ** decimals;
  const n = Math.round(Number(v) * f) / f;
  return String(n).replace(".", decimalSep());
}

/**
 * Resumen de cantos. En el motor, L1/L2 son los bordes largos (a lo largo de `length`)
 * y W1/W2 los cortos (a lo largo de `width`).
 */
export function edgeSummary(edges) {
  if (!edges) return { long: 0, short: 0, text: t("Sin datos de canto") };
  const long = (edges.L1 ? 1 : 0) + (edges.L2 ? 1 : 0);
  const short = (edges.W1 ? 1 : 0) + (edges.W2 ? 1 : 0);
  if (!long && !short) return { long, short, text: t("Sin canto") };
  const side = (n) => (n === 1 ? t("{n} lado", { n }) : t("{n} lados", { n }));
  const parts = [];
  if (long) parts.push(t("largo: {sides}", { sides: side(long) }));
  if (short) parts.push(t("ancho: {sides}", { sides: side(short) }));
  return { long, short, text: parts.join(" · ").replace(/^./, (c) => c.toUpperCase()) };
}

const GRAIN = { length: "A lo largo", width: "A lo ancho", none: "Sin veta" };

/** Filas [etiqueta, valor] para el panel de la pieza. Solo incluye lo que está disponible. */
export function pieceRows(box) {
  const p = box?.part;
  if (!p) return [];
  const rows = [
    ["Largo", `${formatMm(p.length)} mm`],
    ["Ancho", `${formatMm(p.width)} mm`],
    ["Espesor", p.thickness ? `${formatMm(p.thickness)} mm` : "—"],
  ];
  if (p.cut_length !== undefined && (p.cut_length !== p.length || p.cut_width !== p.width)) {
    rows.push(["Medida de corte", `${formatMm(p.cut_length)} × ${formatMm(p.cut_width)} mm`]);
  }
  // Las etiquetas (primer elemento) son claves en español: el visor las traduce al mostrarlas. Los valores ya salen traducidos.
  rows.push(["Material", p.material_name ? sysText(p.material_name) : t("Sin asignar")]);
  const e = edgeSummary(p.edges);
  const edgeText = [e.text, e.long || e.short ? sysText(p.edgeband_name) : null, p.edge_m ? t("{m} m en total", { m: formatMm(p.edge_m, 3) }) : null].filter(Boolean).join(" · ");
  rows.push(["Cantos", edgeText]);
  if (p.grain) rows.push(["Veta", GRAIN[p.grain] ? t(GRAIN[p.grain]) : p.grain]);
  if (p.qty > 1) rows.push(["Cantidad", t("{n} piezas iguales", { n: p.qty })]);
  return rows;
}

/** Resumen de la tarjeta de una pieza: «largo × ancho mm» del despiece. */
export function pieceSummary(box) {
  const p = box?.part;
  return p ? `${formatMm(p.length)} × ${formatMm(p.width)} mm` : "";
}

/** Detalles desplegables de una pieza: todo lo del panel técnico salvo largo y ancho (ya en el resumen). */
export const pieceDetailRows = (box) => pieceRows(box).filter(([k]) => k !== "Largo" && k !== "Ancho");

/** Resumen de la tarjeta de un módulo: «ancho × alto × fondo mm» (fondo con frentes). */
export function moduleSummary(g) {
  const o = g?.outer;
  return o ? `${formatMm(o.width)} × ${formatMm(o.height)} × ${formatMm(o.total_depth ?? o.depth)} mm` : "";
}

/** Detalles desplegables de un módulo, solo con datos que ya existen en la geometría. */
export function moduleDetailRows(g) {
  if (!g) return [];
  const rows = [
    ["Pared", g.wall || "A"], // letra de la pared: identificador, no se traduce
    ["Desde la izquierda", `${formatMm(g.x || 0)} mm`],
  ];
  if (g.elevation) rows.push(["Altura desde el suelo", `${formatMm(g.elevation)} mm`]);
  const o = g.outer;
  if (o && o.total_depth != null && o.depth != null && o.total_depth !== o.depth) rows.push(["Fondo del cuerpo", `${formatMm(o.depth)} mm`]);
  const pieces = (g.boxes || []).filter((b) => b.part && !b.illustrative).length;
  if (pieces) rows.push(["Piezas en el modelo", String(pieces)]);
  if (g.drawers?.length) rows.push(["Cajones", String(g.drawers.length)]);
  return rows;
}

/** Título del panel: nombre de la pieza y, si hay varias iguales, cuál es. */
export function pieceTitle(box) {
  const p = box?.part;
  if (!p) return "";
  const name = partName(p.name); // nombre del motor en el idioma activo (DEV-028c)
  return p.qty > 1 ? t("{name} ({i} de {n})", { name, i: (box.copy ?? 0) + 1, n: p.qty }) : name;
}

const AXES = ["x", "y", "z"];
const IDX = { x: 0, y: 1, z: 2 };

/** Separación de las cotas respecto a lo que miden: 6 % del lado mayor, entre 25 y 80 mm. */
export const dimensionOffset = (size) => Math.min(80, Math.max(25, 0.06 * Math.max(size.x, size.y, size.z)));

/**
 * Una cota a lo largo de `axis`, de `lo` a `hi`, situada en `at` (las otras dos coordenadas) y con los
 * remates en la dirección `tickAxis`. Devuelve { axis, value, from, to, ticks, label }.
 */
function dimension(axis, lo, hi, at, tickAxis, tick, value = hi - lo) {
  const point = (v) => { const p = [...at]; p[IDX[axis]] = v; return p; };
  const tickAt = (v) => {
    const a = point(v), b = point(v);
    a[IDX[tickAxis]] -= tick; b[IDX[tickAxis]] += tick;
    return [a, b];
  };
  return { axis, value, from: point(lo), to: point(hi), ticks: [tickAt(lo), tickAt(hi)], label: point((lo + hi) / 2) };
}

/**
 * Eje de la caja que corresponde al espesor del tablero: el de tamaño más parecido a `thickness`
 * (en caso de empate, el menor). Sin espesor conocido, el lado menor.
 */
export function thicknessAxis(size, thickness) {
  const target = thickness > 0 ? Number(thickness) : Math.min(size.x, size.y, size.z);
  return AXES.reduce((best, a) => {
    const d = Math.abs(size[a] - target), bd = Math.abs(size[best] - target);
    return d < bd - 1e-9 || (Math.abs(d - bd) <= 1e-9 && size[a] < size[best]) ? a : best;
  }, "x");
}

/**
 * Cotas de una PIEZA: solo su largo y su ancho (las dos caras del tablero); el espesor no se acota
 * (sigue en el panel y en el despiece). Coordenadas LOCALES de la caja (origen en su centro), para que
 * sigan a la pieza cuando se separa o se abre una puerta. Las dos cotas se separan hacia +x, +y o +z,
 * nunca hacia la pared ni hacia el suelo, y van sobre la cara exterior en el eje del espesor.
 */
export function pieceDimensionLines(size, thickness, part = null) {
  const t = thicknessAxis(size, thickness);
  const [a, b] = AXES.filter((k) => k !== t);
  const h = { x: size.x / 2, y: size.y / 2, z: size.z / 2 };
  const off = dimensionOffset(size);
  const tick = off / 3;
  const at = (fixed) => { const p = [0, 0, 0]; Object.entries(fixed).forEach(([k, v]) => { p[IDX[k]] = v; }); return p; };
  // El texto muestra el largo y el ancho del despiece. La caja 3D del motor no está redondeada
  // (p. ej. 253,666… frente a 253,7 en el despiece); se asigna a cada eje la medida más cercana.
  let value = { [a]: size[a], [b]: size[b] };
  if (part && part.length > 0 && part.width > 0) {
    const direct = Math.abs(size[a] - part.length) + Math.abs(size[b] - part.width);
    const swapped = Math.abs(size[a] - part.width) + Math.abs(size[b] - part.length);
    value = direct <= swapped ? { [a]: part.length, [b]: part.width } : { [a]: part.width, [b]: part.length };
  }
  const out = [];
  if (size[a] > 0) out.push(dimension(a, -h[a], h[a], at({ [b]: h[b] + off, [t]: h[t] }), b, tick, value[a]));
  if (size[b] > 0) out.push(dimension(b, -h[b], h[b], at({ [a]: h[a] + off, [t]: h[t] }), a, tick, value[b]));
  return out;
}

/** Modos de cotas del visor 3D (excluyentes). El inicial es "off". */
export const DIM_MODES = [
  ["off", "Ocultar cotas"],
  ["total", "Medidas totales"],
  ["module", "Por módulo"],
  ["piece", "Por pieza"],
];

/**
 * Única regla de qué cotas VISUALES se dibujan en el 3D. Depende solo del modo elegido en el menú «Cotas»:
 * seleccionar una pieza, un módulo o abrir un cajón nunca activa cotas por sí mismo.
 * Devuelve { total, moduleId, pieceKey } (lo que no se dibuja es false / null).
 */
export function visibleDimensions(mode, { selectedId = null, pickedKey = null } = {}) {
  return {
    total: mode === "total",
    moduleId: mode === "module" && selectedId ? selectedId : null,
    pieceKey: mode === "piece" && pickedKey ? pickedKey : null,
  };
}

/** Separación de las cotas respecto al contorno que miden, en mm. */
export const MODULE_DIM_OFFSET = 70;
export const TOTAL_DIM_OFFSET = 120;

/**
 * Tres cotas (ancho, alto, fondo) de una caja alineada [min, max], colocadas FUERA de ella:
 * - ancho: por encima de la arista superior delantera;
 * - alto: por delante de la arista vertical izquierda;
 * - fondo: por encima de la arista superior izquierda.
 * Los valores son los del motor (`values`), no la longitud de la línea.
 */
function boxDimensionLines(min, max, off, values) {
  const tick = off / 3;
  return [
    dimension("x", min.x, max.x, [0, max.y + off, max.z], "y", tick, values.x),
    dimension("y", min.y, max.y, [min.x, 0, max.z + off], "z", tick, values.y),
    dimension("z", min.z, max.z, [min.x, max.y + off, 0], "y", tick, values.z),
  ];
}

/**
 * Cotas de un MÓDULO: ancho, alto y fondo total (con frentes), en coordenadas locales del módulo y siempre sobre el
 * mueble MONTADO: en la vista explotada se mantienen la posición y el valor reales (la separación es solo visual).
 */
export function moduleDimensionLines(outer) {
  const W = outer.width, H = outer.height, D = outer.total_depth ?? outer.depth;
  return boxDimensionLines({ x: 0, y: 0, z: 0 }, { x: W, y: H, z: D }, MODULE_DIM_OFFSET, { x: W, y: H, z: D });
}

/**
 * Límites reales del CONJUNTO de muebles en coordenadas del espacio (mm; y desde el suelo, z desde la pared A),
 * con cada módulo montado en su pared y su posición. No usa las medidas de la habitación salvo `spaceWidth`,
 * que solo sirve para situar la pared C. Devuelve null si no hay módulos.
 */
export function assemblyBounds(modules, spaceWidth) {
  if (!modules.length) return null;
  const min = { x: Infinity, y: Infinity, z: Infinity }, max = { x: -Infinity, y: -Infinity, z: -Infinity };
  for (const g of modules) {
    const W = g.outer.width, H = g.outer.height, D = g.outer.total_depth ?? g.outer.depth;
    const u0 = g.x || 0, el = g.elevation || 0;
    const [x0, x1, z0, z1] = g.wall === "B" ? [0, D, u0, u0 + W] : g.wall === "C" ? [spaceWidth - D, spaceWidth, u0, u0 + W] : [u0, u0 + W, 0, D];
    min.x = Math.min(min.x, x0); max.x = Math.max(max.x, x1);
    min.y = Math.min(min.y, el); max.y = Math.max(max.y, el + H);
    min.z = Math.min(min.z, z0); max.z = Math.max(max.z, z1);
  }
  return { min, max, size: { x: max.x - min.x, y: max.y - min.y, z: max.z - min.z } };
}

/** Cotas de las MEDIDAS TOTALES del conjunto (coordenadas del espacio). */
export function totalDimensionLines(bounds) {
  if (!bounds) return [];
  const r = (v) => Math.round(v * 10) / 10;
  return boxDimensionLines(bounds.min, bounds.max, TOTAL_DIM_OFFSET, { x: r(bounds.size.x), y: r(bounds.size.y), z: r(bounds.size.z) });
}
