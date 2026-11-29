import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Link2, MessageCircle, FileDown, GitBranch, RefreshCw, Ban, Sparkles, Factory, ChevronLeft, BadgeCheck } from "lucide-react";
import { Button } from "../components/ui/button";
import { Switch } from "../components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../components/ui/dialog";
import { TextField, NumField, SelectField } from "../components/Field";
import { FabricationIssues } from "../components/FabricationIssues";
import { ManufacturingOrders } from "../components/ManufacturingOrders";
import { APPROVAL_CHANNELS, approvedByCarpenter, canApproveManually, channelLabel, fabricationErrorDetail, fabricationOf,
  notFabricable, orderFor } from "../lib/fabrication";
import { api, API, errMsg } from "../lib/api";
import { costLabel, getLang, sysText, t } from "../lib/i18n";
import { useAuth } from "../lib/auth";
import { money, quoteStatusLabel, fmtDate } from "../lib/format";
import { localizeItemDetail } from "../lib/portalViewer";
import { nextStep, priceErrorDetail, reasonLabel, statusSummary } from "../lib/priceCheck";

const VIS = [["item_detail", "Detalle de cada mueble"], ["materials", "Materiales"], ["drawing_2d", "Boceto 2D"], ["model_3d", "Modelo 3D interactivo"]];

// DEV-028d: eventos del historial (claves internas que guarda el servidor) → texto en el idioma activo.
// Una clave desconocida se muestra tal cual.
const EVENTS = {
  created: "Cotización creada", revision_created: "Revisión creada a partir de R{from}", link_created: "Enlace privado creado",
  link_revoked: "Enlace revocado", link_revoked_by_revision: "Enlace revocado por una nueva revisión", sent_confirmed: "Envío confirmado",
  price_incomplete_confirmed: "Precios incompletos confirmados", viewed: "Vista por el cliente", client_approve: "El cliente aprobó",
  client_reject: "El cliente rechazó", client_changes: "El cliente solicitó cambios", client_comment: "El cliente comentó",
  approved_manual: "Aprobación registrada por el carpintero", fabrication_warning_confirmed: "Aviso de fabricación confirmado",
};
// Canal del historial: los de la aprobación manual con su etiqueta; los demás («whatsapp», «otro»), como antes.
const channelText = (c) => (APPROVAL_CHANNELS.some(([k]) => k === c) ? channelLabel(c) : t(c));
const eventLabel = (h) => (EVENTS[h.event] ? t(EVENTS[h.event], { from: h.from }) : h.event);

