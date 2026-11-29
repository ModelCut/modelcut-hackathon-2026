/**
 * Transformaciones SOLO VISUALES de la vista 3D: explotada, interior y apertura de puertas.
 *
 * Adaptado de la vista explotada del proyecto Kiro original
 * (Kiro/apps/web/src/features/diseno-3d/vista.ts). Son funciones puras y sin Three.js.
 * Ninguna cambia el tamaño ni la cantidad de piezas: solo deciden si una caja se dibuja,
 * dónde se dibuja y con qué giro. Las medidas siguen siendo las que calcula el motor
 * de despiece (backend/engine), que no se toca.
 *
 * Convenciones de Emergent: milímetros; cada caja es b = [x, y, z, dx, dy, dz] con la
 * esquina mínima en coordenadas locales del módulo (x ancho, y alto desde la base del
 * módulo, z fondo desde la pared); role ∈ carcass | front | back | drawer | plinth;
 * `door: true` marca las puertas abatibles (los frentes de cajón no giran).
 *
 * Coordenada «u»: posición a lo largo de la pared, en mm. Pared A: x del espacio (0 = pared B).
 * Paredes B y C: distancia desde la pared A. El módulo ocupa u ∈ [g.x, g.x + ancho].
 */

/** Cuánto se separan las piezas en la vista explotada (con el deslizador al máximo). */
export const EXPLOSION_FACTOR = 0.5;
/** Ángulo visual máximo de las puertas abiertas, si hay espacio. No es el ángulo real de la bisagra. */
export const DOOR_OPEN_DEGREES = 100;
/** Holgura que se deja entre la puerta abierta y lo que tenga al lado, en mm. */
export const DOOR_SWING_MARGIN = 2;
/** Duración de las animaciones, en segundos. */
export const ANIMATION_SECONDS = 0.45;
/** Fondo de los obstáculos sin fondo indicado (el mismo que usa el dibujo 3D). */
export const DEFAULT_OBSTACLE_DEPTH = 250;
/** Obstáculos que ocupan volumen delante de la pared (las ventanas o tomas no frenan una puerta). */
export const SOLID_OBSTACLES = ["columna", "viga"];

export const clamp01 = (v) => Math.min(1, Math.max(0, Number(v) || 0));

export const boxCenter = (b) => ({ x: b[0] + b[3] / 2, y: b[1] + b[4] / 2, z: b[2] + b[5] / 2 });

/** Centro del módulo en coordenadas locales (x ancho, y alto, z fondo incluido el frente). */
export const moduleCenter = (outer) => ({
  x: outer.width / 2,
  y: outer.height / 2,
  z: (outer.total_depth ?? outer.depth ?? 0) / 2,
});

/** Papel visual de una caja: door | front | plinth | countertop | structure. */
export const visualType = (box) => {
  if (box.role === "front") return box.door ? "door" : "front";
  if (box.role === "plinth") return "plinth";
  if (box.role === "countertop") return "countertop";
  return "structure";
};

/**
 * Ángulo máximo (grados) de una hoja de ancho `doorWidth` con `space` mm libres desde el eje de la bisagra
 * hacia afuera. Hasta 90° la hoja no pasa del plano de la bisagra; más allá, su borde libre retrocede
 * `ancho × sen(ángulo − 90°)`, así que solo puede pasar de 90° si cabe ese retroceso.
 */
export function doorMaxAngle(space, doorWidth, limit = DOOR_OPEN_DEGREES) {
  if (!(doorWidth > 0)) return Math.min(90, limit);
  const free = Math.max(0, (Number.isFinite(space) ? space : Infinity) - DOOR_SWING_MARGIN);
  const extra = (Math.asin(Math.min(1, free / doorWidth)) * 180) / Math.PI;
  return Math.min(limit, 90 + extra);
}

