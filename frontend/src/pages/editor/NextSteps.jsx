import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ChevronRight, Factory } from "lucide-react";
import { Button } from "../../components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "../../components/ui/dialog";
import { FabricationIssues } from "../../components/FabricationIssues";
import { ManufacturingOrders } from "../../components/ManufacturingOrders";
import { api, errMsg } from "../../lib/api";
import { t } from "../../lib/i18n";
import { fabricationOf, notFabricable, orderFor } from "../../lib/fabrication";

/**
 * Final de Costes (DEV-028d): continuar a la cotización o crear una orden de fabricación directa, sin cotización ni
 * aprobación comercial y sin exigir precios completos. Se fabrica la versión guardada del diseño, con las mismas
 * validaciones técnicas que desde una cotización (las aplica el servidor). La cotización puede hacerse antes o después.
 */
export const NextSteps = ({ proj, compute, flush, onGo }) => {
  const [mos, setMos] = useState([]);
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  const load = () => api.get(`/projects/${proj.id}/manufacturing`).then((r) => setMos(r.data)).catch(() => {});
  useEffect(() => { load(); }, [proj.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const fab = fabricationOf(compute);
  const blocked = notFabricable(fab);
  const existing = orderFor(mos, fab?.design_fingerprint);
  const [focusId, setFocusId] = useState(null);
  const create = async () => {
    if (busy) return;
    setBusy(true);
    try {
      await flush?.(); // se fabrica lo guardado: primero se guardan los cambios pendientes
      const { data } = await api.post(`/projects/${proj.id}/manufacturing`, { source: "direct" });
      toast.success(t("Orden de fabricación creada"));
      setAsk(false);
      await load();
      setFocusId(data?.id || null); // se desplaza hasta la orden creada (ManufacturingOrders)
    } catch (e) { toast.error(errMsg(e)); await load(); }
    setBusy(false);
  };
  return (
    <div className="mc-card space-y-3 p-4" data-testid="next-steps">
      <h3 className="text-lg font-bold">{t("¿Cómo quieres continuar?")}</h3>
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => onGo?.("quotes")} className="bg-[var(--mc-ink)] hover:bg-[var(--mc-ink)]/90" data-testid="next-quote-btn">
          {t("Continuar a cotización")}<ChevronRight size={16} className="ml-1" />
        </Button>
        <Button variant="outline" onClick={() => setAsk(true)} disabled={blocked || !!existing || busy} data-testid="direct-mo-btn">
          <Factory size={15} className="mr-1" />{t("Crear orden de fabricación directa")}
        </Button>
      </div>
      <p className="text-xs text-slate-500">{t("La orden directa envía el trabajo a corte sin cotizar: no se crea ninguna cotización ni aprobación del cliente y no hace falta tener todos los precios. Puedes cotizar antes o después.")}</p>
      <FabricationIssues fab={fab} testId="direct-mo-issues" note={t("Corrige estos puntos en el diseño para poder crear la orden de fabricación.")} />
      {existing && <p className="text-xs text-slate-600" data-testid="direct-mo-exists">{t("Ya hay una orden de fabricación para este mismo diseño. Los cambios de precios o de la cotización no crean un diseño nuevo; si cambias el diseño, podrás crear otra.")}</p>}
      <ManufacturingOrders mos={mos} onChanged={load} focusId={focusId} />
      <Dialog open={ask} onOpenChange={() => !busy && setAsk(false)}>
        <DialogContent data-testid="direct-mo-dialog">
          <DialogHeader><DialogTitle>{t("¿Crear la orden de fabricación?")}</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">{t("Se fabricará la versión guardada de este diseño, sin cotización. La orden guarda una copia del diseño que no cambia aunque después edites el proyecto.")}</p>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setAsk(false)} disabled={busy}>{t("Cancelar")}</Button>
            <Button onClick={create} disabled={busy} data-testid="direct-mo-confirm">{t("Crear orden de fabricación")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