export default function QuoteView() {
  const { id } = useParams();
  const nav = useNavigate();
  const { session } = useAuth();
  const [q, setQ] = useState(null);
  const [client, setClient] = useState(null);
  const [askSent, setAskSent] = useState(null);
  const [mos, setMos] = useState([]);
  const [check, setCheck] = useState(null);
  const [priceDlg, setPriceDlg] = useState(null); // { mode: "blocked" | "confirm", check, run, opensWindow }
  const [ack, setAck] = useState(false);
  const [fabDlg, setFabDlg] = useState(null); // { run, opensWindow, issues }
  const [fabAck, setFabAck] = useState(false);
  const [approveDlg, setApproveDlg] = useState(null); // { channel, name, note, ack }
  const [busy, setBusy] = useState(false);
  const [moDlg, setMoDlg] = useState(false);
  const [focusId, setFocusId] = useState(null);
  const loadCheck = async () => { const { data } = await api.get(`/quotes/${id}/price-check`); setCheck(data); return data; };
  const load = async () => {
    const { data } = await api.get(`/quotes/${id}`);
    setQ(data);
    loadCheck().catch(() => setCheck(null));
    if (data.client_id) api.get(`/clients/${data.client_id}`).then((r) => setClient(r.data)).catch(() => {});
    api.get(`/projects/${data.project_id}/manufacturing`).then((r) => setMos(r.data)).catch(() => {});
  };
  useEffect(() => { load().catch((e) => toast.error(errMsg(e))); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!q) return null;
  const draft = q.status === "draft";
  // Fase 8C: si el backend rechaza por precios (comprobación desactualizada), se muestra el diálogo correspondiente.
  const showPriceError = (e, run, opensWindow) => {
    // DEV-028d: el servidor pide confirmar el aviso de fabricación (p. ej. la revisión cambió en otra pestaña).
    const fd = fabricationErrorDetail(e);
    if (fd) { setFabAck(false); setFabDlg({ run, opensWindow, issues: fd.issues || [] }); return true; }
    const d = priceErrorDetail(e);
    if (!d) return false;
    loadCheck().catch(() => {});
    setAck(false);
    setPriceDlg({ mode: d.code === "price_blocked" ? "blocked" : "confirm", check: { blocking: d.blocking || [], incomplete: d.incomplete || [], fingerprint: d.fingerprint }, run, opensWindow });
    return true;
  };
  const act = async (fn, ok) => { try { const r = await fn(); if (r?.data?.id && r.data.id !== q.id) nav(`/cotizacion/${r.data.id}`); else await load(); ok && toast.success(ok); } catch (e) { if (!showPriceError(e, () => act(fn, ok))) toast.error(errMsg(e)); } };
  // DEV-028d: aptitud para fabricar de esta revisión (instantánea). Compartir una revisión no apta exige confirmarlo
  // una vez (el servidor lo comprueba igual); la orden de fabricación sigue exigiendo un diseño apto.
  const fab = fabricationOf(q.snapshot);
  const needsFabAck = notFabricable(fab) && !q.fabrication_ack;
  const priceGuard = (run, opensWindow = false, win = null) => {
    const step = nextStep(check);
    if (step === "proceed") return run(win);
    win?.close();
    setAck(false);
    setPriceDlg({ mode: step === "blocked" ? "blocked" : "confirm", check, run, opensWindow });
  };
  // Envío, enlace y exportación pasan por aquí: primero el aviso de fabricación (si hace falta) y después los precios.
  // Sin avisos se ejecuta directo (sin preguntar).
  const guarded = (run, opensWindow = false) => {
    if (needsFabAck) { setFabAck(false); setFabDlg({ run, opensWindow, issues: fab.issues || [] }); return; }
    priceGuard(run, opensWindow);
  };
  const confirmFabAndRun = async () => {
    const dlg = fabDlg;
    // Ventana abierta en el clic (PDF) solo si después no hace falta el diálogo de precios.
    const win = dlg.opensWindow && nextStep(check) === "proceed" ? window.open("", "_blank") : null;
    try {
      const { data } = await api.post(`/quotes/${id}/fabrication-confirm`, { acknowledged: true });
      setQ(data);
      setFabDlg(null);
      await priceGuard(dlg.run, dlg.opensWindow, win);
    } catch (e) {
      win?.close();
      toast.error(errMsg(e));
    }
  };
  // DEV-028d: orden ya creada para el diseño de esta revisión (desde cualquier recorrido) y creación sin duplicados.
  const existingMo = orderFor(mos, fab?.design_fingerprint, id);
  const createMo = async (body) => {
    if (busy) return;
    setBusy(true);
    let created = null;
    try {
      created = (await api.post(`/projects/${q.project_id}/manufacturing`, body)).data;
      setMoDlg(false);
      toast.success(t("Orden de fabricación creada"));
    } catch (e) { toast.error(errMsg(e)); }
    await load().catch(() => {});
    if (created?.id) setFocusId(created.id); // se desplaza hasta la orden creada (ManufacturingOrders)
    setBusy(false);
  };
  // DEV-028d: aprobación que el cliente dio fuera del portal, registrada por el carpintero.
  const sendApproval = async (payload) => {
    if (busy) return;
    setBusy(true);
    try {
      await api.post(`/quotes/${id}/approve-manual`, payload);
      setApproveDlg(null);
      toast.success(t("Aprobación registrada"));
      await load();
    } catch (e) {
      if (showPriceError(e, () => sendApproval(payload))) setApproveDlg(null);
      else toast.error(errMsg(e));
    }
    setBusy(false);
  };
  const confirmAndRun = async () => {
    const dlg = priceDlg;
    const win = dlg.opensWindow ? window.open("", "_blank") : null; // abierto en el clic para que no lo bloquee el navegador
    try {
      const { data } = await api.post(`/quotes/${id}/price-confirm`, { fingerprint: dlg.check.fingerprint, acknowledged: true });
      setCheck(data);
      setPriceDlg(null);
      await dlg.run(win);
    } catch (e) {
      win?.close();
      if (!showPriceError(e, dlg.run, dlg.opensWindow)) toast.error(errMsg(e));
    }
  };
  const upd = (k) => (v) => act(() => api.put(`/quotes/${id}`, { [k]: v }));
  const link = q.portal_token ? `${window.location.origin}/p/${q.portal_token}` : null;
  const ensureLink = async () => (q.portal_token ? link : `${window.location.origin}/p/${(await api.post(`/quotes/${id}/share`)).data.portal_token}`);
  const copyLinkRaw = async () => {
    try { const l = await ensureLink(); await navigator.clipboard?.writeText(l).catch(() => {}); toast.success(t("Enlace privado copiado")); load(); }
    catch (e) { if (!showPriceError(e, copyLinkRaw)) toast.error(errMsg(e)); }
  };
  const whatsappRaw = async () => {
    try {
      const l = await ensureLink();
      const num = (client?.whatsapp || client?.phone || "").replace(/\D/g, "");
      // DEV-028: el mensaje va en el idioma del carpintero (el de su interfaz); nombres y enlace tal cual.
      const text = t("Hola {name}, te comparto la cotización {number} de {company}: {link}", { name: client?.name || "", number: q.number, company: session.company.name, link: l });
      window.open(`https://wa.me/${num}?text=${encodeURIComponent(text)}`, "_blank");
      setAskSent("whatsapp");
      load();
    } catch (e) { if (!showPriceError(e, whatsappRaw)) toast.error(errMsg(e)); }
  };
  const pdfUrl = `${API}/quotes/${id}/pdf?lang=${getLang()}`; // DEV-028: PDF en el idioma de la interfaz
  // El backend valida también el PDF (409 si no procede); se abre solo cuando la comprobación lo permite.
  const openPdf = (win) => { if (win) win.location.href = pdfUrl; else window.open(pdfUrl, "_blank", "noreferrer"); };
  const copyLink = () => guarded(copyLinkRaw);
  const whatsapp = () => guarded(whatsappRaw);
  const markSent = (channel) => guarded(() => act(() => api.post(`/quotes/${id}/mark-sent`, { channel }), t("Marcada como enviada")));
  const priceSummary = statusSummary(check);
  const fixHint = draft ? t("Corrige los precios en el catálogo o en los costes del proyecto y pulsa «Actualizar desde el diseño».")
    : t("Corrige los precios en el catálogo o en los costes del proyecto y crea una nueva revisión.");
  // DEV-028: el texto propuesto por la IA se redacta en el idioma de la interfaz.
  const aiText = () => act(async () => { const { data } = await api.post("/ai/quote-text", { project_id: q.project_id, lang: getLang() }); await api.put(`/quotes/${id}`, { intro: data.text }); }, t("Texto propuesto por IA: revísalo"));
  return (
    <div className="mc-fade grid gap-4 lg:grid-cols-[1fr_340px]" data-testid="quote-view">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-3xl font-bold" data-testid="quote-number">{q.number} · R{q.revision}</h1>
          <span className="rounded-full bg-[var(--mc-ink)] px-3 py-1 text-xs text-white" data-testid="quote-status">{quoteStatusLabel(q.status)}</span>
          {q.requires_reapproval && <span className="rounded-full bg-amber-100 px-3 py-1 text-xs text-amber-900">{t("Requiere nueva aprobación")}</span>}
          <button className="text-sm text-[var(--mc-chestnut)] hover:underline" onClick={() => nav(`/proyecto/${q.project_id}?tab=design`)} data-testid="quote-open-project">{t("Abrir diseño")}</button>
        </div>
        {!draft && <p className="rounded-lg bg-slate-100 p-3 text-sm" data-testid="quote-locked-note">{t("Esta revisión ya fue compartida y no se modifica. Para cambios crea una nueva revisión.")}</p>}
        <FabricationIssues fab={fab} testId="quote-fabrication-issues"
          note={draft ? t("Puedes compartir esta revisión confirmando el aviso. Para fabricar, corrige el diseño y pulsa «Actualizar desde el diseño».")
            : t("Puedes compartir esta revisión confirmando el aviso. Para fabricar, corrige el diseño y crea una nueva revisión.")} />
        {q.response && approvedByCarpenter(q) && (
          <div className="rounded-xl border border-green-600 bg-white p-4 text-sm" data-testid="quote-manual-approval">
            <p className="flex items-center gap-1 font-semibold"><BadgeCheck size={16} className="text-green-700" />{t("Aprobación registrada por el carpintero")} · {channelLabel(q.response.channel)}</p>
            <p>{t("Aprobó: {name}", { name: q.response.name })} · {fmtDate(q.response.at)} · R{q.response.revision}</p>
            {q.response.user_name && <p className="text-xs text-slate-500">{t("Registrada por: {user}", { user: q.response.user_name })}</p>}
            {q.response.comment && <p className="mt-1 text-xs italic text-slate-600">{t("Nota interna: {note}", { note: q.response.comment })}</p>}
          </div>
        )}
        {q.response && !approvedByCarpenter(q) && (
          <div className="rounded-xl border border-[var(--mc-orange)] bg-white p-4 text-sm" data-testid="quote-client-response">
            <p className="font-semibold">{t("Respuesta del cliente:")} {quoteStatusLabel(q.status)}</p>
            <p>{q.response.name} · {fmtDate(q.response.at)} · R{q.response.revision}</p>
            {q.response.comment && <p className="mt-1 italic">“{q.response.comment}”</p>}
          </div>
        )}
        <div className="mc-card space-y-3 p-4">
          <TextField label={t("Título")} value={q.title} onCommit={upd("title")} testId="quote-title-input" />
          <div className="flex items-end gap-2">
            <div className="flex-1"><TextField area label={t("Descripción para el cliente")} value={q.intro} onCommit={upd("intro")} testId="quote-intro-input" /></div>
            {draft && session.company && <Button size="icon" variant="outline" onClick={aiText} title={t("Redactar con IA")} data-testid="quote-ai-text-btn"><Sparkles size={16} /></Button>}
          </div>
          <p className="mc-label">{t("Muebles")}</p>
          {/* Nombre de plantilla de ModelCut y materiales genéricos traducidos; lo que escribió el carpintero, tal cual. */}
          {q.items.map((it, i) => (
            <div key={i} className="border-b border-[var(--mc-line)] pb-2 text-sm"><p className="font-medium">{sysText(it.description)}</p><p className="text-xs text-slate-500">{localizeItemDetail(it.detail)}</p></div>
          ))}
          <div className="grid gap-2 sm:grid-cols-2">
            <TextField area label={t("Incluye")} value={q.included} onCommit={upd("included")} testId="quote-included" />
            <TextField area label={t("No incluye")} value={q.excluded} onCommit={upd("excluded")} testId="quote-excluded" />
            <TextField label={t("Forma de pago")} value={q.payment_terms} onCommit={upd("payment_terms")} testId="quote-payment" />
            <TextField label={t("Entrega estimada")} value={q.delivery_estimate} onCommit={upd("delivery_estimate")} testId="quote-delivery" />
            <TextField label={t("Garantía")} value={q.warranty} onCommit={upd("warranty")} testId="quote-warranty" />
            <NumField label={t("Vigencia")} suffix={t("días")} value={q.validity_days} onCommit={upd("validity_days")} testId="quote-validity" />
          </div>
          <TextField area label={t("Condiciones")} value={q.conditions} onCommit={upd("conditions")} testId="quote-conditions" />
          <p className="mc-label">{t("Qué ve el cliente")}</p>
          <div className="grid gap-2 sm:grid-cols-2">
            {VIS.map(([k, l]) => (
              <label key={k} className="flex items-center gap-2 text-sm"><Switch disabled={!draft} checked={!!q.visibility?.[k]} onCheckedChange={(v) => upd("visibility")({ ...q.visibility, [k]: v })} data-testid={`quote-vis-${k}`} />{t(l)}</label>
            ))}
          </div>
        </div>
      </div>
      <div className="space-y-4">
        <div className="space-y-1 rounded-2xl bg-[var(--mc-ink)] p-5 text-white" data-testid="quote-totals">
          <div className="flex justify-between text-sm text-slate-300"><span>{t("Subtotal")}</span><span className="font-mono">{money(q.totals.sale_subtotal, session.country)}</span></div>
          <div className="flex justify-between text-sm text-slate-300"><span>{t("Impuesto")}</span><span className="font-mono">{money(q.totals.tax, session.country)}</span></div>
          <div className="flex justify-between pt-2 text-xl font-bold"><span>{t("Total")}</span><span className="font-mono" data-testid="quote-total">{money(q.totals.total, session.country)}</span></div>
          <p className="pt-2 text-xs text-slate-400">{t("Coste interno: {cost} · Beneficio {profit} (privado)", { cost: money(q.snapshot.pricing.internal_cost, session.country), profit: money(q.snapshot.pricing.profit, session.country) })}</p>
        </div>
        {priceSummary && (
          <button type="button" onClick={() => { setAck(false); setPriceDlg({ mode: nextStep(check) === "blocked" ? "blocked" : "confirm", check, run: () => {}, opensWindow: false }); }}
            className={`w-full rounded-xl border p-3 text-left text-sm ${{ red: "border-red-300 bg-red-50 text-red-900", amber: "border-amber-300 bg-amber-50 text-amber-900", slate: "border-slate-200 bg-slate-50 text-slate-700" }[priceSummary.tone]}`}
            data-testid="quote-price-status">{priceSummary.text} <span className="underline">{t("Ver conceptos")}</span></button>
        )}
        <div className="mc-card space-y-2 p-4">
          {draft && <Button variant="outline" className="w-full" onClick={() => act(() => api.post(`/quotes/${id}/refresh`), t("Actualizada desde el diseño"))} data-testid="quote-refresh-btn"><RefreshCw size={15} className="mr-1" />{t("Actualizar desde el diseño")}</Button>}
          <Button className="w-full" onClick={whatsapp} disabled={q.status === "superseded"} data-testid="quote-whatsapp-btn"><MessageCircle size={15} className="mr-1" />{t("Enviar por WhatsApp")}</Button>
          <Button variant="outline" className="w-full" onClick={copyLink} disabled={q.status === "superseded"} data-testid="quote-link-btn"><Link2 size={15} className="mr-1" />{t("Copiar enlace privado")}</Button>
          <Button variant="outline" className="w-full" onClick={() => guarded((win) => openPdf(win), true)} data-testid="quote-pdf-btn"><FileDown size={15} className="mr-1" />PDF</Button>
          {!draft && q.status !== "sent" && q.status !== "superseded" && <Button variant="outline" className="w-full" onClick={() => setAskSent("manual")} data-testid="quote-mark-sent-btn">{t("Marcar como enviada")}</Button>}
          {canApproveManually(q) && (
            <Button variant="outline" className="w-full" onClick={() => setApproveDlg({ channel: "whatsapp", name: client?.name || "", note: "", ack: false })} data-testid="quote-approve-manual-btn">
              <BadgeCheck size={15} className="mr-1" />{t("Registrar aprobación del cliente")}
            </Button>
          )}
          {draft && <p className="text-[11px] text-slate-500" data-testid="quote-approve-hint">{t("Al registrar la aprobación, esta revisión queda formalizada y ya no se puede editar.")}</p>}
          {!draft && <Button variant="outline" className="w-full" onClick={() => act(() => api.post(`/quotes/${id}/revise`), t("Nueva revisión creada"))} data-testid="quote-revise-btn"><GitBranch size={15} className="mr-1" />{t("Crear nueva revisión")}</Button>}
          {q.portal_token && <Button variant="ghost" className="w-full text-red-600" onClick={() => act(() => api.post(`/quotes/${id}/revoke`), t("Enlace revocado"))} data-testid="quote-revoke-btn"><Ban size={15} className="mr-1" />{t("Revocar enlace")}</Button>}
          {link && <p className="break-all font-mono text-[10px] text-slate-500" data-testid="quote-link-text">{link}</p>}
          {/* DEV-028d: siempre visible. Con aprobación: orden desde la cotización. Sin aprobación: fabricación directa con
              el diseño de ESTA revisión (sin aprobación ficticia ni sustitución por una versión posterior). */}
          <Button className="w-full bg-[var(--mc-chestnut)]" disabled={busy || notFabricable(fab) || !!existingMo || q.status === "superseded"} data-testid="quote-create-mo-btn"
            onClick={() => (q.status === "approved" ? createMo({ quote_id: id }) : setMoDlg(true))}>
            <Factory size={15} className="mr-1" />{t("Crear orden de fabricación")}
          </Button>
          {existingMo && <p className="text-[11px] text-slate-600" data-testid="quote-mo-exists">{t("Ya existe una orden de fabricación para el diseño de esta revisión (ver abajo).")}</p>}
          {!existingMo && q.status === "superseded" && <p className="text-[11px] text-slate-600">{t("Esta revisión fue reemplazada: crea la orden desde la revisión vigente.")}</p>}
          {!existingMo && notFabricable(fab) && <p className="text-[11px] text-amber-800" data-testid="quote-mo-blocked">{t("No se puede crear la orden de fabricación con esta revisión: corrige los puntos indicados en el diseño y actualiza la cotización o crea una nueva revisión.")}</p>}
          {!existingMo && !notFabricable(fab) && q.status !== "approved" && q.status !== "superseded" && <p className="text-[11px] text-slate-500">{t("Sin aprobación del cliente se creará una orden de fabricación directa con el diseño de esta revisión.")}</p>}
        </div>
        <ManufacturingOrders mos={mos} onChanged={load} focusId={focusId} />
        <div className="mc-card p-4 text-xs" data-testid="quote-history">
          <p className="mc-label mb-2">{t("Historial")}</p>
          {q.history.map((h, i) => <p key={i}>{fmtDate(h.at)} · {eventLabel(h)}{h.channel ? ` (${channelText(h.channel)})` : ""}</p>)}
        </div>
      </div>
      <Dialog open={!!askSent} onOpenChange={() => setAskSent(null)}>
        <DialogContent data-testid="confirm-sent-dialog">
          <DialogHeader><DialogTitle>{t("¿Enviaste el mensaje?")}</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">{t("Abrir WhatsApp no confirma el envío. Marca como enviada solo si el mensaje salió.")}</p>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setAskSent(null)}>{t("Todavía no")}</Button>
            <Button onClick={() => { markSent(askSent === "manual" ? "otro" : askSent); setAskSent(null); }} data-testid="confirm-sent-yes">{t("Sí, la envié")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!priceDlg} onOpenChange={() => setPriceDlg(null)}>
        <DialogContent data-testid={priceDlg?.mode === "blocked" ? "price-blocked-dialog" : "price-confirm-dialog"}>
          <DialogHeader>
            <DialogTitle>{priceDlg?.mode === "blocked" ? t("Hay precios negativos") : t("La cotización puede estar incompleta")}</DialogTitle>
          </DialogHeader>
          {priceDlg?.mode === "blocked" ? (
            <p className="text-sm text-slate-600">{t("No se puede enviar, compartir ni exportar una cotización con precios negativos.")} {fixHint}</p>
          ) : (
            <p className="text-sm text-slate-600">{t("Estos conceptos no tienen precio, tienen precio 0 o un precio no válido, así que su costo no está incluido. Un precio 0 puede ser correcto (por ejemplo, una pieza que aporta el cliente). Revisa antes de continuar.")}</p>
          )}
          <ul className="max-h-60 space-y-1 overflow-y-auto text-sm" data-testid="price-issues-list">
            {(priceDlg?.mode === "blocked" ? priceDlg.check.blocking : priceDlg?.check.incomplete || []).map((it) => (
              <li key={it.key} className="flex justify-between gap-3 border-b border-[var(--mc-line)] py-1">
                <span>{costLabel(it.label)}{it.group ? <span className="text-xs text-slate-400"> · {costLabel(it.group)}</span> : null}</span>
                <span className={priceDlg?.mode === "blocked" ? "text-red-700" : "text-amber-800"}>{reasonLabel(it.reason)}</span>
              </li>
            ))}
          </ul>
          {priceDlg?.mode === "confirm" && (
            <label className="flex items-start gap-2 text-sm">
              <input type="checkbox" className="mt-1" checked={ack} onChange={(e) => setAck(e.target.checked)} data-testid="price-confirm-ack" />
              {t("Entiendo que la cotización puede estar incompleta y quiero continuar con estos precios.")}
            </label>
          )}
          <DialogFooter className="flex-wrap gap-2">
            <Button variant="outline" onClick={() => nav("/catalogo")} data-testid="price-fix-catalog">{t("Abrir catálogo")}</Button>
            <Button variant="outline" onClick={() => nav(`/proyecto/${q.project_id}?tab=costs`)} data-testid="price-fix-costs">{t("Costes del proyecto")}</Button>
            {priceDlg?.mode === "confirm" && <Button disabled={!ack} onClick={confirmAndRun} data-testid="price-confirm-yes">{t("Confirmar y continuar")}</Button>}
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {/* DEV-028d: compartir una revisión cuyo diseño no está listo para fabricar (confirmación explícita, como los precios). */}
      <Dialog open={!!fabDlg} onOpenChange={() => setFabDlg(null)}>
        <DialogContent data-testid="fabrication-confirm-dialog">
          <DialogHeader><DialogTitle>{t("El diseño no está listo para fabricar")}</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">{t("Puedes compartir la cotización como preliminar. No podrás crear la orden de fabricación hasta corregir estos puntos y aprobar una revisión apta.")}</p>
          <FabricationIssues fab={{ ok: false, issues: fabDlg?.issues || [] }} title={t("Motivos")} testId="fabrication-confirm-issues" />
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={fabAck} onChange={(e) => setFabAck(e.target.checked)} data-testid="fabrication-confirm-ack" />
            {t("Entiendo que el diseño no está listo para fabricar y quiero compartir la cotización igualmente.")}
          </label>
          <DialogFooter className="flex-wrap gap-2">
            <Button variant="outline" onClick={() => nav(`/proyecto/${q.project_id}?tab=design`)} data-testid="fabrication-fix-design">{t("Abrir diseño")}</Button>
            <Button disabled={!fabAck} onClick={confirmFabAndRun} data-testid="fabrication-confirm-yes">{t("Confirmar y continuar")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {/* DEV-028d: orden de fabricación directa desde una revisión sin aprobación comercial. */}
      <Dialog open={moDlg} onOpenChange={() => !busy && setMoDlg(false)}>
        <DialogContent data-testid="quote-direct-mo-dialog">
          <DialogHeader><DialogTitle>{t("¿Crear la orden de fabricación?")}</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">{t("Esta revisión no tiene aprobación del cliente. Se creará una orden de fabricación directa con el diseño de la revisión R{revision}, aunque el proyecto haya cambiado después. No se registra ninguna aprobación.", { revision: q.revision })}</p>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setMoDlg(false)} disabled={busy}>{t("Cancelar")}</Button>
            <Button onClick={() => createMo({ source: "direct", quote_id: id })} disabled={busy} data-testid="quote-direct-mo-confirm">{t("Crear orden de fabricación")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {/* DEV-028d: aprobación del cliente recibida fuera del portal (la registra el carpintero). */}
      <Dialog open={!!approveDlg} onOpenChange={() => !busy && setApproveDlg(null)}>
        <DialogContent data-testid="approve-manual-dialog">
          <DialogHeader><DialogTitle>{t("Registrar aprobación del cliente")}</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">{t("Usa esta opción cuando el cliente aprobó la revisión R{revision} por otro medio. Quedará registrado que la aprobación la registraste tú, no el cliente desde el enlace.", { revision: q.revision })}</p>
          {approveDlg && (
            <div className="space-y-2">
              <SelectField label={t("Medio")} value={approveDlg.channel} onChange={(v) => setApproveDlg({ ...approveDlg, channel: v })}
                options={APPROVAL_CHANNELS.map(([k, l]) => [k, t(l)])} testId="approve-manual-channel" />
              {/* Campos controlados (no al salir del campo): lo escrito se envía aunque se pulse el botón directamente. */}
              <label className="block text-sm"><span className="mc-label">{t("Nombre de quien aprobó")}</span>
                <input value={approveDlg.name} maxLength={120} onChange={(e) => setApproveDlg({ ...approveDlg, name: e.target.value })} data-testid="approve-manual-name"
                  className="mt-1 h-10 w-full rounded-lg border bg-white px-3 text-sm" /></label>
              <label className="block text-sm"><span className="mc-label">{t("Nota (interna, el cliente no la ve)")}</span>
                <textarea value={approveDlg.note} maxLength={2000} rows={2} onChange={(e) => setApproveDlg({ ...approveDlg, note: e.target.value })} data-testid="approve-manual-note"
                  className="mt-1 w-full rounded-lg border bg-white p-2 text-sm" /></label>
              <label className="flex items-start gap-2 text-sm">
                <input type="checkbox" className="mt-1" checked={approveDlg.ack} onChange={(e) => setApproveDlg({ ...approveDlg, ack: e.target.checked })} data-testid="approve-manual-ack" />
                {t("Confirmo que el cliente aprobó esta revisión (R{revision}) por el medio indicado.", { revision: q.revision })}
              </label>
            </div>
          )}
          <DialogFooter>
            <Button variant="ghost" onClick={() => setApproveDlg(null)} disabled={busy}>{t("Cancelar")}</Button>
            <Button disabled={busy || !approveDlg?.ack || !String(approveDlg?.name || "").trim()} data-testid="approve-manual-confirm"
              onClick={() => sendApproval({ channel: approveDlg.channel, name: approveDlg.name, note: approveDlg.note, acknowledged: true })}>{t("Registrar aprobación")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {/* Navegación como en las demás etapas: volver a la etapa 5 · Cotización del editor. */}
      <nav className="flex items-center border-t border-[var(--mc-line)] pt-4 lg:col-span-2" data-testid="quote-stage-nav" aria-label={t("Etapas del proyecto")}>
        <Button variant="outline" onClick={() => nav(`/proyecto/${q.project_id}?tab=quotes`)} data-testid="quote-back-btn">
          <ChevronLeft size={16} className="mr-1" />{t("Volver a {stage}", { stage: t("5 · Cotización").replace(/^\d+\s*·\s*/, "") })}
        </Button>
      </nav>
    </div>
  );
}