/**
 * Coloca una caja según las opciones de vista.
 * - Explosión: a lo ancho, el centro se aleja del centro del módulo; en alto y fondo se aleja de la base
 *   y de la pared (las piezas solo suben y salen hacia delante), así nada atraviesa el suelo ni la pared.
 * - Interior: no se dibujan puertas, frentes de cajón, zócalo ni encimera.
 * - Puertas: eje de giro en el canto más cercano al lateral del módulo (una puerta: izquierda;
 *   dos puertas: hacia afuera), en la cara trasera de la puerta. Es una convención de dibujo.
 *   El ángulo se limita con `opts.clearance` = { left, right }: mm libres más allá de cada lateral del módulo.
 *
 * Devuelve { visible, type, center, size, pivot, angleY, side, maxAngle }. `size` nunca cambia.
 */
export function placeBox(box, outer, opts = {}) {
  const b = box.b;
  const type = visualType(box);
  const mc = moduleCenter(outer);
  const c = boxCenter(b);
  const f = clamp01(opts.explosion) * EXPLOSION_FACTOR;
  // Cajón abierto: el frente y su caja avanzan juntos (+z) lo indicado en opts.drawerOffsets[índice] (mm).
  const pull = box.drawerIndex != null ? Math.max(0, Number(opts.drawerOffsets?.[box.drawerIndex]) || 0) : 0;
  const center = { x: c.x + (c.x - mc.x) * f, y: c.y * (1 + f), z: c.z * (1 + f) + pull };
  const size = { x: b[3], y: b[4], z: b[5] };
  const hiddenInInterior = type === "door" || type === "front" || type === "plinth" || type === "countertop";
  const visible = !(opts.interior && hiddenInInterior);
  if (type !== "door") return { visible, type, center, size, pivot: null, angleY: 0, side: null, maxAngle: 0 };

  const side = c.x <= mc.x ? "left" : "right";
  const pivot = {
    x: side === "left" ? center.x - size.x / 2 : center.x + size.x / 2,
    y: center.y,
    z: center.z - size.z / 2,
  };
  // Espacio desde el eje de la bisagra hasta el obstáculo (medido con el mueble ensamblado).
  const hingeX = side === "left" ? c.x - size.x / 2 : c.x + size.x / 2;
  const cl = opts.clearance || {};
  const space = side === "left" ? hingeX + (cl.left ?? Infinity) : outer.width + (cl.right ?? Infinity) - hingeX;
  const maxAngle = doorMaxAngle(space, size.x);
  const angle = (clamp01(opts.open) * maxAngle * Math.PI) / 180;
  // Hacia el frente (+Z): la bisagra izquierda gira en negativo y la derecha en positivo (Three.js).
  const angleY = angle === 0 ? 0 : side === "left" ? -angle : angle;
  return { visible, type, center, size, pivot, angleY, side, maxAngle };
}

/** Extremos [u0, u1] que ocupa un módulo a lo largo de su pared. */
export const moduleSpan = (m) => [m.x || 0, (m.x || 0) + m.outer.width];

/**
 * Desplazamiento a lo largo de la pared de cada módulo en la vista explotada, para que las piezas
 * separadas de módulos vecinos no se mezclen y ninguna pase de la pared lateral (u = 0).
 * Se calcula por pared (A, B, C), en orden de posición. Devuelve { [id]: milímetros }.
 */
export function explosionOffsets(modules, explosion) {
  const f = clamp01(explosion) * EXPLOSION_FACTOR;
  const out = {};
  const byWall = {};
  modules.forEach((m) => { (byWall[m.wall || "A"] ||= []).push(m); });
  Object.values(byWall).forEach((list) => {
    list.sort((a, b) => (a.x || 0) - (b.x || 0));
    let acc = 0;
    list.forEach((m, i) => {
      if (i > 0) acc += f * (list[i - 1].outer.width / 2 + m.outer.width / 2);
      out[m.id] = acc;
    });
    // Separado, cada módulo se ensancha f × ancho / 2 a cada lado. Si eso lo lleva más allá de la pared
    // lateral, se corre toda la fila lo justo.
    const minU = Math.min(...list.map((m) => moduleSpan(m)[0] + out[m.id] - (f * m.outer.width) / 2));
    if (minU < 0) list.forEach((m) => { out[m.id] -= minU; });
  });
  return out;
}

