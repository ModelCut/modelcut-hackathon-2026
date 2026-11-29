import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Download, Eye, Printer } from "lucide-react";
import { Button } from "./ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "./ui/dialog";
import { API, api, errMsg } from "../lib/api";
import { fmtDate } from "../lib/format";
import { getLang, partName, sysText, t } from "../lib/i18n";
import { moOriginText, moPrintHtml, moSource } from "../lib/fabrication";

const GRAIN = { length: "↕ largo", width: "↔ ancho" };

/**
 * Órdenes de fabricación del proyecto (DEV-028d): origen, fecha, piezas, tableros, etapas de seguimiento y acciones
 * para continuar: ver la orden, descargar su despiece CSV e imprimirla. Los documentos salen de la copia del diseño
 * guardada con la orden (GET /manufacturing/{id}), no del diseño editable.
 */
export const ManufacturingOrders = ({ mos, onChanged, focusId }) => {
  const [view, setView] = useState(null);
  const [loading, setLoading] = useState(null);
  // Orden recién creada: se desplaza hasta ella y se resalta, con sus acciones y su seguimiento a la vista.
  useEffect(() => {
    if (!focusId) return;
    const el = document.querySelector(`[data-testid="mo-${focusId}"]`);
    el?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  }, [focusId, mos]);
  const fetchMo = async (mo) => (await api.get(`/manufacturing/${mo.id}`)).data;
  const open = async (mo) => {
    setLoading(mo.id);
    try { setView(await fetchMo(mo)); } catch (e) { toast.error(errMsg(e)); }
    setLoading(null);
  };
  const print = async (mo) => {
    const w = window.open("", "_blank"); // abierta en el clic para que el navegador no la bloquee
    try {
      const full = mo.parts ? mo : await fetchMo(mo);
      w.document.write(moPrintHtml(full, { lang: getLang(), dateText: full.created_at ? fmtDate(full.created_at) : "" }));
      w.document.close();
    } catch (e) { w?.close(); toast.error(errMsg(e)); }
  };
  const csvUrl = (mo) => `${API}/manufacturing/${mo.id}/parts.csv?lang=${getLang()}`;
  return (
    <>
      {(mos || []).map((mo) => (
        <div key={mo.id} className={`mc-card scroll-mt-4 space-y-1 p-4 text-sm ${mo.id === focusId ? "ring-2 ring-[var(--mc-orange)]" : ""}`} data-testid={`mo-${mo.id}`}>
          {mo.id === focusId && <p className="text-xs font-semibold text-[var(--mc-orange)]" role="status">{t("Orden creada: desde aquí puedes verla, descargar su despiece, imprimirla y seguir su producción.")}</p>}
          <p className="font-semibold">
            {moSource(mo) === "direct"
              ? t("Orden de fabricación directa · versión {version}", { version: mo.project_version ?? "—" })
              : t("Orden de fabricación · {number} R{revision}", { number: mo.quote_number, revision: mo.revision })}
          </p>
          <p className="text-xs text-slate-500" data-testid={`mo-source-${mo.id}`}>{moOriginText(mo)}{mo.created_at ? ` · ${fmtDate(mo.created_at)}` : ""}</p>
          <p className="text-xs text-slate-500">{t("{parts} piezas · {boards} tableros", { parts: mo.parts_count, boards: mo.boards })}</p>
          <div className="flex flex-wrap gap-2 py-1">
            <Button size="sm" onClick={() => open(mo)} disabled={loading === mo.id} data-testid={`mo-view-${mo.id}`}><Eye size={14} className="mr-1" />{t("Ver orden de fabricación")}</Button>
            <Button size="sm" variant="outline" asChild data-testid={`mo-csv-${mo.id}`}><a href={csvUrl(mo)}><Download size={14} className="mr-1" />{t("Despiece CSV")}</a></Button>
            <Button size="sm" variant="outline" onClick={() => print(mo)} data-testid={`mo-print-${mo.id}`}><Printer size={14} className="mr-1" />{t("Imprimir orden")}</Button>
          </div>
          <p className="mc-label pt-1">{t("Etapas de producción")}</p>
          {mo.stages.map((s, i) => (
            <label key={s.name} className="flex items-center gap-2">
              <input type="checkbox" checked={s.done} data-testid={`mo-stage-${i}`} onChange={async () => {
                const st = mo.stages.map((x, j) => (j === i ? { ...x, done: !x.done } : x));
                await api.put(`/manufacturing/${mo.id}`, { stages: st });
                onChanged?.();
              }} />{sysText(s.name)}
            </label>
          ))}
        </div>
      ))}
      <Dialog open={!!view} onOpenChange={() => setView(null)}>
        <DialogContent className="max-h-[90vh] max-w-4xl overflow-y-auto" data-testid="mo-view-dialog">
          <DialogHeader><DialogTitle>{t("Orden de fabricación")}{view?.project_name ? ` · ${view.project_name}` : ""}</DialogTitle></DialogHeader>
          {view && (
            <div className="space-y-2 text-sm">
              <p>{moOriginText(view)}</p>
              <p className="text-xs text-slate-500">{t("Versión del diseño: {version}", { version: view.project_version ?? "—" })}{view.created_at ? ` · ${fmtDate(view.created_at)}` : ""} · {t("{parts} piezas · {boards} tableros", { parts: view.parts_count, boards: view.boards })}</p>
              {view.parts_source === "recomputed" && <p className="text-xs text-amber-800">{t("Despiece recalculado a partir de la copia del diseño de la orden (orden anterior a esta versión de ModelCut).")}</p>}
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-xs" data-testid="mo-view-parts">
                  <thead className="bg-[var(--mc-ink)] text-left text-white">
                    <tr>{["Módulo", "Pieza", "Cant.", "head.finalLA", "head.cutLA", "Esp.", "Material", "Veta"].map((h) => <th key={h} className="px-2 py-1 font-medium">{t(h)}</th>)}</tr>
                  </thead>
                  <tbody>
                    {(view.parts || []).map((p) => (
                      <tr key={p.id} className="border-b border-[var(--mc-line)]">
                        <td className="px-2 py-1">{sysText(p.module_name)}</td><td className="px-2">{partName(p.name)}</td><td className="px-2 font-mono">{p.qty}</td>
                        <td className="px-2 font-mono">{p.length} × {p.width}</td><td className="px-2 font-mono">{p.cut_length} × {p.cut_width}</td><td className="px-2 font-mono">{p.thickness}</td>
                        <td className="px-2">{sysText(view.names?.materials?.[p.material_id]?.name) || "—"}</td><td className="px-2">{GRAIN[p.grain] ? t(GRAIN[p.grain]) : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex flex-wrap gap-2 pt-2">
                <Button size="sm" variant="outline" asChild><a href={csvUrl(view)}><Download size={14} className="mr-1" />{t("Despiece CSV")}</a></Button>
                <Button size="sm" variant="outline" onClick={() => print(view)}><Printer size={14} className="mr-1" />{t("Imprimir orden")}</Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
};
