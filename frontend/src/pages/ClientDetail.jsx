import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { MessageCircle, Plus } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { TextField, SelectField, NumField } from "../components/Field";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { fmtDate, money, quoteStatusLabel, statusLabel } from "../lib/format";
import { sysText, t, tServer } from "../lib/i18n";

const waLink = (num, prefix) => `https://wa.me/${(num || "").replace(/\D/g, "").replace(/^(?!57|58)/, (prefix || "+57").replace("+", ""))}`;
const PAY_KINDS = [["anticipo", "Anticipo"], ["abono", "Abono"], ["saldo", "Saldo final"]];

export default function ClientDetail() {
  const { id } = useParams();
  const { session } = useAuth();
  const nav = useNavigate();
  const [c, setC] = useState(null);
  const [note, setNote] = useState("");
  const [task, setTask] = useState({ title: "", due_at: "" });
  const [pay, setPay] = useState({ amount: null, kind: "anticipo", method: "" });
  const load = () => api.get(`/clients/${id}`).then((r) => setC(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!c) return null;
  const upd = (k) => async (v) => { await api.put(`/clients/${id}`, { [k]: v }); load(); };
  const newProject = async () => {
    const { data } = await api.post("/projects", { name: t("Proyecto {name}", { name: c.name }), client_id: id });
    nav(`/proyecto/${data.id}?tab=space`);
  };
  const payKind = (k) => t(PAY_KINDS.find(([x]) => x === k)?.[1] ?? k);
  return (
    <div className="mc-fade space-y-4" data-testid="client-detail">
      <h1 className="text-3xl font-bold" data-testid="cd-title">{c.name}</h1>
    <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
      <div className="space-y-4">
        <div className="mc-card space-y-3 p-4">
          <TextField label={t("Nombre")} value={c.name} onCommit={upd("name")} testId="cd-name" />
          <div className="grid grid-cols-2 gap-2">
            <TextField label={t("Teléfono")} value={c.phone} onCommit={upd("phone")} testId="cd-phone" />
            <TextField label="WhatsApp" value={c.whatsapp} onCommit={upd("whatsapp")} testId="cd-whatsapp" />
            <TextField label={t("Correo")} value={c.email} onCommit={upd("email")} testId="cd-email" />
            <TextField label={t("Dirección")} value={c.address} onCommit={upd("address")} testId="cd-address" />
          </div>
          <TextField area label={t("Notas")} value={c.notes} onCommit={upd("notes")} testId="cd-notes" />
          <SelectField label={t("Etapa comercial")} value={c.stage} onChange={upd("stage")} options={session.company.pipeline_stages.map((s) => [s, sysText(s)])} testId="cd-stage" />
          {(c.whatsapp || c.phone) && (
            <Button variant="outline" asChild className="w-full" data-testid="cd-whatsapp-btn">
              <a href={waLink(c.whatsapp || c.phone, session.country?.phone_prefix)} target="_blank" rel="noreferrer"><MessageCircle size={16} className="mr-1" />{t("Abrir WhatsApp")}</a>
            </Button>
          )}
        </div>
        <div className="mc-card space-y-2 p-4">
          <p className="mc-label">{t("Recordatorios")}</p>
          {c.tasks.map((tk) => <p key={tk.id} className={`text-sm ${tk.done ? "line-through text-slate-400" : ""}`}>{fmtDate(tk.due_at)} · {tk.title}</p>)}
          <div className="flex gap-2">
            <Input placeholder={t("Llamar para seguimiento…")} value={task.title} onChange={(e) => setTask({ ...task, title: e.target.value })} data-testid="cd-task-title" />
            <Input type="date" className="w-40" value={task.due_at} onChange={(e) => setTask({ ...task, due_at: e.target.value })} data-testid="cd-task-date" />
            <Button size="icon" aria-label={t("Agregar recordatorio")} disabled={!task.title} onClick={async () => { await api.post("/tasks", { ...task, client_id: id }); setTask({ title: "", due_at: "" }); load(); }} data-testid="cd-task-add"><Plus size={16} /></Button>
          </div>
        </div>
        <div className="mc-card space-y-2 p-4">
          <p className="mc-label">{t("Pagos y anticipos")}</p>
          {c.payments.map((p) => <p key={p.id} className="flex justify-between text-sm"><span>{p.date} · {payKind(p.kind)} {sysText(p.method)}</span><span className="font-mono">{money(p.amount, session.country)}</span></p>)}
          <div className="grid grid-cols-[1fr_1fr_auto] items-end gap-2">
            <NumField label={t("Monto")} suffix={session.country.currency} value={pay.amount} onCommit={(v) => setPay({ ...pay, amount: v })} testId="cd-pay-amount" />
            <SelectField label={t("Tipo")} value={pay.kind} onChange={(v) => setPay({ ...pay, kind: v })} options={PAY_KINDS.map(([k, l]) => [k, t(l)])} />
            <Button disabled={!pay.amount} onClick={async () => { await api.post(`/clients/${id}/payments`, pay); setPay({ amount: null, kind: "anticipo", method: "" }); load(); }} data-testid="cd-pay-add">{t("Registrar")}</Button>
          </div>
        </div>
      </div>
      <div className="space-y-4">
        <div className="mc-card space-y-2 p-4">
          <div className="flex items-center justify-between"><p className="mc-label">{t("Proyectos")}</p><Button size="sm" onClick={newProject} data-testid="cd-new-project"><Plus size={14} className="mr-1" />{t("Proyecto")}</Button></div>
          {c.projects.map((p) => <button key={p.id} onClick={() => nav(`/proyecto/${p.id}`)} className="flex w-full justify-between rounded-lg px-2 py-1.5 text-sm hover:bg-[var(--mc-chestnut-soft)]"><span>{p.name}</span><span className="text-xs text-slate-500">{statusLabel(p.status)}</span></button>)}
          <p className="mc-label pt-2">{t("Cotizaciones")}</p>
          {c.quotes.map((q) => <button key={q.id} onClick={() => nav(`/cotizacion/${q.id}`)} className="flex w-full justify-between rounded-lg px-2 py-1.5 text-sm hover:bg-[var(--mc-chestnut-soft)]"><span>{q.number} R{q.revision} · {quoteStatusLabel(q.status)}</span><span className="font-mono">{money(q.totals?.total, session.country)}</span></button>)}
        </div>
        <div className="mc-card space-y-3 p-4">
          <p className="mc-label">{t("Historial y comunicaciones")}</p>
          <div className="flex gap-2">
            <Input placeholder={t("Registrar llamada, visita o nota…")} value={note} onChange={(e) => setNote(e.target.value)} data-testid="cd-note-input" />
            <Button disabled={!note} onClick={async () => { await api.post(`/clients/${id}/activities`, { kind: "note", text: note }); setNote(""); load(); }} data-testid="cd-note-add">{t("Agregar")}</Button>
          </div>
          <div className="space-y-2 border-l-2 border-[var(--mc-line)] pl-3" data-testid="cd-activities">
            {/* Notas del carpintero: tal cual. Textos que genera el sistema (cotización creada, etapa, pago…): traducidos. */}
            {c.activities.map((a) => <div key={a.id} className="text-sm"><span className="text-xs text-slate-400">{fmtDate(a.created_at)}</span> · {a.kind === "note" ? a.text : tServer(a.text)}</div>)}
          </div>
        </div>
      </div>
    </div>
    </div>
  );
}
