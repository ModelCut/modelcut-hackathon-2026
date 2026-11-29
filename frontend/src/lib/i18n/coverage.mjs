/**
 * Detector de textos de interfaz sin traducir (DEV-028b). Solo lectura: analiza el código fuente, no lo cambia.
 *
 * Usa @babel/parser, que ya viene instalado con las herramientas de Create React App (no es una dependencia nueva).
 * Reglas (cada hallazgo indica archivo, línea, regla y texto):
 * - jsx-text: texto JSX con palabras fuera de {t(...)}.
 * - attr: atributo visible (placeholder, title, aria-label, label…) con texto literal.
 * - direct: texto que se muestra tal cual (hijo JSX, atributo visible, toast, confirm, alert, new Error) sin pasar por t().
 * - dict: texto con aspecto de interfaz que no existe como clave en el diccionario inglés (p. ej. listas de etiquetas
 *   que luego se traducen con t(variable)).
 * Lo que no se puede ver aquí (un texto guardado en una variable y mostrado sin t()) lo detecta el pseudoidioma de
 * desarrollo (lib/i18n.js) durante la revisión manual.
 *
 * Uso como informe: node src/lib/i18n/coverage.mjs [--all]
 */
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { EN } from "./en.js";

const require = createRequire(import.meta.url);
const SRC = fileURLToPath(new URL("../../", import.meta.url));

/** Archivos excluidos, con su motivo. */
export const EXCLUDED = {
  "lib/i18n.js": "núcleo de i18n: nombres de idioma en su propio idioma",
  "lib/aiDiagnostics.js": "solo consola de desarrollo (NODE_ENV=development), no es interfaz",
  "constants/testIds/index.js": "identificadores de prueba",
};
const EXCLUDED_DIRS = ["lib/i18n/"];

/** Textos que no se traducen (marcas, siglas, unidades, nombres propios), con su motivo implícito. */
export const ALLOW = new Set([
  "ModelCut", "WhatsApp", "Google", "Gemini", "Gemini Nano", "Firebase", "Chrome", "Excel", "CSV", "PDF", "COP", "USD", "IVA",
  "3D", "2D", "mm", "m", "cm", "kg", "ES", "EN", "OK", "Colombia", "Venezuela", "Español", "English", "Nequi", "Daviplata", "Zelle",
  "L1", "L2", "A1", "A2", "W1", "W2", "R", "x", "×", "·", "—", "→", "←", "%",
]);

const UI_ATTRS = new Set(["placeholder", "title", "aria-label", "alt", "label", "hint", "description", "subtitle", "tooltip", "confirmText",
  "emptyText", "message", "heading", "caption", "suffix", "summary", "aria-description", "aria-valuetext", "aria-roledescription", "allowEmpty"]);
const SKIP_CALLEES = new Set(["t", "tServer", "sysText", "require", "fetch", "RegExp", "Date", "cn", "clsx", "twMerge", "cva", "Intl",
  "querySelector", "querySelectorAll", "getElementById", "addEventListener", "removeEventListener", "setAttribute", "getAttribute",
  "getItem", "setItem", "removeItem", "includes", "startsWith", "endsWith", "split", "join", "replace", "replaceAll", "match", "test",
  "indexOf", "padStart", "padEnd", "toLocaleString", "toLocaleDateString", "localeCompare", "dispatchEvent", "Event", "get", "post", "put",
  "delete", "patch", "log", "warn", "error", "info", "debug", "has", "add", "createElement", "open", "matchMedia", "useState",
  "diag", "partName", "partFunction", "spaceName"]); // diag: consola de desarrollo (aiDiagnostics.js)
const DIRECT_CALLEES = new Set(["confirm", "alert", "prompt"]);
const TOAST = new Set(["success", "error", "info", "warning", "message", "loading"]);

