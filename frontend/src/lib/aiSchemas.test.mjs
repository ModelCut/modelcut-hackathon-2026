import { test } from "node:test";
import assert from "node:assert/strict";
import { SCHEMAS, toChromeSchema } from "./aiSchemas.js";

const JSON_SCHEMA_KEYS = new Set(["type", "properties", "required", "items", "enum", "description", "title", "anyOf", "minimum", "maximum", "minItems", "maxItems"]);
const TYPES = new Set(["object", "array", "string", "number", "integer", "boolean", "null"]);

function check(node, path = "$") {
  assert.equal(typeof node, "object", path);
  for (const k of Object.keys(node)) assert.ok(JSON_SCHEMA_KEYS.has(k), `${path}: palabra clave no estándar «${k}»`);
  const types = Array.isArray(node.type) ? node.type : [node.type];
  for (const t of types) assert.ok(TYPES.has(t), `${path}: tipo «${t}»`);
  if (node.properties) {
    for (const [k, v] of Object.entries(node.properties)) check(v, `${path}.${k}`);
    for (const r of node.required || []) assert.ok(r in node.properties, `${path}: required «${r}» sin propiedad`);
  }
  if (node.items) check(node.items, `${path}[]`);
  // Es JSON puro: sin instancias de clase ni funciones.
  assert.equal(Object.getPrototypeOf(node), Object.prototype, `${path}: no es un objeto JSON simple`);
}

test("los tres esquemas se convierten a JSON Schema estándar para Gemini Nano", () => {
  for (const [task, schema] of Object.entries(SCHEMAS)) {
    const js = toChromeSchema(schema);
    check(js, task);
    assert.equal(js.type, "object", task);
  }
});

test("optionalProperties del SDK se traduce a required (y no aparece en la salida)", () => {
  const space = toChromeSchema(SCHEMAS.space);
  assert.deepEqual(space.required.sort(), ["irregularities", "missing_info", "obstacles", "questions"]);
  const ob = space.properties.obstacles.items;
  assert.deepEqual(ob.required.sort(), ["label", "type"]);
  assert.deepEqual(ob.properties.type.enum, ["columna", "viga", "ventana", "puerta", "toma", "agua", "desague", "otro"]);
  assert.ok(!JSON.stringify(space).includes("optionalProperties"));
  assert.ok(!JSON.stringify(space).includes("nullable"));
  const mods = toChromeSchema(SCHEMAS.interpret).properties.modules.items;
  assert.deepEqual(mods.required.sort(), ["name", "reason", "template"]);
});

test("el esquema de la nube no cambia: se sigue usando el Schema original del SDK", () => {
  const before = JSON.stringify(SCHEMAS.space);
  toChromeSchema(SCHEMAS.space);
  assert.equal(JSON.stringify(SCHEMAS.space), before); // la conversión no modifica el original
  assert.equal(typeof SCHEMAS.space.toJSON, "function"); // sigue siendo un Schema del SDK
});

test("nullable: true se expresa como tipo con null; JSON ya convertido pasa igual", () => {
  const js = toChromeSchema({ type: "object", properties: { a: { type: "string", nullable: true, format: "x" } }, required: ["a"] });
  assert.deepEqual(js, { type: "object", properties: { a: { type: ["string", "null"] } }, required: ["a"] });
});
