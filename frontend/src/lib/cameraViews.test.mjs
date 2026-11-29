import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { CAMERA_VIEWS, fitView, framingBounds } from "./cameraViews.js";
import { assemblyBounds } from "./pieceInfo.js";
import { toGeometry } from "./geometry.js";

const REF = JSON.parse(readFileSync(new URL("./__fixtures__/reference-projects.json", import.meta.url), "utf8"));
const S = 0.001;
const T = Math.tan((45 * Math.PI) / 360);

// Conjunto de prueba: 3 m de ancho, 2,1 m de alto, 0,6 m de fondo (mm).
const box = { min: { x: 0, y: 0, z: 0 }, max: { x: 3000, y: 2100, z: 600 }, size: { x: 3000, y: 2100, z: 600 } };
const center = [1.5, 1.05, 0.3];
const near = (a, b, eps = 1e-9) => Math.abs(a - b) < eps;

test("cuatro vistas: 3D, frente, lado y planta", () => {
  assert.deepEqual(CAMERA_VIEWS.map(([k]) => k), ["3d", "front", "side", "top"]);
});

test("todas las vistas apuntan al centro del conjunto", () => {
  for (const [v] of CAMERA_VIEWS) {
    const f = fitView(box, v, { aspect: 1.5 });
    f.target.forEach((t, i) => assert.ok(near(t, center[i]), `${v} eje ${i}`));
  }
});

test("frente: delante de la pared A, centrado, y el conjunto cabe en pantalla", () => {
  const a = 1.5;
  const f = fitView(box, "front", { aspect: a });
  assert.ok(near(f.position[0], center[0]) && near(f.position[1], center[1]));
  const dz = f.position[2] - box.max.z * S; // distancia de la cámara a la cara delantera
  assert.ok(dz > 0);
  assert.ok((box.size.y * S) / 2 / dz <= T + 1e-9); // alto
  assert.ok((box.size.x * S) / 2 / dz <= T * a + 1e-9); // ancho
});

test("lado: desde la derecha; planta: desde arriba", () => {
  const side = fitView(box, "side", { aspect: 1.5 });
  assert.ok(side.position[0] > box.max.x * S && near(side.position[1], center[1]) && near(side.position[2], center[2]));
  const top = fitView(box, "top", { aspect: 1.5 });
  assert.ok(top.position[1] > box.max.y * S && near(top.position[0], center[0]));
  assert.ok(Math.abs(top.position[2] - center[2]) < 0.01); // casi vertical (OrbitControls no admite el eje exacto)
});

test("3D: en diagonal, desde arriba a la derecha y delante", () => {
  const f = fitView(box, "3d", { aspect: 1.5 });
  assert.ok(f.position[0] > center[0] && f.position[1] > center[1] && f.position[2] > box.max.z * S);
});

test("móvil (visor estrecho): la cámara se aleja para que quepa el ancho", () => {
  const wide = fitView(box, "front", { aspect: 1.8 }).distance;
  const narrow = fitView(box, "front", { aspect: 0.5 }).distance;
  assert.ok(narrow > wide);
  const f = fitView(box, "front", { aspect: 0.5 });
  assert.ok((box.size.x * S) / 2 / (f.position[2] - box.max.z * S) <= T * 0.5 + 1e-9);
});

test("conjunto más grande, cámara más lejos; conjunto diminuto, distancia mínima", () => {
  const big = { min: box.min, max: { x: 6000, y: 2400, z: 600 }, size: { x: 6000, y: 2400, z: 600 } };
  assert.ok(fitView(big, "3d").distance > fitView(box, "3d").distance);
  const tiny = { min: { x: 0, y: 0, z: 0 }, max: { x: 1, y: 1, z: 1 }, size: { x: 1, y: 1, z: 1 } };
  assert.ok(fitView(tiny, "3d").distance > 0.3);
});

test("valores no válidos de aspecto o fov no rompen el cálculo", () => {
  for (const opts of [{ aspect: 0 }, { aspect: NaN }, { fov: 0 }, {}]) {
    fitView(box, "front", opts).position.forEach((v) => assert.ok(Number.isFinite(v)));
  }
});

test("sin módulos: se encuadra el espacio", () => {
  const b = framingBounds(null, { width: 3600, height: 2400 });
  assert.deepEqual(b.max, { x: 3600, y: 2400, z: 600 });
  assert.ok(framingBounds(null, {}).max.x > 0);
  assert.equal(framingBounds(box, {}), box);
});

test("encuadre de los proyectos de referencia: todos los módulos visibles dentro", () => {
  const pids = Object.keys(REF.projects);
  assert.ok(pids.length >= 3);
  for (const pid of pids) {
    const p = REF.projects[pid];
    const mods = toGeometry(p.modules, REF.materials, REF.edgebands).filter((g) => g.visible);
    assert.ok(mods.length > 0, pid);
    const b = assemblyBounds(mods, Number(p.space?.width) || 4000);
    const f = fitView(b, "front", { aspect: 1.6 });
    const dz = f.position[2] - b.max.z * S;
    assert.ok(dz > 0 && (b.size.y * S) / 2 / dz <= T + 1e-9 && (b.size.x * S) / 2 / dz <= T * 1.6 + 1e-9);
  }
});
