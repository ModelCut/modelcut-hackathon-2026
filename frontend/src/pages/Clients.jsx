import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Plus, Search, Phone, Check } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { fmtDate } from "../lib/format";
import { sysText, t } from "../lib/i18n";

export const ClientForm = ({ open, onOpenChange, onSaved }) => {
  const [f, setF] = useState({ name: "", phone: "", whatsapp: "", email: "", address: "", notes: "" });
  const save = async () => {
    try {
      const { data } = await api.post("/clients", f);
      onSaved(data);
      setF({ name: "", phone: "", whatsapp: "", email: "", address: "", notes: "" });
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent data-testid="client-form-dialog">
        <DialogHeader><DialogTitle>{t("Nuevo cliente")}</DialogTitle></DialogHeader>
        <div className="grid gap-2 sm:grid-cols-2">
          {[["name", "Nombre *"], ["phone", "Teléfono"], ["whatsapp", "WhatsApp"], ["email", "Correo"], ["address", "Dirección"], ["notes", "Notas"]].map(([k, l]) => (
            <Input key={k} placeholder={t(l)} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`client-${k}-input`} />
          ))}
        </div>
        <Button onClick={save} disabled={!f.name.trim()} data-testid="client-save-btn">{t("Guardar cliente")}</Button>
      </DialogContent>
    </Dialog>
  );
};

const Tasks = () => {
  const [tasks, setTasks] = useState([]);
  const load = () => api.get("/tasks").then((r) => setTasks(r.data));
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-2" data-testid="tasks-list">
      {tasks.length === 0 && <p className="text-sm text-slate-500">{t("No hay tareas pendientes. Crea recordatorios desde la ficha del cliente.")}</p>}
      {tasks.map((task) => (
        <div key={task.id} className="mc-card flex items-center gap-3 p-3">
          <button onClick={() => api.put(`/tasks/${task.id}`, { done: true }).then(load)} className="rounded-full border p-1" data-testid={`task-done-${task.id}`}><Check size={14} /></button>
          <span className="flex-1 text-sm">{task.title}</span>
          <span className={`text-xs ${task.due_at && task.due_at < new Date().toISOString() ? "text-red-600" : "text-slate-500"}`}>{fmtDate(task.due_at)}</span>
        </div>
      ))}
    </div>
  );
};

export default function Clients() {
  const [sp, setSp] = useSearchParams();
  const view = sp.get("view") || "lista";
  const [q, setQ] = useState("");
  const [clients, setClients] = useState([]);
  const [open, setOpen] = useState(false);
  const { session } = useAuth();
  const nav = useNavigate();
  useEffect(() => { api.get(`/clients?q=${encodeURIComponent(q)}`).then((r) => setClients(r.data)); }, [q]);
  const stages = session.company.pipeline_stages;
  const move = async (c, stage) => {
    await api.put(`/clients/${c.id}`, { stage });
    setClients(clients.map((x) => (x.id === c.id ? { ...x, stage } : x)));
  };
  return (
    <div className="mc-fade space-y-5" data-testid="clients-page">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-3xl font-bold">{t("Clientes")}</h1>
        <div className="flex rounded-full bg-white p-1 text-sm">
          {[["lista", "Lista"], ["embudo", "Embudo"], ["tareas", "Tareas"]].map(([k, l]) => (
            <button key={k} data-testid={`clients-view-${k}`} onClick={() => setSp({ view: k })} className={`rounded-full px-3 py-1 ${view === k ? "bg-[var(--mc-ink)] text-white" : ""}`}>{t(l)}</button>
          ))}
        </div>
        <Button className="rounded-full" onClick={() => setOpen(true)} data-testid="new-client-btn"><Plus size={16} className="mr-1" />{t("Cliente")}</Button>
      </div>
      {view !== "tareas" && (
        <div className="relative max-w-md"><Search size={16} className="absolute left-3 top-3 text-slate-400" /><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("Buscar por nombre, teléfono o correo")} className="h-10 bg-white pl-9" data-testid="clients-search" /></div>
      )}
      {view === "lista" && (
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {clients.map((c) => (
            <button key={c.id} onClick={() => nav(`/clientes/${c.id}`)} className="mc-card p-4 text-left transition-transform hover:-translate-y-0.5" data-testid={`client-card-${c.id}`}>
              <p className="font-semibold">{c.name}</p>
              <p className="mt-1 flex items-center gap-1 text-xs text-slate-500"><Phone size={12} />{c.phone || c.whatsapp || t("Sin teléfono")}</p>
              <span className="mt-3 inline-block rounded-full bg-[var(--mc-chestnut-soft)] px-2 py-0.5 text-[11px] text-[var(--mc-chestnut)]">{sysText(c.stage)}</span>
            </button>
          ))}
          {clients.length === 0 && <p className="text-sm text-slate-500">{t("Aún no tienes clientes.")}</p>}
        </div>
      )}
      {view === "embudo" && (
        <div className="no-scrollbar -mx-4 flex gap-3 overflow-x-auto px-4 pb-4" data-testid="pipeline-board">
          {stages.map((s) => (
            <div key={s} className="w-64 shrink-0 rounded-2xl bg-white/60 p-3">
              <p className="mc-label mb-2">{sysText(s)} · {clients.filter((c) => c.stage === s).length}</p>
              <div className="space-y-2">
                {clients.filter((c) => c.stage === s).map((c) => (
                  <div key={c.id} className="mc-card p-3 text-sm">
                    <button className="font-medium hover:underline" onClick={() => nav(`/clientes/${c.id}`)}>{c.name}</button>
                    <select value={c.stage} onChange={(e) => move(c, e.target.value)} className="mt-2 w-full rounded border bg-white p-1 text-xs" data-testid={`pipeline-stage-${c.id}`}>
                      {stages.map((x) => <option key={x} value={x}>{sysText(x)}</option>)}
                    </select>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
      {view === "tareas" && <Tasks />}
      <ClientForm open={open} onOpenChange={setOpen} onSaved={(c) => { setOpen(false); nav(`/clientes/${c.id}`); }} />
    </div>
  );
}
