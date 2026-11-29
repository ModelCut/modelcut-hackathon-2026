/**
 * Posición de la tarjeta contextual del visor 3D. Funciones puras (píxeles de pantalla, origen arriba a la
 * izquierda del visor), sin React ni Three.js.
 *
 * Idea: la tarjeta va junto al rectángulo que ocupa la pieza en pantalla (no junto al cursor), por el lado con
 * espacio libre, sin tapar la pieza ni los controles del visor y sin salirse de él. Si no cabe junto a la pieza,
 * va a la esquina libre que menos la tape. Para no dar saltos, conserva el lado anterior mientras siga valiendo.
 */

/** Separación entre la tarjeta y la pieza, y entre la tarjeta y el borde del visor. */
export const CARD_GAP = 12;
export const CARD_PAD = 8;
/** Movimiento mínimo (px) del rectángulo de la pieza para recolocar la tarjeta (evita temblores). */
export const MOVE_THRESHOLD = 3;

export const SIDES = ["right", "left", "bottom", "top"];
const CORNERS = ["bottom-right", "bottom-left", "top-right", "top-left"];

const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), Math.max(lo, hi));

/** Rectángulo { x0, y0, x1, y1 } que envuelve unos puntos de pantalla; null si no hay puntos. */
export function rectFromPoints(points) {
  const pts = points.filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y));
  if (!pts.length) return null;
  return {
    x0: Math.min(...pts.map((p) => p.x)), y0: Math.min(...pts.map((p) => p.y)),
    x1: Math.max(...pts.map((p) => p.x)), y1: Math.max(...pts.map((p) => p.y)),
  };
}

/** Dos rectángulos son iguales salvo `tol` píxeles (ambos null también cuentan como iguales). */
export function sameRect(a, b, tol = MOVE_THRESHOLD) {
  if (!a || !b) return a === b;
  return Math.abs(a.x0 - b.x0) <= tol && Math.abs(a.y0 - b.y0) <= tol && Math.abs(a.x1 - b.x1) <= tol && Math.abs(a.y1 - b.y1) <= tol;
}

/** Área común de dos rectángulos. */
export function overlapArea(a, b) {
  if (!a || !b) return 0;
  return Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0)) * Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
}

const cardRect = (left, top, card) => ({ x0: left, y0: top, x1: left + card.w, y1: top + card.h });
const inside = (r, view) => r.x0 >= CARD_PAD - 1e-6 && r.y0 >= CARD_PAD - 1e-6 && r.x1 <= view.w - CARD_PAD + 1e-6 && r.y1 <= view.h - CARD_PAD + 1e-6;

/** Parte visible del rectángulo de la pieza dentro del visor (null si queda totalmente fuera). */
export function visibleRect(target, view) {
  if (!target) return null;
  const r = { x0: Math.max(0, target.x0), y0: Math.max(0, target.y0), x1: Math.min(view.w, target.x1), y1: Math.min(view.h, target.y1) };
  return r.x1 > r.x0 && r.y1 > r.y0 ? r : null;
}

/** Posición candidata en un lado de la pieza (alineada con su centro y ajustada a los bordes del visor). */
function sideCandidate(side, t, card, view) {
  const cx = (t.x0 + t.x1) / 2, cy = (t.y0 + t.y1) / 2;
  const fitTop = clamp(cy - card.h / 2, CARD_PAD, view.h - card.h - CARD_PAD);
  const fitLeft = clamp(cx - card.w / 2, CARD_PAD, view.w - card.w - CARD_PAD);
  if (side === "right") return cardRect(t.x1 + CARD_GAP, fitTop, card);
  if (side === "left") return cardRect(t.x0 - CARD_GAP - card.w, fitTop, card);
  if (side === "bottom") return cardRect(fitLeft, t.y1 + CARD_GAP, card);
  return cardRect(fitLeft, t.y0 - CARD_GAP - card.h, card);
}

function cornerCandidate(corner, card, view) {
  // Si el visor es más pequeño que la tarjeta, se pega arriba a la izquierda (nunca coordenadas negativas).
  const left = corner.endsWith("left") ? CARD_PAD : Math.max(CARD_PAD, view.w - card.w - CARD_PAD);
  const top = corner.startsWith("top") ? CARD_PAD : Math.max(CARD_PAD, view.h - card.h - CARD_PAD);
  return cardRect(left, top, card);
}

/** Espacio libre (px) en cada lado de la pieza. */
function freeSpace(side, t, view) {
  return { right: view.w - t.x1, left: t.x0, bottom: view.h - t.y1, top: t.y0 }[side];
}

/**
 * Coloca la tarjeta.
 * @param target  rectángulo de la pieza en pantalla (puede salirse del visor) o null si no se ve.
 * @param card    { w, h } tamaño de la tarjeta.
 * @param view    { w, h } tamaño del visor.
 * @param reserved rectángulos que no se deben tapar (controles del visor).
 * @param prev    { side } colocación anterior, para mantenerla si sigue valiendo.
 * @returns { left, top, side, overlap } donde `side` es un lado o una esquina y `overlap` el área tapada de la pieza.
 */
export function placeCard(target, card, view, reserved = [], prev = null) {
  const t = visibleRect(target, view);
  const ok = (r) => inside(r, view) && reserved.every((z) => overlapArea(r, z) === 0);
  if (t) {
    const valid = SIDES.map((side) => ({ side, r: sideCandidate(side, t, card, view) }))
      .filter(({ r }) => ok(r) && overlapArea(r, t) === 0);
    if (valid.length) {
      const keep = prev && valid.find((c) => c.side === prev.side);
      const best = keep || valid.reduce((a, b) => (freeSpace(b.side, t, view) > freeSpace(a.side, t, view) ? b : a));
      return { left: best.r.x0, top: best.r.y0, side: best.side, overlap: 0 };
    }
  }
  // Sin sitio junto a la pieza: la esquina libre de controles que menos la tape (o la que menos tape, si todas tapan).
  const corners = CORNERS.map((side) => ({ side, r: cornerCandidate(side, card, view) }))
    .map((c) => ({ ...c, cover: overlapArea(c.r, t), blocked: reserved.some((z) => overlapArea(c.r, z) > 0) }));
  const pool = corners.some((c) => !c.blocked) ? corners.filter((c) => !c.blocked) : corners;
  const keep = prev && pool.find((c) => c.side === prev.side && c.cover === Math.min(...pool.map((p) => p.cover)));
  const best = keep || pool.reduce((a, b) => (b.cover < a.cover ? b : a));
  return { left: best.r.x0, top: best.r.y0, side: best.side, overlap: best.cover };
}
