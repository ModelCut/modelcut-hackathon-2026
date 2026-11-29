import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Search, Copy, Archive, ChevronRight } from "lucide-react";
import { Input } from "../components/ui/input";
import { api } from "../lib/api";
import { STATUS, CATEGORIES, fmtDate, statusLabel } from "../lib/format";
import { t } from "../lib/i18n";

export default function Works() {
  const [sp] = useSearchParams();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState(sp.get("f") || "");
  const [cat, setCat] = useState("");
  const [items, setItems] = useState([]);
  const nav = useNavigate();
  const load = () => api.get(`/projects?q=${encodeURIComponent(q)}&status=${status}&category=${cat}`).then((r) => setItems(r.data));
  useEffect(() => { load(); }, [q, status, cat]); // eslint-disable-line react-hooks/exhaustive-deps
  const dup = async (e, p) => { e.stopPropagation(); await api.post(`/projects/${p.id}/duplicate`); toast.success(t("Duplicado")); load(); };
  const archive = async (e, p) => { e.stopPropagation(); await api.put(`/projects/${p.id}`, { status: "archivado" }); toast.success(t("Archivado")); load(); };
  return (
    <div className="mc-fade space-y-5" data-testid="works-page">
      <h1 className="text-3xl font-bold">{t("home.continue")}</h1>
      <div className="flex flex-wrap gap-2">
        <div className="relative min-w-[220px] flex-1"><Search size={16} className="absolute left-3 top-3 text-slate-400" /><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("Buscar proyecto")} className="h-10 bg-white pl-9" data-testid="works-search" /></div>
        <select value={cat} onChange={(e) => setCat(e.target.value)} className="h-10 rounded-md border bg-white px-3 text-sm" data-testid="works-category-filter">
          <option value="">{t("Todos los muebles")}</option>{CATEGORIES.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}
        </select>
      </div>
      <div className="no-scrollbar flex gap-2 overflow-x-auto">
        {[["", "Activos"], ...Object.entries(STATUS)].map(([k, l]) => (
          <button key={k} onClick={() => setStatus(k)} data-testid={`works-status-${k || "all"}`} className={`whitespace-nowrap rounded-full border px-3 py-1 text-xs ${status === k ? "bg-[var(--mc-ink)] text-white" : "bg-white"}`}>{t(l)}</button>
        ))}
      </div>
      <div className="space-y-2">
        {items.map((p) => (
          <div key={p.id} role="button" onClick={() => nav(`/proyecto/${p.id}?tab=${p.last_step || "space"}`)} data-testid={`work-row-${p.id}`} className="mc-card flex cursor-pointer items-center gap-4 p-4 hover:border-[var(--mc-chestnut)]">
            <div className="min-w-0 flex-1">
              <p className="truncate font-semibold">{p.name}</p>
              <p className="text-xs text-slate-500">{p.client_name || (p.kind === "despiece" ? t("Despiece sin cliente") : t("Sin cliente"))} · {t("{n} muebles", { n: p.modules_count })} · {fmtDate(p.updated_at)}</p>
            </div>
            <span className="hidden rounded-full bg-[var(--mc-chestnut-soft)] px-2 py-0.5 text-[11px] text-[var(--mc-chestnut)] sm:inline">{statusLabel(p.status)}</span>
            <button onClick={(e) => dup(e, p)} title={t("Duplicar")} className="p-1.5 text-slate-400 hover:text-[var(--mc-ink)]" data-testid={`work-dup-${p.id}`}><Copy size={16} /></button>
            <button onClick={(e) => archive(e, p)} title={t("Archivar")} className="p-1.5 text-slate-400 hover:text-[var(--mc-ink)]" data-testid={`work-archive-${p.id}`}><Archive size={16} /></button>
            <ChevronRight size={18} />
          </div>
        ))}
        {items.length === 0 && <p className="text-sm text-slate-500">{t("No hay trabajos con estos filtros.")}</p>}
      </div>
    </div>
  );
}
