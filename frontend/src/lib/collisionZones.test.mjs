import test from "node:test";
import assert from "node:assert/strict";
import { collisionZones, zoneBox3D, zoneRect2D, zonesForWall } from "./collisionZones.js";

const zone = { wall: "A", x0: 500, x1: 600, y0: 0, y1: 700, z0: 0, z1: 400 };
const warn = (extra = {}) => ({ level: "error", code: "collision", msg: "Colisión entre «a» y «b».", module_id: "b",
  module_ids: ["a", "b"], zone, ...extra });
const MODS = [{ id: "a" }, { id: "b" }, { id: "c" }];

test("lee la zona del aviso del servidor", () => {
  const [z] = collisionZones([warn()], MODS);
  assert.deepEqual(z, { key: "a|b", module_ids: ["a", "b"], wall: "A", x0: 500, x1: 600, y0: 0, y1: 700, z0: 0, z1: 400,
    msg: "Colisión entre «a» y «b»." });
});

test("ignora otros avisos y avisos sin zona (cálculos anteriores a DEV-025)", () => {
  const ws = [{ code: "exceeds_space", module_id: "a" }, { code: "collision", module_id: "b", msg: "x" },
    warn({ zone: undefined }), warn({ module_ids: undefined }), null];
  assert.deepEqual(collisionZones(ws, MODS), []);
  assert.deepEqual(collisionZones(undefined, undefined), []);
});

test("solo zonas cuyos dos módulos están en el espacio visible", () => {
  assert.equal(collisionZones([warn()], [{ id: "a" }]).length, 0);
  assert.equal(collisionZones([warn()], MODS).length, 1);
});

test("descarta zonas vacías o con valores no numéricos", () => {
  for (const bad of [{ ...zone, x1: 500 }, { ...zone, y1: -1 }, { ...zone, z1: 0 }, { ...zone, x0: "abc" }, { ...zone, y0: null, y1: undefined }]) {
    assert.deepEqual(collisionZones([warn({ zone: bad })], MODS), [], JSON.stringify(bad));
  }
});

test("convierte números en texto y usa la pared A por defecto", () => {
  const [z] = collisionZones([warn({ zone: { x0: "1", x1: "2", y0: "0", y1: "3", z0: "0", z1: "4" } })], MODS);
  assert.equal(z.wall, "A");
  assert.deepEqual([z.x0, z.x1, z.y1, z.z1], [1, 2, 3, 4]);
});

test("zonesForWall filtra por pared y oculta las del módulo arrastrado", () => {
  const zs = collisionZones([warn(), warn({ module_ids: ["b", "c"], zone: { ...zone, wall: "B" } })], MODS);
  assert.deepEqual(zonesForWall(zs, "A").map((z) => z.key), ["a|b"]);
  assert.deepEqual(zonesForWall(zs, "B").map((z) => z.key), ["b|c"]);
  assert.deepEqual(zonesForWall(zs, "A", "a"), []);
  assert.deepEqual(zonesForWall(zs, "A", "c").map((z) => z.key), ["a|b"]);
});

test("rectángulo 2D con y hacia abajo desde el techo", () => {
  assert.deepEqual(zoneRect2D({ ...zone, y0: 400, y1: 1100 }, 2400), { x: 500, y: 1300, width: 100, height: 700 });
});

test("caja 3D local a un módulo ficticio en la pared de la zona", () => {
  const b = zoneBox3D({ ...zone, wall: "B", y0: 400, y1: 1100, z1: 300 });
  assert.deepEqual(b.placementGeom, { wall: "B", x: 500, elevation: 400, outer: { width: 100 } });
  assert.deepEqual(b.size, [100, 700, 300]);
  assert.deepEqual(b.center, [50, 350, 150]);
});
