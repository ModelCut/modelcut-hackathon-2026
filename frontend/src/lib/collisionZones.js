/**
 * Zonas de intersección entre módulos (DEV-025). Solo lee los avisos `collision` que calcula el servidor
 * (engine/project_calc.py): no detecta nada por su cuenta ni cambia ninguna medida.
 *
 * Cada aviso trae `module_ids` (los dos módulos) y `zone` en mm, en coordenadas de su pared: x a lo largo de la
 * pared, y desde el suelo, z desde la pared. Avisos sin zona (cálculos guardados antes de DEV-025) se ignoran.
 * Limitaciones de la detección (sin ampliar): solo módulos de la misma pared, y sin puertas ni cajones abiertos.
 */

/** Zonas de los avisos de colisión que afectan a los módulos dados (p. ej. los del espacio visible). */
export function collisionZones(warnings = [], modules = []) {
  const ids = new Set(modules.map((m) => m.id));
  const out = [];
  for (const w of warnings) {
    if (w?.code !== "collision" || !w.zone || !Array.isArray(w.module_ids)) continue;
    if (!w.module_ids.every((id) => ids.has(id))) continue;
    const z = w.zone;
    const nums = ["x0", "x1", "y0", "y1", "z0", "z1"].map((k) => Number(z[k]));
    if (!nums.every(Number.isFinite)) continue;
    const [x0, x1, y0, y1, z0, z1] = nums;
    if (!(x1 > x0 && y1 > y0 && z1 > z0)) continue;
    out.push({ key: w.module_ids.join("|"), module_ids: w.module_ids, wall: z.wall || "A", x0, x1, y0, y1, z0, z1, msg: w.msg });
  }
  return out;
}

/** Zonas de una pared, sin las que afectan al módulo que se está arrastrando (su posición ya no es la del servidor). */
export const zonesForWall = (zones, wall, draggingId = null) =>
  zones.filter((z) => z.wall === wall && !(draggingId && z.module_ids.includes(draggingId)));

/** Rectángulo del alzado (2D) de una zona: { x, y, width, height } en mm, con y hacia abajo desde el techo `H`. */
export const zoneRect2D = (z, H) => ({ x: z.x0, y: H - z.y1, width: z.x1 - z.x0, height: z.y1 - z.y0 });

/** Caja de una zona para el 3D, como una caja de pieza local a un módulo ficticio colocado en su pared. */
export const zoneBox3D = (z) => ({
  placementGeom: { wall: z.wall, x: z.x0, elevation: z.y0, outer: { width: z.x1 - z.x0 } },
  size: [z.x1 - z.x0, z.y1 - z.y0, z.z1 - z.z0],
  center: [(z.x1 - z.x0) / 2, (z.y1 - z.y0) / 2, z.z0 + (z.z1 - z.z0) / 2],
});
