import { AlertTriangle } from "lucide-react";
import { t } from "../lib/i18n";
import { issueParts, issueText, issueWhere, notFabricable } from "../lib/fabrication";

/**
 * Motivos por los que el diseño no está listo para fabricar (DEV-028d), con el espacio, el módulo y las piezas
 * afectadas. No muestra nada si el diseño es apto o si la aptitud no se conoce (cotizaciones anteriores).
 */
export const FabricationIssues = ({ fab, title, note, testId = "fabrication-issues" }) => {
  if (!notFabricable(fab)) return null;
  const issues = fab.issues || [];
  return (
    <div className="space-y-1 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900" data-testid={testId} role="status">
      <p className="flex items-center gap-1 font-semibold"><AlertTriangle size={15} />{title || t("El diseño no está listo para fabricar")}</p>
      <ul className="space-y-1 text-xs">
        {issues.map((i, n) => {
          const where = issueWhere(i);
          const parts = issueParts(i);
          return (
            <li key={`${i.code}-${n}`} data-testid={`${testId}-${n}`}>
              • {where && <b>{where}: </b>}{issueText(i)}
              {parts.length > 0 && <span className="text-amber-800"> ({t("Piezas: {list}", { list: parts.join(", ") })})</span>}
            </li>
          );
        })}
      </ul>
      {note && <p className="text-xs">{note}</p>}
    </div>
  );
};
