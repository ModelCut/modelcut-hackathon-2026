import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Sparkles, ArrowRight, Check, Plus } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { VoiceButton } from "../components/VoiceButton";
import { ClientForm } from "./Clients";
import { api, errMsg } from "../lib/api";
import { runHybrid } from "../lib/hybridAI";
import { CATEGORIES, categoryLabel } from "../lib/format";
import { t } from "../lib/i18n";
import { templateFitsSpace } from "../lib/spaceTypes";
import { withDrawerPosition } from "../lib/drawerPosition";

export default function NewQuote() {
  const nav = useNavigate();
  const [step, setStep] = useState(1);
  const [clients, setClients] = useState([]);
  const [q, setQ] = useState("");
  const [client, setClient] = useState(null);
  const [openNew, setOpenNew] = useState(false);
  const [f, setF] = useState({ name: "", category: "cocinas", description: "" });
  const [ai, setAi] = useState(null);
  const [picked, setPicked] = useState([]);
  const [busy, setBusy] = useState(false);
  const [tpls, setTpls] = useState([]);
  useEffect(() => { api.get(`/clients?q=${encodeURIComponent(q)}`).then((r) => setClients(r.data)); }, [q]);
  useEffect(() => { api.get("/catalog/templates").then((r) => setTpls(r.data.filter((tp) => tp.builtin))); }, []);

  const interpret = async () => {
    setBusy(true);
    try {
      // Solo las plantillas del tipo de mueble elegido (antes la IA podía proponer módulos de cocina en un baño).
      const fit = tpls.filter((tp) => templateFitsSpace(tp, f.category));
      const use = fit.length ? fit : tpls;
      const list = use.map((tp) => `- ${tp.id}: ${tp.name} (${tp.module.params.width}×${tp.module.params.height}×${tp.module.params.depth} mm)`).join("\n");
      const { data } = await runHybrid("interpret", { text: f.description, category: f.category, templates: list }, use.map((tp) => tp.id));
      setAi(data);
      setPicked(data.modules?.map((_, i) => i) || []);
    } catch (e) { toast.error(e.response ? errMsg(e) : e.message); }
    setBusy(false);
  };
  const create = async () => {
    setBusy(true);
    try {
      const { data: p } = await api.post("/projects", { name: f.name || `${categoryLabel(f.category)} ${client?.name || ""}`.trim(), client_id: client?.id, category: f.category, description: f.description, kind: "quote" });
      if (ai && picked.length) {
        const xs = { low: 0, wall: 0 };
        const mods = [];
        for (const i of picked) {
          const s = ai.modules[i];
          const zone = s.template === "wall" ? "wall" : "low";
          const { data: m } = await api.post("/modules/default", { template: s.template, x: xs[zone] });
          if (s.width) m.params.width = s.width;
          m.name = s.name || m.name;
          xs[zone] += m.params.width;
          mods.push(withDrawerPosition(m, s.drawer_position)); // posición de cajones pedida (si es válida)
        }
        await api.put(`/projects/${p.id}`, { spaces: [{ ...p.spaces[0], modules: mods }] });
      }
      nav(`/proyecto/${p.id}?tab=space`);
    } catch (e) { toast.error(errMsg(e)); setBusy(false); }
  };

  return (
    <div className="mx-auto max-w-3xl mc-fade space-y-6" data-testid="new-quote-wizard">
      <div className="flex gap-2">
        {["Cliente", "Qué fabricar", "Espacio y diseño"].map((l, i) => (
          <div key={l} className={`flex-1 rounded-full py-1.5 text-center text-xs ${step === i + 1 ? "bg-[var(--mc-ink)] text-white" : step > i + 1 ? "bg-[var(--mc-chestnut-soft)] text-[var(--mc-chestnut)]" : "bg-white text-slate-400"}`}>{i + 1}. {t(l)}</div>
        ))}
      </div>
      {step === 1 && (
        <div className="space-y-4">
          <h1 className="text-3xl font-bold">{t("¿Para quién es?")}</h1>
          <div className="flex gap-2">
            <Input placeholder={t("Buscar cliente existente")} value={q} onChange={(e) => setQ(e.target.value)} className="h-11 bg-white" data-testid="nq-client-search" />
            <Button variant="outline" className="h-11" onClick={() => setOpenNew(true)} data-testid="nq-new-client-btn"><Plus size={16} className="mr-1" />{t("Nuevo")}</Button>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {clients.slice(0, 8).map((c) => (
              <button key={c.id} onClick={() => { setClient(c); setStep(2); }} data-testid={`nq-client-${c.id}`} className={`mc-card p-3 text-left text-sm hover:border-[var(--mc-chestnut)] ${client?.id === c.id ? "border-[var(--mc-chestnut)]" : ""}`}>
                <p className="font-medium">{c.name}</p><p className="text-xs text-slate-500">{c.phone}</p>
              </button>
            ))}
          </div>
          <ClientForm open={openNew} onOpenChange={setOpenNew} onSaved={(c) => { setClient(c); setOpenNew(false); setStep(2); }} />
        </div>
      )}
      {step === 2 && (
        <div className="space-y-4">
          <h1 className="text-3xl font-bold">{t("¿Qué necesitas fabricar?")}</h1>
          <p className="text-sm text-slate-500">{t("Cliente")}: <b>{client?.name}</b></p>
          <div className="flex flex-wrap gap-2">
            {CATEGORIES.map(([k, l]) => (
              <button key={k} onClick={() => setF({ ...f, category: k })} data-testid={`nq-cat-${k}`} className={`rounded-full border px-3 py-1.5 text-sm ${f.category === k ? "bg-[var(--mc-ink)] text-white" : "bg-white"}`}>{t(l)}</button>
            ))}
          </div>
          <Input placeholder={t("Nombre del proyecto (opcional)")} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} className="h-11 bg-white" data-testid="nq-name-input" />
          <div className="flex gap-2">
            <textarea data-testid="nq-description-input" rows={4} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })}
              placeholder={t("Ej: Necesito fabricar una cocina de 3 metros con muebles bajos, superiores, una torre para horno y espacio para nevera.")}
              className="flex-1 rounded-xl border bg-white p-3 text-sm" />
            <VoiceButton onText={(txt) => setF((x) => ({ ...x, description: `${x.description} ${txt}`.trim() }))} testId="nq-voice-btn" />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" disabled={!f.description || busy} onClick={interpret} data-testid="nq-interpret-btn"><Sparkles size={16} className="mr-1 text-[var(--mc-orange)]" />{busy ? t("Interpretando…") : t("Recomendar módulos con IA")}</Button>
            <Button className="ml-auto rounded-full" onClick={create} disabled={busy} data-testid="nq-continue-btn">{t("Continuar al espacio")} <ArrowRight size={16} className="ml-1" /></Button>
          </div>
          {ai && (
            <div className="mc-card space-y-3 p-4" data-testid="nq-ai-result">
              <p className="text-sm">{ai.summary}</p>
              {ai.needs?.length > 0 && <p className="text-xs text-slate-600" data-testid="nq-ai-needs">{t("Necesidades")}: {ai.needs.join(" · ")}</p>}
              {ai.modules?.map((m, i) => (
                <button key={i} onClick={() => setPicked(picked.includes(i) ? picked.filter((x) => x !== i) : [...picked, i])} data-testid={`nq-ai-module-${i}`}
                  className={`flex w-full items-start gap-2 rounded-lg border p-2 text-left text-sm ${picked.includes(i) ? "border-[var(--mc-chestnut)] bg-[var(--mc-chestnut-soft)]" : ""}`}>
                  <Check size={16} className={picked.includes(i) ? "text-[var(--mc-chestnut)]" : "text-slate-300"} />
                  <span><b>{m.name}</b> {m.width ? `· ${m.width} mm` : `· ${t("ancho por definir")}`}<br /><span className="text-xs text-slate-500">{m.reason}</span></span>
                </button>
              ))}
              {[...(ai.missing_info || []), ...(ai.questions || [])].map((x, i) => <p key={i} className="text-xs text-amber-800">? {x}</p>)}
              <p className="text-[11px] text-slate-500">{t("Los módulos marcados se agregarán al diseño; podrás editarlos todos.")}</p>
            </div>
          )}
          <Button variant="ghost" onClick={() => setStep(1)}>← {t("Volver")}</Button>
        </div>
      )}
    </div>
  );
}
