export const roleColors = (materials = {}, mats = {}) => {
  const c = (id) => mats[id]?.color;
  return { carcass: c(materials.carcass) || "#EDE7DF", front: c(materials.front) || c(materials.carcass) || "#F4F4F2",
    back: c(materials.back) || "#E5E1DA", drawer: c(materials.drawer) || "#EDE7DF", plinth: c(materials.carcass) || "#D6D3D1" };
};

// Puertas abatibles del motor (-door, -door2). Los frentes de cajón (-df1…) no giran en la vista 3D.
const DOOR_PART = /-door2?$/;

// Datos de la pieza que se muestran al seleccionarla en 3D. Se copian tal cual del resultado del motor
// (compute.modules[].parts); aquí no se recalcula ninguna medida.
const partInfo = (p, mats, edgebands) => ({
  id: p.id, name: p.name, function: p.function, role: p.role, qty: p.qty,
  length: p.length, width: p.width, thickness: p.thickness, cut_length: p.cut_length, cut_width: p.cut_width,
  edges: p.edges, edge_m: p.edge_m, grain: p.grain,
  material_name: mats[p.material_id]?.name || null, edgeband_name: edgebands[p.edgeband_id]?.name || null,
});

// Frentes de cajón del motor: -df1, -df2… (el número es el orden de arriba abajo).
const DRAWER_FRONT = /-df(\d+)$/;
/** Recorrido visual de un cajón abierto: 85 % del largo de la caja (el largo de la corredera). */
export const DRAWER_TRAVEL_RATIO = 0.85;
/** Alto visual de la ranura del fondo del cajón sobre la base de los laterales (convención de dibujo). */
export const DRAWER_BOTTOM_GROOVE = 10;

/**
 * Cajas 3D de las cajas de cajón. El motor calcula sus piezas (laterales `-dbs`, frente y trasera interiores `-dbf`,
 * fondo `-dbb`) con largo, ancho y espesor, pero sin posición (`visible: false`, sin cajas). Aquí se colocan detrás de
 * cada frente con una convención de dibujo, sin cambiar ninguna medida:
 * - centradas en el ancho del módulo (como el frente), de ancho exterior = ancho del fondo del cajón;
 * - centradas en el alto del frente;
 * - pegadas a la cara trasera del frente y hacia atrás tanto como su largo.
 * Cada caja lleva `illustrative: true` (posición no calculada por el motor). Si falta alguna pieza, no se dibuja.
 */
function drawerBoxes(m, mats, edgebands) {
  const find = (suffix) => m.parts.find((p) => p.id.endsWith(suffix));
  const fronts = m.parts.filter((p) => p.visible && DRAWER_FRONT.test(p.id) && p.boxes?.length)
    .sort((a, b) => Number(a.id.match(DRAWER_FRONT)[1]) - Number(b.id.match(DRAWER_FRONT)[1]));
  const sides = find("-dbs"), ends = find("-dbf"), bottom = find("-dbb");
  if (!fronts.length) return { drawers: [], boxes: [] };
  const complete = !!(sides && ends && bottom && sides.length > 0 && sides.width > 0 && sides.thickness > 0 && bottom.width > 0);
  const back = m.parts.find((p) => p.role === "back" && p.visible && p.boxes?.length);
  const backFace = back ? back.boxes[0][2] + back.boxes[0][5] : 0;
  const info = (p) => partInfo(p, mats, edgebands);
  const drawers = [], boxes = [];
  fronts.forEach((front, i) => {
    const fb = front.boxes[0];
    const key = `${m.id}~${i}`;
    if (!complete) {
      drawers.push({ index: i, key, frontId: front.id, travel: 0, complete: false, fitsDepth: true });
      return;
    }
    const bl = sides.length, bh = sides.width, dt = sides.thickness, bw = bottom.width, bt = bottom.thickness || 3;
    const cx = m.outer.width / 2, x0 = cx - bw / 2;
    const y0 = fb[1] + (fb[4] - bh) / 2;
    const z1 = fb[2], z0 = z1 - bl;
    const add = (p, copy, b) => boxes.push({ role: p.role, b, door: false, part: info(p), copy, drawerIndex: i, illustrative: true });
    add(sides, 2 * i, [x0, y0, z0, dt, bh, bl]);
    add(sides, 2 * i + 1, [x0 + bw - dt, y0, z0, dt, bh, bl]);
    add(ends, 2 * i, [x0 + dt, y0, z1 - dt, bw - 2 * dt, bh, dt]);
    add(ends, 2 * i + 1, [x0 + dt, y0, z0, bw - 2 * dt, bh, dt]);
    add(bottom, i, [x0, y0 + Math.min(DRAWER_BOTTOM_GROOVE, bh / 4), z0, bw, bt, bl]);
    drawers.push({ index: i, key, frontId: front.id, travel: Math.round(DRAWER_TRAVEL_RATIO * bl), complete: true, fitsDepth: z0 >= backFace - 1e-6 });
  });
  return { drawers, boxes };
}

/**
 * Geometría para el 2D y el 3D. `edgebands` es opcional (id → canto) y solo sirve para mostrar el nombre del canto.
 * Cada caja lleva `part` (datos de la pieza) y `copy` (número de copia), para poder seleccionarla en 3D.
 * Los frentes de cajón y las cajas de cajón llevan `drawerIndex`; `g.drawers` describe cada cajón y su recorrido.
 * La geometría guardada en cotizaciones antiguas no trae `part`: esas piezas simplemente no son seleccionables.
 */
export const toGeometry = (modules = [], mats = {}, edgebands = {}) =>
  modules.map((m) => {
    const dr = drawerBoxes(m, mats, edgebands);
    const frontIndex = Object.fromEntries(dr.drawers.map((d) => [d.frontId, d.index]));
    const boxes = m.parts.filter((p) => p.visible).flatMap((p) => {
      const part = partInfo(p, mats, edgebands);
      const drawerIndex = frontIndex[p.id];
      return p.boxes.map((b, copy) => ({ role: p.role, b, door: DOOR_PART.test(p.id), part, copy, ...(drawerIndex !== undefined ? { drawerIndex } : {}) }));
    });
    return {
      id: m.id, space_id: m.space_id, name: m.name, x: m.x || 0, wall: m.wall || "A", elevation: m.elevation || 0, outer: m.outer,
      visible: m.visible !== false, visual_only: m.visual_only, colors: roleColors(m.materials, mats),
      // Las cajas de cajón van al final, así no cambian los índices (claves de selección) de las demás piezas.
      boxes: [...boxes, ...dr.boxes], drawers: dr.drawers,
    };
  });

export const isBase = (g) => g.elevation === 0 && g.outer.height <= 1000;
