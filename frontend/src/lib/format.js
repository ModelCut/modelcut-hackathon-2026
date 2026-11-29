import { getLocale, t } from "./i18n.js";

export function money(v, country) {
  const c = country || { currency: "COP", decimals: 0, locale: "es-CO" };
  try {
    return new Intl.NumberFormat(c.locale || "es-CO", { style: "currency", currency: c.currency, maximumFractionDigits: c.decimals ?? 0, minimumFractionDigits: c.decimals ?? 0 }).format(v || 0);
  } catch (e) {
    return `${c.currency} ${Math.round(v || 0)}`;
  }
}

export const mm = (v) => (v == null || v === "" ? "—" : `${Number(v).toLocaleString("es-CO", { maximumFractionDigits: 1 })} mm`);

export const STATUS = {
  borrador: "Borrador", diseno: "Diseño en progreso", cotizacion_preparacion: "Cotización en preparación", cotizacion_enviada: "Cotización enviada",
  cotizacion_aprobada: "Cotización aprobada", modificaciones: "Modificaciones solicitadas", fabricacion: "En fabricación",
  instalacion: "En instalación", finalizado: "Finalizado", archivado: "Archivado",
};

export const QSTATUS = {
  draft: "Borrador", shared: "Enlace creado", sent: "Enviada", viewed: "Visualizada", approved: "Aprobada", rejected: "Rechazada",
  changes_requested: "Cambios solicitados", superseded: "Reemplazada",
};

export const CATEGORIES = [
  ["cocinas", "Cocinas"], ["closets", "Clósets"], ["vestidores", "Vestidores"], ["banos", "Muebles de baño"], ["bibliotecas", "Bibliotecas"],
  ["escritorios", "Escritorios"], ["entretenimiento", "Centros de entretenimiento"], ["comerciales", "Muebles comerciales"],
  ["almacenamiento", "Almacenamiento"], ["personalizado", "Mobiliario personalizado"],
];

// DEV-028: fechas en el idioma de la interfaz. El dinero conserva el formato del país (money).
export const fmtDate = (s) => (s ? new Date(s).toLocaleDateString(getLocale(), { day: "2-digit", month: "short", year: "numeric" }) : "");

/** Etiquetas traducidas de estados y categorías (DEV-028). Las claves internas no cambian. */
export const statusLabel = (k) => t(STATUS[k] ?? k);
export const quoteStatusLabel = (k) => t(QSTATUS[k] ?? k);
export const categoryLabel = (k) => t(CATEGORIES.find((c) => c[0] === k)?.[1] ?? k);
