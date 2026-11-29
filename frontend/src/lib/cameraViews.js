/**
 * Vistas de cámara del editor 3D (DEV-024). Solo cálculo de cámara: no toca la geometría de fabricación.
 *
 * Coordenadas del espacio en mm (como pieceInfo.assemblyBounds): x a lo largo de la pared A, y desde el suelo,
 * z desde la pared A hacia la habitación. La cámara se devuelve en metros (escala del visor, 1 mm = 0,001).
 *
 * - "3d": perspectiva en diagonal, de frente, desde arriba a la derecha (encuadre inicial).
 * - "front": de frente a la pared A.  - "side": desde la derecha.  - "top": desde arriba (planta).
 * El encuadre usa los límites del conjunto de módulos visibles; sin módulos, el espacio.
 */
export const CAMERA_VIEWS = [
  ["3d", "3D", "Perspectiva 3D"],
  ["front", "Frente", "Vista frontal"],
  ["side", "Lado", "Vista lateral (desde la derecha)"],
  ["top", "Planta", "Vista superior"],
];

const SCALE = 0.001;
const MARGIN = 1.15; // aire alrededor del conjunto
const MIN_SIZE = 300; // mm: evita encuadres absurdos con conjuntos diminutos

// Dirección de la cámara (desde el centro hacia la cámara), normalizada.
const unit = ([x, y, z]) => { const n = Math.hypot(x, y, z); return [x / n, y / n, z / n]; };
const DIRECTIONS = {
  "3d": unit([0.55, 0.45, 1]),
  front: [0, 0, 1],
  side: [1, 0, 0],
  top: unit([0, 1, 0.0001]), // casi vertical: OrbitControls no admite el eje exacto
};

/** Límites a encuadrar: los del conjunto (assemblyBounds) o, sin módulos, la caja del espacio. */
export function framingBounds(bounds, space = {}) {
  if (bounds) return bounds;
  const W = Number(space.width) || 3000, H = Number(space.height) || 2400, D = 600;
  return { min: { x: 0, y: 0, z: 0 }, max: { x: W, y: H, z: D }, size: { x: W, y: H, z: D } };
}

/**
 * Posición y objetivo de la cámara para encuadrar `bounds` en la vista `view`.
 * opts: { fov: grados verticales (45), aspect: ancho/alto del visor }. Devuelve { position, target, distance } en metros.
 */
export function fitView(bounds, view = "3d", { fov = 45, aspect = 1 } = {}) {
  const b = bounds;
  const s = { x: Math.max(b.size.x, MIN_SIZE), y: Math.max(b.size.y, MIN_SIZE), z: Math.max(b.size.z, MIN_SIZE) };
  const c = [(b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2, (b.min.z + b.max.z) / 2];
  const t = Math.tan(((fov || 45) * Math.PI) / 360);
  const a = aspect > 0 && Number.isFinite(aspect) ? aspect : 1;
  // Distancia para que un rectángulo w × h quepa en pantalla, más la mitad de la profundidad hacia la cámara.
  const planar = (w, h, depth) => Math.max(h / 2 / t, w / 2 / (t * a)) * MARGIN + depth / 2;
  let dist;
  if (view === "front") dist = planar(s.x, s.y, s.z);
  else if (view === "side") dist = planar(s.z, s.y, s.x);
  else if (view === "top") dist = planar(s.x, s.z, s.y);
  else {
    // Perspectiva: la esfera que envuelve el conjunto cabe en el campo de visión más estrecho.
    const r = Math.hypot(s.x, s.y, s.z) / 2;
    const half = Math.min(Math.atan(t), Math.atan(t * a));
    dist = (r / Math.sin(half)) * MARGIN * 0.85; // la esfera sobrestima el conjunto: se acerca un poco
  }
  const d = DIRECTIONS[view] || DIRECTIONS["3d"];
  const pos = c.map((v, i) => (v + d[i] * dist) * SCALE);
  return { position: pos, target: c.map((v) => v * SCALE), distance: dist * SCALE };
}
