import { useRef, useState } from "react";
import { isBase } from "../lib/geometry";
import { zoneRect2D, zonesForWall } from "../lib/collisionZones";
import { t, tServer } from "../lib/i18n";

const OB_COLOR = { columna: "#9CA3AF", viga: "#9CA3AF", ventana: "#BFDBFE", puerta: "#E5E7EB", toma: "#FDE68A", agua: "#93C5FD", desague: "#93C5FD" };

// `collisionZones` (DEV-025, opcional): zonas de intersección entre módulos, del servidor (lib/collisionZones.js).
export const Elevation2D = ({ geometry = [], space = {}, wall = "A", selectedId, onSelect, onMove, showFronts = true, testId = "elevation-2d", collisionZones = [] }) => {
  const svg = useRef(null);
  const [drag, setDrag] = useState(null);
  const mods = geometry.filter((g) => (g.wall || "A") === wall && g.visible);
  const maxX = Math.max(1000, ...mods.map((g) => g.x + g.outer.width));
  const maxY = Math.max(1000, ...mods.map((g) => g.elevation + g.outer.height));
  const W = Number(space.width) || maxX + 200;
  const H = Number(space.height) || maxY + 300;
  const pad = 140;
  const fy = (y) => H - y;
  const ct = space.countertop || {};

  const toMM = (e) => {
    const pt = svg.current.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    return pt.matrixTransform(svg.current.getScreenCTM().inverse());
  };
  const down = (e, g) => {
    onSelect?.(g.id);
    if (!onMove) return;
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (err) { /* synthetic events */ }
    setDrag({ id: g.id, start: toMM(e).x, x0: g.x, x: g.x, w: g.outer.width });
  };
  const move = (e) => {
    if (!drag) return;
    let nx = Math.max(0, Math.round(drag.x0 + toMM(e).x - drag.start));
    for (const o of mods) {
      if (o.id === drag.id) continue;
      const r = o.x + o.outer.width;
      if (Math.abs(nx - r) < 20) nx = r;
      if (Math.abs(nx + drag.w - o.x) < 20) nx = o.x - drag.w;
    }
    if (Math.abs(nx) < 20) nx = 0;
    if (space.width && Math.abs(nx + drag.w - W) < 20) nx = W - drag.w;
    setDrag({ ...drag, x: nx });
  };
  const up = () => {
    if (drag && drag.x !== drag.x0) onMove(drag.id, drag.x);
    setDrag(null);
  };

  return (
    <svg ref={svg} data-testid={testId} viewBox={`${-pad} ${-pad} ${W + pad * 2} ${H + pad * 2}`} className="h-full w-full touch-none select-none" onPointerMove={move} onPointerUp={up}>
      <defs>
        <pattern id="hatch" width="40" height="40" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="40" stroke="#9CA3AF" strokeWidth="6" /></pattern>
      </defs>
      <rect x={0} y={0} width={W} height={H} fill="#FFFDF9" pointerEvents="none" stroke="#CBBBA8" strokeWidth={4} strokeDasharray={space.width ? "" : "20 14"} />
      <line x1={-60} y1={H} x2={W + 60} y2={H} stroke="#111827" strokeWidth={6} />
      {(space.obstacles || []).filter((o) => (o.wall || "A") === wall && o.width).map((o, i) => (
        <g key={i}>
          <rect x={o.x || 0} y={fy((o.y || 0) + (o.height || H))} width={o.width} height={o.height || H} fill={OB_COLOR[o.type] ? OB_COLOR[o.type] : "url(#hatch)"} opacity={0.55} stroke="#6B7280" strokeWidth={3} />
          <text x={(o.x || 0) + o.width / 2} y={fy((o.y || 0) + (o.height || H)) + 60} textAnchor="middle" fontSize={44} fill="#374151">{o.label || t(o.type)}</text>
        </g>
      ))}
      {mods.map((g) => {
        const x = drag?.id === g.id ? drag.x : g.x;
        const sel = g.id === selectedId;
        return (
          <g key={g.id} transform={`translate(${x},0)`} onPointerDown={(e) => down(e, g)} style={{ cursor: onMove ? "grab" : "pointer" }} data-testid={`elev-module-${g.id}`} opacity={g.visual_only ? 0.55 : 1}>
            {g.boxes.filter((b) => (showFronts ? ["front", "plinth"].includes(b.role) : ["carcass", "plinth"].includes(b.role))).map((bx, i) => {
              const [bxX, bxY, , dx, dy] = bx.b;
              return <rect key={i} x={bxX} y={fy(g.elevation + bxY + dy)} width={dx} height={dy} fill={bx.role === "front" ? g.colors.front : bx.role === "plinth" ? "#6B7280" : g.colors.carcass} stroke="#111827" strokeWidth={2.5} />;
            })}
            {showFronts && g.boxes.filter((b) => b.role === "front").map((bx, i) => (
              <circle key={`h${i}`} cx={bx.b[0] + bx.b[3] / 2} cy={fy(g.elevation + bx.b[1] + bx.b[4]) + 40} r={9} fill="#111827" />
            ))}
            <rect x={0} y={fy(g.elevation + g.outer.height)} width={g.outer.width} height={g.outer.height} fill="transparent" pointerEvents="all" stroke={sel ? "#FF7300" : "#8B5A3C"} strokeWidth={sel ? 10 : 3} />
            <text x={g.outer.width / 2} y={H + 70} textAnchor="middle" fontSize={46} fontFamily="JetBrains Mono" fill="#111827">{Math.round(g.outer.width)}</text>
            {sel && <text x={g.outer.width + 14} y={fy(g.elevation + g.outer.height / 2)} fontSize={42} fontFamily="JetBrains Mono" fill="#FF7300">{Math.round(g.outer.height)}</text>}
          </g>
        );
      })}
      {/* DEV-025: intersección entre módulos, en rojo semitransparente (no recibe clics: se sigue seleccionando el módulo). */}
      {zonesForWall(collisionZones, wall, drag?.id).map((z) => {
        const r = zoneRect2D(z, H);
        return <rect key={`col-${z.key}`} {...r} fill="#DC2626" fillOpacity={0.35} stroke="#B91C1C" strokeWidth={5} strokeDasharray="18 10" pointerEvents="none" data-testid={`collision-2d-${z.key}`}><title>{tServer(z.msg)}</title></rect>;
      })}
      {ct.mode && ct.mode !== "excluded" && mods.filter(isBase).map((g) => {
        const x = drag?.id === g.id ? drag.x : g.x;
        return <rect key={`ct${g.id}`} x={x} y={fy(g.outer.height + 30)} width={g.outer.width} height={30} fill={ct.mode === "visual" ? "#A8A29E" : "#57534E"} opacity={0.9} />;
      })}
      {ct.mode === "visual" && mods.some(isBase) && <text x={0} y={-pad / 2} fontSize={42} fill="#FF7300" data-testid="countertop-visual-note">{t("Encimera solo para visualización: no incluida en esta cotización")}</text>}
      <text x={W / 2} y={-30} textAnchor="middle" fontSize={50} fontFamily="JetBrains Mono" fill="#64748B">{space.width ? `${W} mm` : t("Ancho del espacio sin definir")}</text>
    </svg>
  );
};
