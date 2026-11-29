import { Download, Printer } from "lucide-react";
import { Button } from "../../components/ui/button";
import { CutPlan } from "../../components/CutPlan";
import { NumField, SelectField } from "../../components/Field";
import { Warnings } from "../../components/Warnings";
import { API } from "../../lib/api";
import { getLang, partFunction, partName, sysText, t } from "../../lib/i18n";
import { deviations, edgingLabel, edgingMode, finalText, hasDecimalCut, hasMeasures, measureRows, providerOnly } from "../../lib/partMeasures";
import { labelsPrintHtml } from "../../lib/fabrication";

const Edge = ({ on }) => <span className={`inline-block h-2.5 w-2.5 rounded-sm ${on ? "bg-[var(--mc-orange)]" : "bg-slate-200"}`} />;

const DEV_CLASS = { pos: "text-amber-700", neg: "text-sky-700", zero: "text-slate-500", none: "text-slate-400" };

// Paso 1.4-3: diseño, corte y terminada estimada (valores del backend) en una celda compacta, apta para móvil.
const MeasureCell = ({ p }) => (
  <div className="space-y-0.5 font-mono text-xs" data-testid={`part-measures-${p.id}`}>
    {measureRows(p).map((r) => (
      <div key={r.key} className="flex gap-2 whitespace-nowrap">
        <span className="w-24 shrink-0 font-sans text-[10px] uppercase tracking-wide text-slate-400">{r.label}</span>
        <span className={r.key === "cut" ? "font-semibold text-[var(--mc-ink)]" : "text-slate-600"}>{r.text}</span>
        {r.key === "cut" && hasDecimalCut(p) && <span className="font-sans text-[10px] text-amber-700" title={t("Medida de corte con decimales")}>{t("decimal")}</span>}
      </div>
    ))}
  </div>
);

// Modo proveedor (alcance del MVP): una sola medida final, la que se pide al centro de corte.
const FinalCell = ({ p }) => (
  <div className="flex items-center gap-2 whitespace-nowrap font-mono" data-testid={`part-final-${p.id}`}>
    <span className={hasDecimalCut(p) ? "text-amber-800" : ""}>{finalText(p)}</span>
    {hasDecimalCut(p) && <span className="rounded bg-amber-100 px-1.5 font-sans text-[10px] text-amber-900" title={t("El centro de corte requiere milímetros enteros")}>{t("decimales")}</span>}
  </div>
);

const DeviationCell = ({ p }) => (
  <div className="space-y-0.5 font-mono text-xs" data-testid={`part-deviation-${p.id}`}>
    {deviations(p).map((d) => (
      <div key={d.dim} className="whitespace-nowrap"><span className="font-sans text-[10px] text-slate-400">{d.label} </span><span className={DEV_CLASS[d.sign]}>{d.text}</span></div>
    ))}
  </div>
);

// Etiquetas imprimibles en el idioma activo: nombres de pieza del motor y del catálogo genérico traducidos; los
// nombres del carpintero, medidas e identificadores tal cual.
// DEV-029b (R4): el HTML se arma en lib/fabrication.js con todos los textos escapados.
const printLabels = (parts, mats, name) => {
  const w = window.open("", "_blank");
  if (!w) return;
  w.document.write(labelsPrintHtml(parts, mats, name, { lang: getLang() }));
  w.document.close();
};

const GRAIN = { length: "↕ largo", width: "↔ ancho" };

