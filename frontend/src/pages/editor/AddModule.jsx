import { useState } from "react";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { api, errMsg } from "../../lib/api";
import { SPACE_TYPES, normalizeSpaceType, templatesForSpace } from "../../lib/spaceTypes";
import { sysText, t } from "../../lib/i18n";

/** Nombre de una plantilla: las de ModelCut en el idioma activo; las guardadas por el carpintero («mía»), tal cual. */
export const templateName = (tpl) => (tpl?.builtin ? sysText(tpl.name) : tpl?.name);

export const AddModule = ({ cat, space, updateSpace, setSel, compact, wall }) => {
  const [showAll, setShowAll] = useState(false);
  const add = async (tplId) => {
    try {
      const onWall = space.modules.filter((m) => (m.wall || "A") === wall);
      const x = onWall.reduce((mx, m) => Math.max(mx, (m.x || 0) + (m.params?.width || 0)), 0);
      const { data } = await api.post("/modules/default", { template: tplId, x });
      updateSpace({ modules: [...space.modules, { ...data, wall }] });
      setSel(data.id);
    } catch (e) { toast.error(errMsg(e)); }
  };
  const kind = normalizeSpaceType(space.type);
  const { shown: tpls, hidden } = templatesForSpace(cat.templates, kind, showAll);
  const kindLabel = t(SPACE_TYPES.find(([k]) => k === kind)?.[1] || "este espacio");
  return (
    <div className="mc-card p-4" data-testid="module-library">
      <p className="mc-label mb-2">{compact ? t("Agregar otro mueble") : t("Biblioteca de módulos")}</p>
      {!compact && <p className="mb-3 text-xs text-slate-500">{t("Toca un módulo para agregarlo a la pared {wall}. Luego selecciónalo para editar medidas, materiales y herrajes.", { wall })}</p>}
      {(hidden > 0 || showAll) && (
        <p className="mb-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-500" data-testid="module-library-filter">
          {showAll ? t("Mostrando todos los módulos.") : t("Módulos para {kind}.", { kind: kindLabel.toLowerCase() })}
          <button className="underline" onClick={() => setShowAll(!showAll)} data-testid="module-library-toggle">
            {showAll ? t("Ver solo los de este espacio") : t("Ver todos ({n} más)", { n: hidden })}
          </button>
        </p>
      )}
      <div className={`grid gap-2 ${compact ? "grid-cols-2" : "grid-cols-2"}`}>
        {tpls.map((tp) => (
          <button key={tp.id} data-testid={`add-module-${tp.id}`} onClick={() => add(tp.id)}
            className="flex items-center gap-2 rounded-xl border bg-white px-3 py-2 text-left text-xs transition-colors hover:border-[var(--mc-chestnut)] hover:bg-[var(--mc-chestnut-soft)]">
            <Plus size={14} className="shrink-0 text-[var(--mc-chestnut)]" />
            <span>{templateName(tp)}{!tp.builtin && <span className="ml-1 text-[var(--mc-orange)]">· {t("mía")}</span>}</span>
          </button>
        ))}
      </div>
    </div>
  );
};
