import { ChevronLeft, ChevronRight, Loader2 } from "lucide-react";
import { Button } from "./ui/button";
import { t } from "../lib/i18n";

/**
 * Controles al final de cada etapa: volver a la anterior y continuar a la siguiente.
 * `onGo` guarda primero los cambios pendientes (ver Editor.goStage); la navegación superior sigue igual.
 */
export const StageNav = ({ tabs, tab, onGo, busy }) => {
  const i = tabs.findIndex(([k]) => k === tab);
  if (i < 0) return null;
  const prev = tabs[i - 1];
  const next = tabs[i + 1];
  const name = (s) => t(s[1]).replace(/^\d+\s*·\s*/, "");
  return (
    <nav className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--mc-line)] pt-4" data-testid="stage-nav" aria-label={t("Etapas del proyecto")}>
      {prev ? (
        <Button variant="outline" onClick={() => onGo(prev[0])} disabled={busy} data-testid="stage-prev-btn">
          <ChevronLeft size={16} className="mr-1" />{t("Volver a {stage}", { stage: name(prev) })}
        </Button>
      ) : <span />}
      {busy && <span className="flex items-center gap-1 text-xs text-slate-500" data-testid="stage-nav-saving"><Loader2 size={12} className="animate-spin" />{t("Guardando cambios…")}</span>}
      {next ? (
        <Button onClick={() => onGo(next[0])} disabled={busy} className="bg-[var(--mc-ink)] hover:bg-[var(--mc-ink)]/90" data-testid="stage-next-btn">
          {t("Continuar a {stage}", { stage: name(next) })}<ChevronRight size={16} className="ml-1" />
        </Button>
      ) : <span />}
    </nav>
  );
};
