import { RotateCcw } from "lucide-react";
import { NumField, SelectField } from "../../components/Field";
import { money } from "../../lib/format";
import { costLabel, t } from "../../lib/i18n";
import { JUSTIFIED_ZERO, hasUnitPrice, isCatalogLine, isCustomized, justificationsFor, lineState, markZeroServicesNotApplicable,
  resetLine, setLineJustification, setLineUnit } from "../../lib/costLines";

const STATE_STYLE = { zero: "text-amber-700", pending: "text-amber-700", justified: "text-slate-500", ok: "text-slate-500" };

/** Una línea de coste: precio del proyecto, motivo de un 0 y restablecer al catálogo. */
const CostLine = ({ l, pricing, overrides, save, country }) => {
  const unitMode = hasUnitPrice(l);
  const justified = JUSTIFIED_ZERO.has(l.justification);
  const custom = isCustomized(pricing, l.key);
  const legacy = l.key in overrides && !l.unit_overridden && !justified; // ajuste del total de versiones anteriores
  const st = lineState(l);
  // Valor del campo: precio unitario (o importe). Vacío solo si no hay precio en ningún sitio.
  const fieldValue = justified ? 0 : unitMode ? (legacy ? "" : l.unit) : l.cost;
  // Referencia del catálogo (o del cálculo automático) cuando el proyecto usa otro precio.
  const catalogRef = unitMode ? l.catalog_unit : l.catalog_cost;
  const refLabel = isCatalogLine(l) ? t("catálogo") : t("automático");
  const each = t("c/u");
  return (
    <div className="border-b border-[var(--mc-line)] py-2 text-sm" data-testid={`cost-row-${l.key}`}>
      <div className="flex flex-wrap items-start gap-x-3 gap-y-1">
        <div className="min-w-[180px] flex-1">
          <p>
            {/* Concepto del motor: nombres del catálogo genérico traducidos; los del carpintero, tal cual. */}
            {costLabel(l.label)}
            {(l.unit_overridden || legacy) && <span className="ml-1 rounded bg-[var(--mc-orange)]/10 px-1 text-[10px] text-[var(--mc-orange)]" data-testid={`cost-badge-${l.key}`}>{t("precio del proyecto")}</span>}
            {justified && <span className="ml-1 rounded bg-slate-100 px-1 text-[10px] text-slate-600">{t("0 justificado")}</span>}
          </p>
          <p className={`text-[11px] ${STATE_STYLE[st]}`} data-testid={`cost-detail-${l.key}`}>
            {unitMode && !justified && <>{l.qty} × {money(l.unit, country)} = </>}
            <b className="font-mono">{money(l.cost, country)}</b>
            {legacy && <> · {t("ajuste del total (versión anterior)")}</>}
            {catalogRef != null && <> · {refLabel}: {money(catalogRef, country)}{unitMode ? ` ${each}` : ""}</>}
            {st === "zero" && <> · {t("en 0 sin justificar")}</>}
            {st === "pending" && <> · {t("pendiente de definir")}</>}
          </p>
        </div>
        <div className="w-[140px]">
          <NumField value={fieldValue ?? ""} suffix={unitMode ? `${country.currency} ${each}` : country.currency} disabled={justified}
            onCommit={(v) => save(setLineUnit(pricing, l.key, v))} testId={`cost-line-${l.key}`} />
        </div>
        <div className="w-[190px]">
          <SelectField value={l.justification || ""} onChange={(v) => save(setLineJustification(pricing, l.key, v))}
            options={justificationsFor(l).map(([k, label]) => [k, t(label)])} testId={`cost-just-${l.key}`} />
        </div>
        <button type="button" disabled={!custom} onClick={() => save(resetLine(pricing, l.key))} data-testid={`cost-reset-${l.key}`}
          title={isCatalogLine(l) ? t("Restablecer el precio del catálogo") : t("Volver al cálculo automático")}
          className="mt-2 rounded-full p-2 text-slate-500 hover:bg-[var(--mc-chestnut-soft)] disabled:opacity-25"><RotateCcw size={15} /></button>
      </div>
    </div>
  );
};