const overlaps = (a0, a1, b0, b1) => a0 < b1 - 0.5 && b0 < a1 - 0.5;

/**
 * Espacio libre (mm) más allá de cada lateral de cada módulo, para limitar la apertura de sus puertas.
 * Cuenta como tope: la pared lateral (u = 0; y en la pared A, también el ancho del espacio si se conoce),
 * los módulos de la misma pared que sobresalen más que el frente del módulo, y las columnas o vigas de esa
 * pared que sobresalen más que su frente. Solo si coinciden en altura. Un mueble de igual fondo al lado no
 * frena la puerta: la hoja pasa por delante de él.
 * Devuelve { [id]: { left, right } } en el sentido del módulo (left = lado de x = 0 local).
 */
export function moduleClearances(modules, space = {}) {
  const spaceH = Number(space.height) || 2400;
  const spaceW = Number(space.width) || null;
  const out = {};
  for (const m of modules) {
    const wall = m.wall || "A";
    const [u0, u1] = moduleSpan(m);
    const el = m.elevation || 0;
    const top = el + m.outer.height;
    const front = m.outer.total_depth ?? m.outer.depth;
    const stops = [];
    for (const n of modules) {
      if (n === m || (n.wall || "A") !== wall) continue;
      const nEl = n.elevation || 0;
      if ((n.outer.total_depth ?? n.outer.depth) > front + 1 && overlaps(el, top, nEl, nEl + n.outer.height)) stops.push(moduleSpan(n));
    }
    for (const o of space.obstacles || []) {
      if ((o.wall || "A") !== wall || !o.width || !SOLID_OBSTACLES.includes(o.type)) continue;
      const oy = Number(o.y) || 0;
      if ((Number(o.depth) || DEFAULT_OBSTACLE_DEPTH) > front + 1 && overlaps(el, top, oy, oy + (Number(o.height) || spaceH))) {
        stops.push([Number(o.x) || 0, (Number(o.x) || 0) + Number(o.width)]);
      }
    }
    let low = u0; // hasta la pared lateral en u = 0
    let high = wall === "A" && spaceW ? spaceW - u1 : Infinity;
    for (const [s0, s1] of stops) {
      if (s1 <= u0 + 0.5) low = Math.min(low, u0 - s1);
      else if (s0 >= u1 - 0.5) high = Math.min(high, s0 - u1);
      else if (s0 < u0) low = 0; // el tope invade el lateral izquierdo
      else high = 0;
    }
    low = Math.max(0, low);
    high = Math.max(0, high);
    // En la pared B el módulo está girado: su x local crece hacia la pared A.
    out[m.id] = wall === "B" ? { left: high, right: low } : { left: low, right: high };
  }
  return out;
}

/**
 * Estado de los cajones: el botón general abre o cierra todos (`all`) y cada cajón puede invertirse con
 * `overrides[clave]`. Al pulsar el botón general se borran los cambios individuales.
 */
export const drawerIsOpen = (key, all, overrides = {}) => (key in overrides ? !!overrides[key] : !!all);

/** Apertura objetivo de cada cajón de un módulo: { índice: 0 (cerrado) | 1 (abierto) }. */
export const drawerTargets = (g, all, overrides) =>
  Object.fromEntries((g.drawers || []).map((d) => [d.index, drawerIsOpen(d.key, all, overrides) ? 1 : 0]));

/** Recorrido en mm de cada cajón para una apertura 0..1 por cajón: { índice: mm } (lo usa placeBox). */
export const drawerOffsets = (g, fractions = {}) =>
  Object.fromEntries((g.drawers || []).map((d) => [d.index, clamp01(fractions[d.index]) * d.travel]));

/** Un paso de animación lineal de `current` hacia `target`; con duración 0 salta al final. */
export function stepToward(current, target, deltaSec, durationSec) {
  if (durationSec <= 0 || current === target) return target;
  const step = Math.max(0, deltaSec) / durationSec;
  return target > current ? Math.min(target, current + step) : Math.max(target, current - step);
}
