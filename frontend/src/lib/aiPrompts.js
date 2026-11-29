/**
 * Instrucciones para la IA híbrida del navegador (Gemini Nano / Gemini en Firebase). DEV-028c.
 * Módulo puro (sin Firebase ni React) para poder probarlo con `node --test`.
 *
 * - Las instrucciones son las mismas en ES y en EN: solo cambia la frase de idioma de los textos de la respuesta.
 *   Las claves del JSON, los valores de `type` y las claves de plantilla no cambian nunca.
 * - El texto del carpintero puede estar en español o en inglés, sea cual sea el idioma de la interfaz.
 * - Espacio: las medidas con unidad explícita se convierten aquí a mm de forma determinista (measureParse.js) y se
 *   pasan al modelo ya convertidas. Después, reconcileSpace() comprueba la respuesta contra esas mismas medidas.
 * Estos textos no son interfaz: no se traducen con t().
 */
import { explicitMeasures } from "./measureParse.js";

/* i18n-ignore-start: instrucciones del modelo (no son interfaz) */
export const LANGUAGE_SENTENCE = {
  es: "Escribe los textos de la respuesta en español.",
  en: "Write the response texts in English.",
};
const langSentence = (lang) => LANGUAGE_SENTENCE[lang] || LANGUAGE_SENTENCE.es;

const COMMON = "Eres el asistente técnico de ModelCut para carpinteros. Responde solo con el JSON pedido; "
  + "las claves del JSON, los valores de type y las claves de plantilla se mantienen exactamente como se piden. "
  + "Nunca inventes medidas, precios ni referencias. Si falta información, indícalo en missing_info.";

export const UNITS_RULE = "El texto puede estar en español o en inglés. Devuelve todas las medidas en milímetros (mm): "
  + "1 m = 1000 mm y 1 cm = 10 mm. m = metro(s) = meter(s) = metre(s); cm = centímetro(s) = centimeter(s); "
  + "mm = milímetro(s) = millimeter(s). El separador decimal puede ser coma o punto: «3,20 m» y «3.20 m» son 3200 mm.";

// Posición de los cajones (igual que backend/routes/ai.py, DRAWER_RULE). La IA solo la propone; el carpintero la aplica.
export const DRAWER_RULE = "Posición de los cajones (gavetas): en clósets van abajo, a altura accesible (drawer_position \"bottom\"); en muebles "
  + "bajos de cocina, arriba (\"top\"). Si el usuario pide expresamente otra posición, usa la que pide. En los demás casos "
  + "omite drawer_position (se usa la posición predeterminada del módulo).";

const fmtMm = (v) => String(v);

/** Lista determinista de medidas con unidad del texto, ya en mm, para el prompt. */
export function measuresLine(text) {
  const list = explicitMeasures(text);
  if (!list.length) return "Medidas con unidad detectadas en el texto: ninguna. No conviertas números sin unidad: déjalos en null y pregunta la unidad en questions.";
  return `Medidas con unidad detectadas en el texto (ya convertidas a mm; usa estos valores tal cual): ${list.map((m) => `«${m.raw}» = ${fmtMm(m.mm)} mm`).join("; ")}.`;
}

const TASKS = {
  space: (p) => [
    "Tarea: estructura esta descripción de un espacio.",
    UNITS_RULE,
    measuresLine(p.text),
    "x se mide desde la esquina izquierda; y, desde el suelo. Deja en null los valores que no se dijeron explícitamente.",
    `Texto: "${p.text || ""}"`,
  ],
  interpret: (p) => [
    "Tarea: identifica las necesidades del cliente y recomienda módulos SOLO de esta lista de plantillas (usa la clave exacta en template):",
    p.templates || "",
    `Categoría: ${p.category || "sin definir"}.`,
    UNITS_RULE,
    "Incluye width solo si el usuario dio medidas suficientes.",
    DRAWER_RULE,
    `Solicitud: "${p.text || ""}"`,
  ],
  photo: (p) => [
    "Tarea: analiza esta fotografía del espacio donde se instalará mobiliario. NO estimes medidas numéricas.",
    `Nota: ${p.note || ""}`,
  ],
};
/* i18n-ignore-end */

/** Prompt completo de la tarea: reglas comunes + frase de idioma + tarea. `lang` = idioma de la interfaz. */
export function buildPrompt(task, payload = {}, lang = "es") {
  const body = TASKS[task];
  if (!body) throw new Error(`unknown task ${task}`); // i18n-ignore: error interno de programación
  return [`${COMMON} ${langSentence(lang)}`, ...body(payload)].join("\n");
}
