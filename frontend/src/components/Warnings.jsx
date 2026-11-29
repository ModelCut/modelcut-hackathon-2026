import { AlertTriangle, Info, OctagonX } from "lucide-react";
import { tServer } from "../lib/i18n";

const STY = {
  error: ["bg-red-50 border-red-200 text-red-800", OctagonX],
  warning: ["bg-amber-50 border-amber-200 text-amber-900", AlertTriangle],
  info: ["bg-slate-50 border-slate-200 text-slate-700", Info],
};

export const Warnings = ({ items = [], onSelect, max = 50 }) => {
  if (!items.length) return null;
  const sorted = [...items].sort((a, b) => ["error", "warning", "info"].indexOf(a.level) - ["error", "warning", "info"].indexOf(b.level));
  return (
    <div className="space-y-1.5" data-testid="warnings-list">
      {sorted.slice(0, max).map((w, i) => {
        const [cls, Icon] = STY[w.level] || STY.info;
        return (
          <button key={i} type="button" onClick={() => w.module_id && onSelect?.(w.module_id)} data-testid={`warning-${w.level}-${i}`}
            className={`flex w-full items-start gap-2 rounded-lg border px-3 py-2 text-left text-xs ${cls}`}>
            <Icon size={14} className="mt-0.5 shrink-0" />
            {/* DEV-028c: avisos del motor en el idioma activo (lib/i18n/engine.en.js); nombres del usuario sin cambios. */}
            <span>{tServer(w.msg)}</span>
          </button>
        );
      })}
    </div>
  );
};
