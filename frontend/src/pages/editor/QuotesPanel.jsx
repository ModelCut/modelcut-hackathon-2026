import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { FilePlus2, ChevronRight } from "lucide-react";
import { Button } from "../../components/ui/button";
import { api, errMsg } from "../../lib/api";
import { money, quoteStatusLabel, fmtDate } from "../../lib/format";
import { t } from "../../lib/i18n";
import { fabricationOf } from "../../lib/fabrication";
import { FabricationIssues } from "../../components/FabricationIssues";

export const QuotesPanel = ({ proj, compute, session, flush }) => {
  const [quotes, setQuotes] = useState([]);
  const nav = useNavigate();
  useEffect(() => { api.get(`/quotes?project_id=${proj.id}`).then((r) => setQuotes(r.data)); }, [proj.id]);
  const create = async () => {
    try {
      await flush();
      const { data } = await api.post(`/projects/${proj.id}/quotes`);
      nav(`/cotizacion/${data.id}`);
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="mx-auto max-w-3xl space-y-4" data-testid="quotes-panel">
      {!proj.client_id && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{t("Este trabajo no tiene cliente. Puedes cotizar igual y asignarlo desde «Clientes».")}</p>}
      {/* DEV-028d: motivos de no fabricable antes de generar la cotización (el cálculo del editor ya los trae). */}
      <FabricationIssues fab={fabricationOf(compute)} testId="quotes-fabrication-issues"
        note={t("Puedes generar la cotización y compartirla confirmando este aviso, pero no podrás crear la orden de fabricación hasta corregir estos puntos.")} />
      <div className="flex items-center justify-between rounded-2xl bg-[var(--mc-chestnut)] p-5 text-white">
        <div>
          <p className="text-sm opacity-80">{t("Total actual del diseño")}</p>
          <p className="font-mono text-2xl font-bold" data-testid="current-total">{money(compute.pricing.total, session.country)}</p>
        </div>
        <Button onClick={create} className="rounded-full bg-white text-[var(--mc-ink)] hover:bg-[var(--mc-cream)]" data-testid="create-quote-btn"><FilePlus2 size={16} className="mr-1" />{t("Generar cotización")}</Button>
      </div>
      {quotes.map((q) => (
        <button key={q.id} onClick={() => nav(`/cotizacion/${q.id}`)} data-testid={`quote-row-${q.id}`} className="mc-card flex w-full items-center gap-4 p-4 text-left hover:border-[var(--mc-chestnut)]">
          <div className="flex-1">
            <p className="font-semibold">{q.number} · R{q.revision}</p>
            <p className="text-xs text-slate-500">{fmtDate(q.created_at)} · {quoteStatusLabel(q.status)}</p>
          </div>
          <span className="font-mono">{money(q.totals.total, session.country)}</span>
          <ChevronRight size={18} />
        </button>
      ))}
    </div>
  );
};