const LETTERS = /[A-Za-zÀ-ÿ]{2,}/;
const SPANISH = /[áéíóúñÁÉÍÓÚÑ¿¡]/;
const classLike = (s) => {
  const toks = s.trim().split(/\s+/).map((tk) => tk.replace(/\[[^\]]*\]/g, "[]")); // valores arbitrarios de Tailwind: [#92400E]
  return toks.every((tk) => /^[!-]?[a-z0-9@[\]().%#/:_,'=&>*+~-]+$/.test(tk)) && toks.some((tk) => /[-:[\]]|\d/.test(tk));
};
const codeLike = (s) => /^[a-z0-9_.:/#?=&%@+-]+$/i.test(s) && !/\s/.test(s) && !/^[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+[.:…!?]?$/.test(s);

/** ¿Parece un texto de interfaz? (prosa en español o una etiqueta en mayúscula inicial). */
export function isProse(raw) {
  const s = String(raw ?? "").replace(/\{x\}/g, " ").replace(/\s+/g, " ").trim(); // {x}: valor de una plantilla `${…}`
  if (!s || !LETTERS.test(s) || ALLOW.has(s)) return false;
  if (/^(https?:|mailto:|tel:|\/|\.\/|#|data:)/.test(s)) return false;
  if (classLike(s) || codeLike(s)) return false;
  if (SPANISH.test(s)) return true;
  const words = s.split(" ").filter((w) => LETTERS.test(w));
  if (words.length >= 2) return true;
  return /^[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+[.:…!?]?$/.test(s);
}

const textOfJsx = (v) => v.replace(/\s+/g, " ").trim();
const jsxTextIsUi = (s) => {
  if (!s) return false;
  const words = s.split(/[\s·•|/()[\]{}:;,.!?¿¡«»"'“”…→←×+=*-]+/).filter((w) => /[A-Za-zÀ-ÿ]{2,}/.test(w));
  return words.some((w) => !ALLOW.has(w));
};

const tplText = (node) => node.quasis.map((q) => q.value.cooked ?? q.value.raw).join("{x}");

function walk(node, parents, visit) {
  if (!node || typeof node.type !== "string") return;
  visit(node, parents);
  parents.push(node);
  for (const key of Object.keys(node)) {
    if (key === "loc" || key === "start" || key === "end" || key === "leadingComments" || key === "trailingComments" || key === "extra") continue;
    const v = node[key];
    if (Array.isArray(v)) v.forEach((c) => c && typeof c.type === "string" && walk(c, parents, visit));
    else if (v && typeof v.type === "string") walk(v, parents, visit);
  }
  parents.pop();
}

const calleeName = (c) => (c?.type === "Identifier" ? c.name : c?.type === "MemberExpression" && !c.computed ? c.property.name : null);
const attrName = (a) => (a?.name?.type === "JSXIdentifier" ? a.name.name : a?.name?.type === "JSXNamespacedName" ? `${a.name.namespace.name}:${a.name.name.name}` : null);

/** Contexto de un literal: "skip" (no es interfaz o ya pasa por t()), "direct" (se muestra tal cual) o "other". */
function context(node, parents) {
  let child = node;
  for (let i = parents.length - 1; i >= 0; i--) {
    const p = parents[i];
    switch (p.type) {
      case "ImportDeclaration": case "ExportNamedDeclaration": case "ExportAllDeclaration": case "TSLiteralType": return "skip";
      case "ObjectProperty": if (p.key === child && !p.computed) return "skip"; return "other";
      case "MemberExpression": case "OptionalMemberExpression": return p.property === child ? "skip" : "other";
      case "BinaryExpression": if (["===", "!==", "==", "!=", "in", "instanceof"].includes(p.operator)) return "skip"; return "other";
      case "SwitchCase": return "skip";
      case "AssignmentExpression": // X.displayName = "Nombre" (nombre del componente para las herramientas de React)
        if (p.left?.type === "MemberExpression" && p.left.property?.name === "displayName") return "skip";
        return "other";
      case "CallExpression": case "OptionalCallExpression": case "NewExpression": {
        if (p.callee === child) return "skip";
        const n = calleeName(p.callee);
        if (p.type === "NewExpression" && n === "Error") return "direct";
        if (p.callee?.type === "MemberExpression" && p.callee.object?.name === "toast" && TOAST.has(n)) return "direct";
        if (n === "toast") return "direct";
        if (n && DIRECT_CALLEES.has(n)) return "direct";
        if (n && SKIP_CALLEES.has(n)) return "skip";
        return "other";
      }
      case "ConditionalExpression": if (p.test === child) return "skip"; break;
      case "LogicalExpression": case "SequenceExpression": case "ParenthesizedExpression": case "TemplateLiteral": break;
      case "JSXExpressionContainer": {
        const gp = parents[i - 1];
        if (gp?.type === "JSXAttribute") return UI_ATTRS.has(attrName(gp)) ? "direct" : "skip";
        return "direct";
      }
      case "JSXAttribute": return UI_ATTRS.has(attrName(p)) ? "direct" : "skip";
      default: return "other";
    }
    child = p;
  }
  return "other";
}

export function scanSource(code, file = "") {
  const found = [];
  let ast;
  try {
    ast = require("@babel/parser").parse(code, { sourceType: "module", plugins: ["jsx"], errorRecovery: true });
  } catch (e) {
    return [{ file, line: 0, rule: "parse", text: String(e.message).slice(0, 120) }];
  }
  // Excepción justificada: un comentario «i18n-ignore: motivo» en la misma línea o en la anterior.
  // Bloque: «i18n-ignore-start: motivo» … «i18n-ignore-end» (p. ej. instrucciones para el modelo de IA).
  const ignored = new Set();
  let blockStart = null;
  for (const c of ast.comments || []) {
    if (/i18n-ignore-start:\s*\S/.test(c.value)) { blockStart = c.loc.start.line; continue; }
    if (/i18n-ignore-end/.test(c.value) && blockStart !== null) {
      for (let l = blockStart; l <= c.loc.end.line; l++) ignored.add(l);
      blockStart = null;
      continue;
    }
    if (/i18n-ignore:\s*\S/.test(c.value)) { ignored.add(c.loc.end.line); ignored.add(c.loc.end.line + 1); }
  }
  const add = (node, rule, text) => {
    const line = node.loc?.start.line ?? 0;
    if (!ignored.has(line)) found.push({ file, line, rule, text: String(text).slice(0, 140) });
  };
  walk(ast.program, [], (node, parents) => {
    if (node.type === "JSXText") {
      const s = textOfJsx(node.value);
      if (jsxTextIsUi(s)) add(node, "jsx-text", s);
      return;
    }
    if (node.type === "JSXAttribute" && node.value?.type === "StringLiteral" && UI_ATTRS.has(attrName(node))) {
      if (jsxTextIsUi(node.value.value) && isProse(node.value.value)) add(node, "attr", `${attrName(node)}="${node.value.value}"`);
      return;
    }
    if (node.type !== "StringLiteral" && node.type !== "TemplateLiteral") return;
    const parent = parents[parents.length - 1];
    if (parent?.type === "JSXAttribute") return; // ya cubierto arriba (atributos visibles) o no es interfaz
    if (node.type === "StringLiteral" && parent?.type === "TemplateLiteral") return;
    const text = node.type === "StringLiteral" ? node.value : tplText(node);
    if (!isProse(text)) return;
    const ctx = context(node, parents);
    if (ctx === "skip") return;
    if (ctx === "direct") { add(node, "direct", text); return; }
    if (node.type === "TemplateLiteral") { add(node, "direct", text); return; } // un texto armado con valores debe usar t("… {x}", {x})
    if (EN[text] === undefined) add(node, "dict", text);
  });
  return found;
}

function listFiles(dir) {
  const out = [];
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) { if (name !== "node_modules") out.push(...listFiles(p)); }
    else if (/\.(js|jsx)$/.test(name) && !/\.test\.m?js$/.test(name)) out.push(p);
  }
  return out;
}

export const relPath = (p) => relative(SRC, p).split(sep).join("/");

/** Analiza todo src/ (salvo exclusiones). Devuelve { findings, byFile, files }. */
export function scanAll() {
  const files = listFiles(SRC).filter((p) => {
    const r = relPath(p);
    return !EXCLUDED[r] && !EXCLUDED_DIRS.some((d) => r.startsWith(d));
  });
  const findings = files.flatMap((p) => scanSource(readFileSync(p, "utf8"), relPath(p)));
  const byFile = {};
  for (const f of findings) byFile[f.file] = (byFile[f.file] || 0) + 1;
  return { findings, byFile, files: files.map(relPath) };
}

export const BASELINE_FILE = fileURLToPath(new URL("./coverage-baseline.json", import.meta.url));

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const { findings, byFile } = scanAll();
  const all = process.argv.includes("--all");
  const rows = Object.entries(byFile).sort((a, b) => b[1] - a[1]);
  console.log(`Textos sin traducir: ${findings.length} en ${rows.length} archivos`);
  for (const [f, n] of rows) console.log(`${String(n).padStart(5)}  ${f}`);
  if (all) for (const x of findings) console.log(`${x.file}:${x.line}  [${x.rule}]  ${x.text}`);
  // --write-baseline: guarda el recuento actual como máximo permitido (solo al cerrar una etapa; el recuento no puede subir).
  if (process.argv.includes("--write-baseline")) {
    const { writeFileSync } = await import("node:fs");
    const files = Object.fromEntries(rows.sort((a, b) => a[0].localeCompare(b[0])));
    writeFileSync(BASELINE_FILE, JSON.stringify({ note: "DEV-028: textos de interfaz pendientes por archivo. Solo puede bajar; al cerrar DEV-028e debe quedar vacío.", total: findings.length, files }, null, 2) + "\n");
    console.log(`Referencia guardada: ${BASELINE_FILE}`);
  }
}
