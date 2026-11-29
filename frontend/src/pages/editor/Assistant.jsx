import { useState } from "react";
import { toast } from "sonner";
import { Sparkles, Send, ScanSearch } from "lucide-react";
import { Button } from "../../components/ui/button";
import { VoiceButton } from "../../components/VoiceButton";
import { api, errMsg } from "../../lib/api";
import { getLang, sysText, t } from "../../lib/i18n";
import { formatMm } from "../../lib/pieceInfo";
import { cleanParamAction, withDrawerPosition } from "../../lib/drawerPosition";

// Parámetros que puede proponer la IA (claves internas del motor) → etiqueta para el usuario.
const PARAM_LABEL = { width: "Ancho", height: "Alto", depth: "Fondo", doors: "Puertas", drawers: "Cajones", shelves: "Estantes", plinth: "Zócalo",
  elevation: "Elevación", drawer_position: "Posición de los cajones" };
const DRAWER_VALUE = { top: "Arriba", bottom: "Abajo (altura accesible)" };

export const Assistant = ({ proj, commit }) => {
  const [msg, setMsg] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  // DEV-028c: la IA del servidor responde en el idioma de la interfaz (los valores internos no cambian).
  const call = async (path, body) => {
    setBusy(true);
    try {
      const { data } = await api.post(path, { project_id: proj.id, lang: getLang(), ...body });
      // drawer_position solo con "top" o "bottom": una acción con otro valor no se ofrece.
      setRes(data && Array.isArray(data.actions) ? { ...data, actions: data.actions.map(cleanParamAction).filter(Boolean) } : data);
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const apply = async (a, i) => {
    let spaces = proj.spaces;
    if (a.type === "set_param" || (!a.type && a.param)) {
      spaces = spaces.map((s) => ({ ...s, modules: s.modules.map((m) => (m.id === a.module_id ? { ...m, params: { ...m.params, [a.param]: a.value } } : m)) }));
    } else if (a.type === "remove_module") {
      spaces = spaces.map((s) => ({ ...s, modules: s.modules.filter((m) => m.id !== a.module_id) }));
    } else if (a.type === "add_module") {
      const { data: created } = await api.post("/modules/default", { template: a.template });
      const data = withDrawerPosition(created, a.drawer_position); // posición de cajones pedida (si es válida)
      if (a.width) data.params.width = a.width;
      data.name = a.name || data.name;
      const si = Math.max(0, spaces.findIndex((s) => s.id === a.space_id));
      data.x = spaces[si].modules.reduce((mx, m) => Math.max(mx, (m.x || 0) + (m.params?.width || 0)), 0);
      spaces = spaces.map((s, j) => (j === si ? { ...s, modules: [...s.modules, data] } : s));
    }
    commit({ spaces });
    setRes({ ...res, actions: res.actions.filter((_, j) => j !== i) });
    toast.success(t("Cambio aplicado (puedes deshacerlo)"));
  };
  const describe = (a) => {
    if (a.type === "add_module") return t("Agregar {name}", { name: a.name || a.template });
    if (a.type === "remove_module") return t("Quitar módulo");
    const value = a.param === "drawer_position" ? t(DRAWER_VALUE[a.value]) : typeof a.value === "number" ? formatMm(a.value) : a.value;
    return `${PARAM_LABEL[a.param] ? t(PARAM_LABEL[a.param]) : a.param} → ${value}`;
  };
  return (
    <div className="mc-card space-y-3 border-[var(--mc-orange)]/40 p-4" data-testid="ai-assistant">
      <div className="flex items-center gap-2"><Sparkles size={16} className="text-[var(--mc-orange)]" /><p className="text-sm font-semibold">{t("Asistente IA")}</p>
        <Button size="sm" variant="ghost" className="ml-auto" disabled={busy} onClick={() => call("/ai/review", {})} data-testid="ai-review-btn"><ScanSearch size={14} className="mr-1" />{t("Revisar diseño")}</Button>
      </div>
      <div className="flex gap-2">
        <input data-testid="ai-assistant-input" value={msg} onChange={(e) => setMsg(e.target.value)} placeholder={t("Ej: hazlo 20 cm más ancho y agrega un cajón")}
          aria-label={t("Asistente IA")} className="h-10 flex-1 rounded-lg border bg-white px-3 text-sm" onKeyDown={(e) => e.key === "Enter" && msg && call("/ai/assistant", { message: msg })} />
        <VoiceButton onText={(txt) => setMsg((m) => `${m} ${txt}`.trim())} testId="ai-assistant-voice" />
        <Button size="icon" className="rounded-full" aria-label={t("Enviar")} disabled={!msg || busy} onClick={() => call("/ai/assistant", { message: msg })} data-testid="ai-assistant-send"><Send size={16} /></Button>
      </div>
      {busy && <p className="text-xs text-slate-500">{t("Analizando…")}</p>}
      {res && (
        <div className="space-y-2 text-sm" data-testid="ai-assistant-result">
          {/* Textos generados por la IA en el idioma pedido: se muestran tal cual. */}
          {res.reply && <p>{res.reply}</p>}
          {res.issues?.map((x, i) => <p key={i} className="text-xs">• {x.msg}</p>)}
          {res.suggestions?.map((x, i) => <p key={`s${i}`} className="text-xs text-slate-600">→ {x}</p>)}
          {res.actions?.map((a, i) => (
            <div key={i} className="flex items-center gap-2 rounded-lg bg-[var(--mc-chestnut-soft)] p-2 text-xs">
              <span className="flex-1">{sysText(describe(a))}: {a.reason}</span>
              <Button size="sm" variant="outline" onClick={() => apply(a, i)} data-testid={`ai-action-apply-${i}`}>{t("Aplicar")}</Button>
            </div>
          ))}
          <p className="text-[10px] text-slate-400">{t("La IA propone; nada cambia sin tu confirmación. El motor recalcula medidas y costes.")}</p>
        </div>
      )}
    </div>
  );
};
