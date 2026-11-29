import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { FileDown, Check, X, MessageSquare } from "lucide-react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { SharedViewer } from "../components/SharedViewer";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { API, api, errMsg } from "../lib/api";
import { money, fmtDate, quoteStatusLabel } from "../lib/format";
import { getLang, readStoredLang, setLang, sysText, t } from "../lib/i18n";
import { useLang } from "../lib/useLang";
import { localizeItemDetail } from "../lib/portalViewer";

export default function Portal() {
  const { token } = useParams();
  const [d, setD] = useState(null);
  const [err, setErr] = useState(null);
  const [name, setName] = useState("");
  const [comment, setComment] = useState("");
  const lang = useLang();
  // DEV-028: el portal tiene su propia preferencia de idioma (español por defecto). Al salir se recupera la de la app.
  useEffect(() => {
    setLang(readStoredLang("portal"), { persist: false });
    return () => { setLang(readStoredLang("app"), { persist: false }); };
  }, []);
  // El error se guarda sin traducir para que cambie con el idioma elegido.
  const load = () => api.get(`/portal/${token}`).then((r) => setD(r.data)).catch((e) => setErr(e));
  useEffect(() => { load(); }, [token]); // eslint-disable-line react-hooks/exhaustive-deps
  if (err) return (
    <div className="flex h-screen flex-col items-center justify-center gap-4 p-6 text-center" data-testid="portal-error">
      <LanguageSwitch scope="portal" />
      <p>{errMsg(err)}</p>
    </div>
  );
  if (!d) return null;
  const country = { currency: d.currency, decimals: d.decimals, locale: d.locale };
  const respond = async (action) => {
    try { await api.post(`/portal/${token}/respond`, { action, name, comment }); toast.success(t("Respuesta enviada al carpintero")); setComment(""); load(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  const closed = ["approved", "rejected"].includes(d.status);
  const terms = [["Forma de pago", d.payment_terms], ["Anticipo", d.deposit_pct ? `${d.deposit_pct}%` : ""], ["Medios de pago", (d.payment_methods || []).map((m) => sysText(m)).join(", ")],
    ["Entrega estimada", d.delivery_estimate], ["Incluye", d.included], ["No incluye", d.excluded], ["Garantía", d.warranty], ["Condiciones", d.conditions]];
  return (
    <div className="mc-grain min-h-screen" data-testid="client-portal" lang={lang}>
      <div className="mx-auto max-w-4xl space-y-5 px-4 py-8">
        <header className="flex items-center gap-4">
          {d.has_logo ? <img src={`${API}/portal/${token}/logo`} alt="" className="h-12 max-w-[160px] object-contain" /> : null}
          <div className="ml-auto text-right text-sm"><p className="font-semibold">{d.company.name}</p><p className="text-slate-500">{d.company.phone} {d.company.city}</p></div>
          <LanguageSwitch scope="portal" />
        </header>
        <div>
          <p className="mc-label">{t("Cotización {number} · Revisión {revision} · válida hasta {date}", { number: d.number, revision: d.revision, date: fmtDate(d.valid_until) })}</p>
          <h1 className="mt-1 text-3xl font-bold sm:text-4xl">{d.title}</h1>
          {d.client_name && <p className="text-sm text-slate-500">{t("Para {name}", { name: d.client_name })}</p>}
          <span className="mt-2 inline-block rounded-full bg-[var(--mc-ink)] px-3 py-1 text-xs text-white" data-testid="portal-status">{quoteStatusLabel(d.status)}</span>
        </div>
        {d.intro && <p className="whitespace-pre-line">{d.intro}</p>}
        {d.geometry.length > 0 && d.spaces.map((s) => {
          const geo = d.geometry.filter((g) => g.space_id === s.id);
          if (!geo.length) return null;
          return <SharedViewer key={s.id} space={s} geometry={geo} allow3d={!!d.visibility.model_3d} allow2d={!!d.visibility.drawing_2d || !d.visibility.model_3d} />;
        })}
        <div className="mc-card divide-y divide-[var(--mc-line)]">
          {d.items.map((it, i) => <div key={i} className="p-3 text-sm"><p className="font-medium">{sysText(it.description)}</p>{it.detail && <p className="text-xs text-slate-500">{localizeItemDetail(it.detail)}</p>}</div>)}
        </div>
        {d.materials_used?.length > 0 && <p className="text-sm text-slate-600">{t("Materiales: {list}. Colores orientativos hasta confirmar muestra física.", { list: d.materials_used.map((m) => sysText(m)).join(", ") })}</p>}
        <div className="rounded-2xl bg-[var(--mc-ink)] p-5 text-white" data-testid="portal-totals">
          <div className="flex justify-between text-sm text-slate-300"><span>{t("Subtotal")}</span><span className="font-mono">{money(d.totals.sale_subtotal, country)}</span></div>
          {d.totals.discount > 0 && <div className="flex justify-between text-sm text-slate-300"><span>{t("Descuento")}</span><span className="font-mono">-{money(d.totals.discount, country)}</span></div>}
          <div className="flex justify-between text-sm text-slate-300"><span>{t("Impuesto ({pct}%)", { pct: d.totals.tax_pct })}</span><span className="font-mono">{money(d.totals.tax, country)}</span></div>
          <div className="flex justify-between pt-2 text-2xl font-bold"><span>{t("Total")}</span><span className="font-mono" data-testid="portal-total">{money(d.totals.total, country)}</span></div>
        </div>
        <div className="grid gap-2 text-sm sm:grid-cols-2">
          {terms.filter(([, v]) => v).map(([l, v]) => (
            <div key={l}><p className="mc-label">{t(l)}</p><p className="whitespace-pre-line">{v}</p></div>
          ))}
        </div>
        <div className="mc-card space-y-3 p-4" data-testid="portal-respond">
          {d.response && <p className="text-sm">{t("Respuesta registrada:")} <b>{quoteStatusLabel(d.status)}</b> {t("por {name} el {date}", { name: d.response.name, date: fmtDate(d.response.at) })}</p>}
          <Input placeholder={t("Tu nombre completo")} value={name} onChange={(e) => setName(e.target.value)} className="bg-white" data-testid="portal-name-input" />
          <textarea placeholder={t("Comentarios o cambios que deseas")} value={comment} onChange={(e) => setComment(e.target.value)} rows={3} className="w-full rounded-lg border bg-white p-2 text-sm" data-testid="portal-comment-input" />
          <div className="flex flex-wrap gap-2">
            {!closed && <Button onClick={() => respond("approve")} disabled={!name} className="bg-green-700 hover:bg-green-800" data-testid="portal-approve-btn"><Check size={16} className="mr-1" />{t("Aprobar")}</Button>}
            {!closed && <Button variant="outline" onClick={() => respond("changes")} disabled={!comment} data-testid="portal-changes-btn"><MessageSquare size={16} className="mr-1" />{t("Solicitar cambios")}</Button>}
            {!closed && <Button variant="ghost" className="text-red-600" onClick={() => respond("reject")} data-testid="portal-reject-btn"><X size={16} className="mr-1" />{t("Rechazar")}</Button>}
            {closed && <Button variant="outline" onClick={() => respond("comment")} disabled={!comment} data-testid="portal-comment-btn">{t("Enviar comentario")}</Button>}
            <Button variant="outline" asChild className="ml-auto" data-testid="portal-pdf-btn"><a href={`${API}/portal/${token}/pdf?lang=${getLang()}`} target="_blank" rel="noreferrer"><FileDown size={16} className="mr-1" />{t("Descargar PDF")}</a></Button>
          </div>
          <p className="text-[11px] text-slate-500">{t("Al aprobar se registra tu nombre, la fecha y la revisión como evidencia de aceptación.")}</p>
        </div>
        <p className="text-center text-xs text-slate-400">{t("Presentado con ModelCut")}</p>
      </div>
    </div>
  );
}
