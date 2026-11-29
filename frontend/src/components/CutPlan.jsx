import { sysText, t } from "../lib/i18n";

// DEV-028d: textos en el idioma activo; el nombre del material del catálogo genérico se traduce, el del carpintero no.
// Las medidas y porcentajes vienen del optimizador del backend y no cambian.
const STRATEGY = { min_waste: "menor desperdicio", min_cuts: "menos cortes" };

export const CutPlan = ({ cutting = [] }) => {
  if (!cutting.length) return <p className="text-sm text-slate-500">{t("Agrega muebles con material para generar el plano de corte.")}</p>;
  return (
    <div className="space-y-8" data-testid="cut-plan">
      {cutting.map((c) => (
        <div key={c.material_id}>
          <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
            <h4 className="font-semibold">{sysText(c.material_name)}</h4>
            <span className="font-mono text-xs text-slate-500" data-testid={`cut-stats-${c.material_id}`}>
              {t("{n} tablero(s) {l}×{w} · aprovechamiento {u}% · desperdicio {waste}% · sierra {kerf} mm",
                { n: c.boards_count, l: c.board.length, w: c.board.width, u: c.utilization_pct, waste: c.waste_pct, kerf: c.kerf })}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">{t("Alternativas:")} {c.alternatives.map((a) => t("{strategy}: {n} tab. / {waste}%", { strategy: t(STRATEGY[a.strategy] || STRATEGY.min_cuts), n: a.boards_count, waste: a.waste_pct })).join(" · ")}</p>
          <div className="mt-3 grid gap-4 md:grid-cols-2">
            {c.boards.map((b) => (
              <div key={b.index} className="mc-card p-2">
                <div className="mb-1 flex justify-between px-1 font-mono text-[11px] text-slate-500"><span>{t("Tablero {n}", { n: b.index })}</span><span>{b.used_pct}%</span></div>
                <svg viewBox={`0 0 ${c.board.length} ${c.board.width}`} className="w-full" data-testid={`board-${c.material_id}-${b.index}`}>
                  <rect width={c.board.length} height={c.board.width} fill="#F5EBE4" stroke="#8B5A3C" strokeWidth={6} />
                  {b.offcuts.map((o, i) => <rect key={`o${i}`} x={o.x} y={o.y} width={o.l} height={o.w} fill="#DCFCE7" stroke="#16A34A" strokeDasharray="20 12" strokeWidth={4} />)}
                  {b.pieces.map((p, i) => (
                    <g key={i}>
                      <rect x={p.x} y={p.y} width={p.l} height={p.w} fill={p.group ? "#FFE4CC" : "#FFFFFF"} stroke="#111827" strokeWidth={4} />
                      {p.l > 180 && p.w > 90 && (
                        <text x={p.x + p.l / 2} y={p.y + p.w / 2} textAnchor="middle" dominantBaseline="middle" fontSize={Math.min(56, p.w / 3)} fontFamily="JetBrains Mono" fill="#111827">
                          {Math.round(p.l)}×{Math.round(p.w)}
                        </text>
                      )}
                    </g>
                  ))}
                </svg>
              </div>
            ))}
          </div>
        </div>
      ))}
      <p className="text-xs text-slate-500">{t("Veta a lo largo del tablero. Naranja: grupo con continuidad de veta (orden respetado). Verde: retales reutilizables (≥200 mm).")}</p>
    </div>
  );
};