export const CostsPanel = ({ proj, compute, commit, session }) => {
  const country = session.country;
  const pr = compute.pricing;
  const com = { ...session.company.commercial, ...(proj.commercial || {}) };
  const pricing = proj.pricing || {};
  const overrides = pricing.overrides || {};
  const setCom = (k) => (v) => commit({ commercial: { ...(proj.commercial || {}), [k]: v } });
  const save = (next) => commit({ pricing: next });
  const groups = pr.lines.reduce((a, l) => ({ ...a, [l.group]: [...(a[l.group] || []), l] }), {});
  const zeroServices = pr.lines.filter((l) => !isCatalogLine(l) && lineState(l) === "zero");
  const pendingCount = pr.lines.filter((l) => ["zero", "pending"].includes(lineState(l))).length;
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_360px]" data-testid="costs-panel">
      <div className="mc-card p-4">
        <h2 className="mb-1 text-xl font-bold">{t("Coste interno")}</h2>
        <p className="mb-2 text-xs text-slate-500">
          {t("Solo tú ves esta información. Los precios que cambies aquí valen solo para este proyecto: el catálogo y los demás proyectos no cambian.")}{" "}
          {t("Deja un precio vacío o usa")} <RotateCcw size={11} className="inline" /> {t("para volver al precio del catálogo.")}
        </p>
        {pendingCount > 0 && (
          <div className="mb-3 flex flex-wrap items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900" data-testid="costs-zero-notice">
            <span>{t("{n} concepto(s) en 0 o pendientes sin justificar. Indica el motivo o se pedirá confirmación antes de compartir o exportar.", { n: pendingCount })}</span>
            {zeroServices.length > 0 && (
              <button className="ml-auto rounded-full border border-amber-300 bg-white px-2.5 py-1" data-testid="costs-mark-services-na"
                onClick={() => save(markZeroServicesNotApplicable(pricing, zeroServices))}>{t("Marcar servicios en 0 como «No aplica»")}</button>
            )}
          </div>
        )}
        {Object.entries(groups).map(([g, lines]) => (
          <div key={g} className="mb-4">
            <p className="mc-label mb-1">{costLabel(g)}</p>
            {lines.map((l) => <CostLine key={l.key} l={l} pricing={pricing} overrides={overrides} save={save} country={country} />)}
          </div>
        ))}
      </div>
      <div className="space-y-4">
        <div className="mc-card space-y-3 p-4">
          <SelectField label={t("Cálculo del beneficio")} value={com.margin_mode} onChange={setCom("margin_mode")} testId="margin-mode-select"
            options={[["markup_on_cost", t("Recargo sobre coste")], ["margin_on_sale", t("Margen sobre venta")]]} />
          <div className="grid grid-cols-3 gap-2">
            <NumField label="%" suffix="%" value={com.margin_pct} onCommit={setCom("margin_pct")} testId="margin-pct-input" />
            <NumField label={t("Desc.")} suffix="%" value={com.discount_pct} onCommit={setCom("discount_pct")} testId="discount-pct-input" />
            <NumField label={t("Impuesto")} suffix="%" value={com.tax_pct} onCommit={setCom("tax_pct")} testId="tax-pct-input" />
          </div>
        </div>
        <div className="space-y-2 rounded-2xl bg-[var(--mc-ink)] p-5 text-white" data-testid="price-summary">
          {[[t("Coste interno"), pr.internal_cost, "internal-cost"], [t("Precio de venta"), pr.sale_subtotal, "sale-subtotal"], [t("Descuento"), -pr.discount, "discount"],
            [t("Impuesto ({pct}%)", { pct: pr.tax_pct }), pr.tax, "tax"]].map(([label, v, id]) => (
            <div key={id} className="flex justify-between text-sm text-slate-300"><span>{label}</span><span className="font-mono" data-testid={`price-${id}`}>{money(v, country)}</span></div>
          ))}
          <div className="flex justify-between border-t border-white/20 pt-2 text-lg font-bold"><span>{t("Total cliente")}</span><span className="font-mono" data-testid="price-total">{money(pr.total, country)}</span></div>
          <div className="flex justify-between text-sm text-[var(--mc-orange)]"><span>{t("Beneficio estimado")}</span><span className="font-mono" data-testid="price-profit">{money(pr.profit, country)} · {pr.profit_pct_on_sale}%</span></div>
        </div>
        {compute.warnings.some((w) => w.code === "no_price") && <p className="text-xs text-amber-800">{t("Hay materiales sin precio. Configúralos en Catálogo para un coste real.")}</p>}
      </div>
    </div>
  );
};
