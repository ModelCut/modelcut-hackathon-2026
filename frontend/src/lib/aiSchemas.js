// Esquemas de respuesta de la IA híbrida (antes definidos en hybridAI.js, sin cambios de contenido) y su conversión
// a JSON Schema estándar para Gemini Nano (Chrome Built-in AI, Prompt API `responseConstraint`).
import { Schema } from "firebase/ai";

const S = Schema;
export const SCHEMAS = {
  space: S.object({
    properties: {
      width: S.number(), height: S.number(), depth: S.number(),
      obstacles: S.array({ items: S.object({ properties: { type: S.enumString({ enum: ["columna", "viga", "ventana", "puerta", "toma", "agua", "desague", "otro"] }), label: S.string(), x: S.number(), width: S.number(), y: S.number(), height: S.number() }, optionalProperties: ["x", "width", "y", "height"] }) }),
      irregularities: S.array({ items: S.string() }), missing_info: S.array({ items: S.string() }), questions: S.array({ items: S.string() }),
    },
    optionalProperties: ["width", "height", "depth"],
  }),
  interpret: S.object({
    properties: {
      summary: S.string(), needs: S.array({ items: S.string() }),
      // drawer_position (opcional): posición de los cajones pedida o recomendada (params.drawer_position del motor).
      modules: S.array({ items: S.object({ properties: { template: S.string(), name: S.string(), width: S.number(), reason: S.string(),
        drawer_position: S.enumString({ enum: ["top", "bottom"] }) }, optionalProperties: ["width", "drawer_position"] }) }),
      missing_info: S.array({ items: S.string() }), questions: S.array({ items: S.string() }),
    },
  }),
  photo: S.object({
    properties: { description: S.string(), features: S.array({ items: S.string() }), possible_issues: S.array({ items: S.string() }), questions: S.array({ items: S.string() }) },
  }),
};

// Palabras clave de JSON Schema que se conservan para Chrome. Las propias del SDK de Firebase se descartan:
// `optionalProperties` (se traduce a `required` en toJSON), `nullable` (se traduce a un tipo "null") y `format`.
const KEEP = new Set(["type", "properties", "required", "items", "enum", "description", "title", "anyOf", "minimum", "maximum", "minItems", "maxItems"]);

function clean(node) {
  if (Array.isArray(node)) return node.map(clean);
  if (!node || typeof node !== "object") return node;
  const out = {};
  for (const [k, v] of Object.entries(node)) {
    if (!KEEP.has(k) || v === undefined) continue;
    if (k === "properties") out.properties = Object.fromEntries(Object.entries(v).map(([pk, pv]) => [pk, clean(pv)]));
    else if (k === "items" || k === "anyOf") out[k] = clean(v);
    else out[k] = Array.isArray(v) ? [...v] : v;
  }
  if (node.nullable === true && typeof out.type === "string") out.type = [out.type, "null"];
  return out;
}

/**
 * Esquema para Gemini Nano: JSON Schema estándar a partir de un Schema del SDK (`toJSON()` del SDK + limpieza).
 * El esquema de Firebase en la nube no se toca: se sigue pasando el objeto Schema original.
 */
export function toChromeSchema(schema) {
  const json = typeof schema?.toJSON === "function" ? schema.toJSON() : schema;
  return clean(JSON.parse(JSON.stringify(json)));
}
