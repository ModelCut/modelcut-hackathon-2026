/**
 * Aptitud para fabricar, órdenes de fabricación y aprobación manual (DEV-028d). Funciones puras de presentación.
 *
 * Los motivos los calcula el backend (backend/fabrication.py, a partir del resultado del motor) y llegan en
 * `compute.fabrication` (editor) o `quote.snapshot.fabrication` (revisión de la cotización):
 * { ok, issues: [{ code, level, msg, space_id, space_name, module_id, module_name, parts }] }.
 * Aquí solo se les da formato en el idioma activo: no se decide nada sobre la fabricación.
 */
import { partName, spaceName, sysText, t, tServer } from "./i18n.js";

/** Motivo antiguo que ya no impide fabricar (decisión del 2026-11-25; ver backend/fabrication.py). */
export const UNCONFIRMED_CODE = "measurements_unconfirmed";

/**
 * Aptitud guardada en un cálculo o en la instantánea de una revisión. Cotizaciones anteriores: null (sin aviso).
 * Las revisiones guardadas antes del cambio pueden traer «medidas sin confirmar»: se quitan al leerlas.
 */
export function fabricationOf(x) {
  const f = x?.fabrication;
  if (!f || typeof f !== "object") return null;
  const issues = (f.issues || []).filter((i) => i?.code !== UNCONFIRMED_CODE);
  return { ok: issues.length === 0, issues, design_fingerprint: f.design_fingerprint || null };
}

/** ¿Hay que avisar? Solo si se conoce la aptitud y no es apta. */
export const notFabricable = (fab) => !!fab && fab.ok === false;

/** Dónde está el problema: «Cocina › Mueble bajo con puertas» (nombres predeterminados traducidos). */
export function issueWhere(issue) {
  return [issue?.space_name ? spaceName(issue.space_name) : null, issue?.module_name ? sysText(issue.module_name) : null].filter(Boolean).join(" › ");
}

/** Piezas afectadas, con el nombre del motor traducido. */
export const issueParts = (issue) => (issue?.parts || []).map((p) => partName(p));

/** Motivo en el idioma activo (mensaje del motor o del servidor). */
export const issueText = (issue) => tServer(issue?.msg || "");

/** Medios por los que el cliente puede aprobar fuera del portal (claves que guarda el servidor). */
export const APPROVAL_CHANNELS = [["whatsapp", "WhatsApp"], ["telefono", "Teléfono"], ["correo", "Correo electrónico"], ["presencial", "En persona"], ["otro", "Otro"]];
export const channelLabel = (k) => t(APPROVAL_CHANNELS.find(([c]) => c === k)?.[1] ?? k);

/** Revisión sin respuesta: se puede aprobar. Un borrador queda formalizado y congelado al aprobarlo (servidor). */
export const APPROVABLE = ["draft", "shared", "sent", "viewed", "changes_requested"];
export const canApproveManually = (q) => APPROVABLE.includes(q?.status);

/** ¿La aprobación la registró el carpintero (fuera del portal)? */
export const approvedByCarpenter = (q) => q?.response?.source === "carpenter";

/** Origen de una orden de fabricación. Las anteriores a DEV-028d no tienen `source`: vienen de una cotización. */
export const moSource = (mo) => (mo?.source === "direct" ? "direct" : "quote");

/**
 * Orden ya creada para este mismo diseño técnico (huella de piezas y ajustes de corte del servidor), venga de una
 * cotización o directa. El número de versión no sirve: sube con cualquier guardado. `quoteId`: además, la orden de esa
 * cotización (órdenes y revisiones anteriores sin huella). El servidor también impide el duplicado.
 */
export const orderFor = (mos, fingerprint, quoteId) => (mos || []).find((m) =>
  (fingerprint && m.design_fingerprint === fingerprint) || (quoteId && m.quote_id === quoteId)) || null;

/** El servidor rechazó compartir porque falta confirmar el aviso de fabricación: devuelve el detalle o null. */
export function fabricationErrorDetail(err) {
  const d = err?.response?.status === 409 ? err.response.data?.detail : null;
  return d && typeof d === "object" && d.code === "fabrication_confirmation_required" ? d : null;
}

/** Origen de la orden en texto: «Desde la cotización COT-0001 R2», «Fabricación directa (diseño de COT-0001 R1)»… */
export function moOriginText(mo) {
  if (moSource(mo) === "quote") return t("Desde la cotización aprobada {number} R{revision}", { number: mo.quote_number, revision: mo.revision });
  if (mo?.design_quote) return t("Fabricación directa, sin aprobación comercial (diseño de {number} R{revision})", { number: mo.design_quote.number, revision: mo.design_quote.revision });
  return t("Fabricación directa, sin cotización");
}

export const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/**
 * Etiquetas imprimibles de las piezas (DEV-029b, R4). Todo texto (nombres de pieza, material, módulo, proyecto, que pueden
 * venir del carpintero o de la IA) se escapa: el HTML de la ventana de impresión se ejecuta en el origen de ModelCut.
 */