export const PartsPanel = ({ proj, compute, mats, commit }) => {
  const cs = { kerf: 4, trim: 10, priority: "min_waste", ...(proj.cut_settings || {}) };
  const setCs = (k) => (v) => commit({ cut_settings: { ...cs, [k]: v } });
  const byModule = compute.parts.reduce((acc, p) => ({ ...acc, [p.module_id]: [...(acc[p.module_id] || []), p] }), {});
  // Proyectos con perfil nuevo: el backend envía `measures`. Proyectos antiguos: tabla original sin cambios.
  const traced = hasMeasures(compute.parts);
  const mode = edgingMode(compute.parts);
  // Centro de corte: una sola medida final y los bordes con canto. Taller (en desarrollo): diseño, corte y terminada.
  const simple = providerOnly(compute.parts);
  const heads = (simple
    ? ["Pieza", "Cant.", "head.final", "Esp.", "Material", "Veta", "head.edgesBanded"]
    : traced
      ? ["Pieza", "Cant.", "head.measures", "Desviación", "Esp.", "Material", "Veta", "head.edges"]
      : ["Pieza", "Cant.", "head.finalLA", "head.cutLA", "Esp.", "Material", "Veta", "head.edges"]).map((h) => [h, t(h)]);
  const cutWarnings = compute.warnings.filter((w) => ["cut_decimal", "module_dims_decimal"].includes(w.code));
  return (
    <div className="space-y-6" data-testid="parts-panel">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="mr-auto text-xl font-bold">{t("Despiece · {n} piezas", { n: compute.stats.parts })}</h2>
        {/* DEV-028d: CSV en el idioma de la interfaz (encabezados, veta y textos predeterminados). */}
        <Button variant="outline" size="sm" asChild data-testid="export-csv-btn"><a href={`${API}/projects/${proj.id}/export/parts.csv?lang=${getLang()}`}><Download size={14} className="mr-1" />{t("CSV / Excel")}</a></Button>
        <Button variant="outline" size="sm" onClick={() => printLabels(compute.parts, mats, proj.name)} data-testid="print-labels-btn"><Printer size={14} className="mr-1" />{t("Etiquetas")}</Button>
      </div>
      {/* DEV-028d: las medidas sin confirmar ya no limitan el despiece (antes, aviso «preliminar, no fabricar»). */}
      {simple && (
        <p className="rounded-lg border border-[var(--mc-line)] bg-white p-3 text-xs text-slate-600" data-testid="measures-legend">
          <b>{t("Centro de corte:")}</b> {t("{mode}. Pide estas medidas tal cual; los bordes marcados llevan canto. Deben ser milímetros enteros.", { mode: edgingLabel("proveedor") })}
        </p>
      )}
      {traced && !simple && (
        <div className="space-y-1 rounded-lg border border-[var(--mc-line)] bg-white p-3 text-xs text-slate-600" data-testid="measures-legend">
          <p><b>{t("Canteado:")}</b> {edgingLabel(mode)}.</p>
          <p><b>{t("Terminada (est.)")}</b> {t("es una estimación: corte + espesor del canto del catálogo. El efecto real del canteado está pendiente de confirmar. La")} <b>{t("desviación")}</b> {t("es terminada − diseño, en mm; ModelCut no aplica tolerancias: revisa cualquier valor distinto de 0.")}</p>
        </div>
      )}
      <Warnings items={cutWarnings} />
      <div className="mc-card overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm" data-testid="parts-table">
          <thead className="bg-[var(--mc-ink)] text-left text-xs text-white">
            <tr>{heads.map(([k, h]) => <th key={k} className="px-3 py-2 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody>
            {Object.entries(byModule).map(([mod, parts], gi) => [
              <tr key={mod} className="bg-[var(--mc-chestnut-soft)]"><td colSpan={heads.length} className="px-3 py-1.5 text-xs font-semibold text-[var(--mc-chestnut)]">{gi + 1}. {sysText(parts[0].module_name)}</td></tr>,
              ...parts.map((p) => (
                <tr key={p.id} className="border-b border-[var(--mc-line)]" data-testid={`part-row-${p.id}`}>
                  <td className="px-3 py-1.5">{partName(p.name)}<div className="text-[10px] text-slate-400">{partFunction(p.function)}</div></td>
                  <td className="px-3 font-mono">{p.qty}</td>
                  {simple ? (
                    <td className="px-3 py-1.5" data-testid={`part-size-${p.id}`}><FinalCell p={p} /></td>
                  ) : p.measures ? <>
                    <td className="px-3 py-1.5" data-testid={`part-size-${p.id}`}><MeasureCell p={p} /></td>
                    <td className="px-3 py-1.5"><DeviationCell p={p} /></td>
                  </> : <>
                    <td className="px-3 font-mono" data-testid={`part-size-${p.id}`}>{p.length} × {p.width}</td>
                    <td className="px-3 font-mono text-slate-500">{p.cut_length} × {p.cut_width}</td>
                  </>}
                  <td className="px-3 font-mono">{p.thickness}</td>
                  <td className="px-3 text-xs">{sysText(mats[p.material_id]?.name) || "—"}</td>
                  <td className="px-3 text-xs">{GRAIN[p.grain] ? t(GRAIN[p.grain]) : "—"}{p.grain_group ? ` · ${t("continua")}` : ""}</td>
                  <td className="px-3"><div className="flex gap-1"><Edge on={p.edges.L1} /><Edge on={p.edges.L2} /><Edge on={p.edges.W1} /><Edge on={p.edges.W2} /></div></td>
                </tr>
              )),
            ])}
          </tbody>
        </table>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <div className="mc-card p-4">
          <p className="mc-label mb-2">{t("Cantos")}</p>
          {compute.edges.map((e) => <div key={e.edgeband_id} className="flex justify-between text-sm"><span>{sysText(e.name)}</span><span className="font-mono">{e.meters} m (+10%: {e.meters_with_waste})</span></div>)}
        </div>
        <div className="mc-card p-4" data-testid="hardware-summary">
          <p className="mc-label mb-2">{t("Herrajes")}</p>
          {compute.hardware.length === 0 && <p className="text-sm text-slate-500">{t("Sin herrajes asignados.")}</p>}
          {compute.hardware.map((h) => <div key={h.hardware_id} className="flex justify-between text-sm"><span>{sysText(h.name)}</span><span className="font-mono">{h.qty}</span></div>)}
          <p className="mt-2 text-[11px] text-slate-500">{t("Bisagras por puerta según guía orientativa por altura; verifica con la ficha del fabricante.")}</p>
        </div>
      </div>
      <div className="mc-card space-y-4 p-4">
        <div className="flex flex-wrap items-end gap-3">
          <h3 className="mr-auto text-lg font-bold">{t("Plano de corte optimizado")}</h3>
          <div className="w-28"><NumField label={t("Ancho sierra")} value={cs.kerf} onCommit={setCs("kerf")} testId="kerf-input" /></div>
          <div className="w-28"><NumField label={t("Refilado")} value={cs.trim} onCommit={setCs("trim")} testId="trim-input" /></div>
          <div className="w-44"><SelectField label={t("Prioridad")} value={cs.priority} onChange={setCs("priority")} options={[["min_waste", t("Menor desperdicio / coste")], ["min_cuts", t("Menos cortes")]]} testId="cut-priority-select" /></div>
        </div>
        <Warnings items={compute.warnings.filter((w) => w.code === "no_fit")} />
        <CutPlan cutting={compute.cutting} />
      </div>
    </div>
  );
};
