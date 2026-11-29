import { useEffect, useState } from "react";
import { Cpu, Cloud, Download, CloudOff } from "lucide-react";
import { subscribe, checkDevice, hybridConfigured } from "../lib/hybridAI";
import { t } from "../lib/i18n";

const LABEL = {
  local: ["IA local", Cpu, "bg-green-50 text-green-800 border-green-200", "Local"],
  cloud: ["IA en la nube", Cloud, "bg-white text-slate-700", "Nube"],
  downloading: ["Descargando modelo local", Download, "bg-amber-50 text-amber-900 border-amber-200", "Descargando"],
  unavailable: ["IA no disponible", CloudOff, "bg-red-50 text-red-700 border-red-200", "Sin IA"],
};
// Valores internos del SDK y del servidor → texto para el usuario (los valores no cambian).
const SOURCE = { server: "servidor", in_cloud: "Firebase (nube)", on_device: "Gemini Nano (local)" };
const DEVICE = { available: "disponible", downloadable: "descargable", downloading: "descargando", unavailable: "no disponible", unsupported: "no compatible", unknown: "desconocido" };

export const AiSourceBadge = () => {
  const [s, setS] = useState(null);
  useEffect(() => { checkDevice(); return subscribe(setS); }, []);
  if (!s || s.state === "idle") return null;
  const [label, Icon, cls, short] = LABEL[s.state] || LABEL.cloud;
  const title = t("Origen real de la última respuesta: {source} · Gemini Nano en este navegador: {device} · Firebase AI Logic {firebase}", {
    source: s.lastSource ? t(SOURCE[s.lastSource] || s.lastSource) : "—",
    device: t(DEVICE[s.device] || s.device),
    firebase: hybridConfigured ? t("configurado") : t("no configurado (se usa el servidor)"),
  });
  return (
    <span title={title} data-testid="ai-source-badge" data-source={s.lastSource || ""} className={`flex items-center gap-1 rounded-full border px-2 py-1 text-[11px] ${cls}`}>
      <Icon size={12} /><span className="hidden sm:inline">{t(label)}{s.lastSource === "server" ? ` · ${t("servidor")}` : s.lastSource === "in_cloud" ? " · Firebase" : ""}</span><span className="sm:hidden">{t(short)}</span>{s.state === "downloading" && s.progress != null ? ` ${Math.round(s.progress * 100)}%` : ""}
    </span>
  );
};