export function labelsPrintHtml(parts, mats, name, { lang = "es" } = {}) {
  /* i18n-ignore-start: marcado HTML de la etiqueta; los textos visibles pasan por partName/sysText/t */
  const cells = (parts || []).flatMap((p) => Array.from({ length: Math.max(0, Math.min(Number(p.qty) || 0, 500)) }, (_, i) =>
    `<div class="l"><b>${esc(partName(p.name))}</b> ${i + 1}/${esc(p.qty)}<br/>${esc(p.cut_length)} × ${esc(p.cut_width)} × ${esc(p.thickness)}<br/>`
    + `${esc(sysText(mats?.[p.material_id]?.name) || "")}<br/><small>${esc(sysText(p.module_name))} · ${esc(p.id)}</small></div>`)).join("");
  const title = t("Etiquetas {name}", { name });
  return `<!doctype html><html lang="${esc(lang)}"><head><meta charset="utf-8"><title>${esc(title)}</title>`
    + "<style>body{font-family:monospace;font-size:11px}.g{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}.l{border:1px dashed #333;padding:6px;height:70px}</style>"
    + `</head><body><div class="g">${cells}</div><script>window.print()</script></body></html>`;
  /* i18n-ignore-end */
}
const GRAIN = { length: "↕ largo", width: "↔ ancho" };

/**
 * Página imprimible de la orden (DEV-028d), a partir de la orden guardada (GET /manufacturing/{id}): copia del diseño
 * enviada a fabricar, no el diseño editable. Los textos del carpintero se escapan; los del sistema se traducen.
 */
export function moPrintHtml(mo, { lang = "es", dateText = "" } = {}) {
  const mats = mo?.names?.materials || {};
  const edges = mo?.names?.edgebands || {};
  /* i18n-ignore-start: marcado HTML de la página imprimible; los textos visibles pasan por t(), partName o sysText */
  const rows = (mo?.parts || []).map((p) => {
    const e = p.edges || {};
    const banded = ["L1", "L2", "W1", "W2"].filter((k) => e[k]).map((k) => (k[0] === "W" ? `${t("dim.A")}${k[1]}` : k)).join(" ");
    return `<tr><td>${esc(sysText(p.module_name))}</td><td>${esc(partName(p.name))}</td><td>${esc(p.qty)}</td>`
      + `<td>${esc(p.length)} × ${esc(p.width)}</td><td>${esc(p.cut_length)} × ${esc(p.cut_width)}</td><td>${esc(p.thickness)}</td>`
      + `<td>${esc(sysText(mats[p.material_id]?.name) || "—")}</td><td>${esc(GRAIN[p.grain] ? t(GRAIN[p.grain]) : "—")}</td>`
      + `<td>${esc(banded || "—")}${edges[p.edgeband_id]?.name ? ` · ${esc(sysText(edges[p.edgeband_id].name))}` : ""}</td></tr>`;
  }).join("");
  const stages = (mo?.stages || []).map((s) => `<li>${s.done ? "☑" : "☐"} ${esc(sysText(s.name))}</li>`).join("");
  const head = [t("Módulo"), t("Pieza"), t("Cant."), t("head.finalLA"), t("head.cutLA"), t("Esp."), t("Material"), t("Veta"), t("Cantos")]
    .map((h) => `<th>${esc(h)}</th>`).join("");
  const title = t("Orden de fabricación");
  return `<!doctype html><html lang="${esc(lang)}"><head><meta charset="utf-8"><title>${esc(title)} ${esc(mo?.project_name || "")}</title>`
    + "<style>body{font-family:Arial,sans-serif;font-size:11px;margin:16px}h1{font-size:18px;margin:0 0 4px}p{margin:2px 0}"
    + "table{border-collapse:collapse;width:100%;margin-top:10px}th,td{border:1px solid #999;padding:3px 5px;text-align:left}th{background:#eee}"
    + "ul{list-style:none;padding:0;columns:3}</style></head><body>"
    + `<h1>${esc(title)}${mo?.project_name ? ` · ${esc(mo.project_name)}` : ""}</h1>`
    + `<p>${esc(moOriginText(mo))}</p>`
    + `<p>${esc(t("Versión del diseño: {version}", { version: mo?.project_version ?? "—" }))}${dateText ? ` · ${esc(dateText)}` : ""}</p>`
    + `<p>${esc(t("{parts} piezas · {boards} tableros", { parts: mo?.parts_count, boards: mo?.boards }))}</p>`
    + (mo?.parts_source === "recomputed" ? `<p>${esc(t("Despiece recalculado a partir de la copia del diseño de la orden (orden anterior a esta versión de ModelCut)."))}</p>` : "")
    + `<table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table>`
    + `<h2 style="font-size:13px;margin-top:12px">${esc(t("Etapas de producción"))}</h2><ul>${stages}</ul>`
    + "<script>window.print()</script></body></html>";
  /* i18n-ignore-end */
}
