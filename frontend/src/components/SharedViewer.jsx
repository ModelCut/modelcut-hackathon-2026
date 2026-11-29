import { useMemo, useRef, useState } from "react";
import { Box, Square, DoorOpen, Archive, Ruler, ChevronDown, Maximize2, Minimize2 } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuRadioGroup, DropdownMenuRadioItem, DropdownMenuTrigger } from "./ui/dropdown-menu";
import { Viewer3D } from "./Viewer3D";
import { Elevation2D } from "./Elevation2D";
import { PORTAL_DIM_MODES, availableWalls, currentWall, viewerCapabilities } from "../lib/portalViewer";
import { t } from "../lib/i18n";

const DIM_HINTS = { off: "Ninguna medida visible", total: "Ancho, alto y fondo del conjunto", module: "Toca un mueble para ver sus medidas" };
const btn = (on) => `flex items-center gap-1 rounded-full px-3 py-1.5 text-xs sm:text-[13px] ${on ? "bg-[var(--mc-chestnut)] text-white" : "hover:bg-[var(--mc-chestnut-soft)]"}`;

/**
 * Visor del cliente para un espacio: 3D con puertas, cajones, cotas y tarjeta de módulo; 2D como alternativa.
 * Solo lectura: no recibe ninguna función que modifique el proyecto, ni datos de piezas ni de costes.
 * 2D (DEV-026): selector con las paredes que tienen módulos; oculto si solo hay una. Elevation2D sin `onMove`.
 * 3D (DEV-027): mismos controles de cámara que el editor (`cameraControls`: encuadre automático, vistas y restablecer).
 */
export const SharedViewer = ({ space, geometry, allow3d = true, allow2d = true }) => {
  const [view, setView] = useState(allow3d ? "3d" : "2d");
  const [doors, setDoors] = useState(false);
  const [drawers, setDrawers] = useState(false);
  const [dimMode, setDimMode] = useState("off");
  const [sel, setSel] = useState(null);
  const [full, setFull] = useState(false);
  const ref = useRef(null);
  const caps = useMemo(() => viewerCapabilities(geometry), [geometry]);
  const walls = useMemo(() => availableWalls(geometry), [geometry]);
  const [chosenWall, setChosenWall] = useState(null);
  const wall = currentWall(walls, chosenWall);
  const toggleFull = () => {
    const el = ref.current;
    if (!document.fullscreenElement && el?.requestFullscreen) el.requestFullscreen().then(() => setFull(true)).catch(() => setFull(!full));
    else if (document.fullscreenElement) document.exitFullscreen().finally(() => setFull(false));
    else setFull(!full);
  };
  const is3d = view === "3d" && allow3d;
  return (
    <div ref={ref} className={`mc-card overflow-hidden bg-white ${full ? "fixed inset-0 z-50 flex flex-col rounded-none" : ""}`} data-testid={`shared-viewer-${space.id}`}>
      <div className="flex flex-wrap items-center gap-2 border-b p-2">
        <span className="px-2 text-sm font-medium">{space.name}</span>
        <div className="ml-auto flex gap-1">
          {allow3d && <button onClick={() => setView("3d")} className={`rounded-full px-3 py-1.5 text-xs ${is3d ? "bg-[var(--mc-ink)] text-white" : ""}`} data-testid="portal-view-3d"><Box size={12} className="mr-1 inline" />3D</button>}
          {allow2d && <button onClick={() => setView("2d")} className={`rounded-full px-3 py-1.5 text-xs ${!is3d ? "bg-[var(--mc-ink)] text-white" : ""}`} data-testid="portal-view-2d"><Square size={12} className="mr-1 inline" />2D</button>}
          <button onClick={toggleFull} className="rounded-full p-1.5 text-slate-600 hover:bg-[var(--mc-chestnut-soft)]" title={full ? t("Salir de pantalla completa") : t("Pantalla completa")} data-testid="portal-fullscreen-btn">
            {full ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </button>
        </div>
      </div>
      <div className={`relative ${full ? "min-h-0 flex-1" : "h-[60vh] min-h-[320px] sm:h-[55vh]"}`} style={{ touchAction: "none" }}>
        {is3d && (
          <div data-viewer-overlay className="absolute left-2 top-2 z-10 flex max-w-[calc(100%-1rem)] flex-wrap items-center gap-1 rounded-2xl bg-white/90 p-1 shadow-sm backdrop-blur" data-testid="portal-viewer-tools">
            {caps.doors && <button aria-pressed={doors} onClick={() => setDoors(!doors)} className={btn(doors)} data-testid="portal-doors-btn"><DoorOpen size={13} />{doors ? t("Cerrar puertas") : t("Abrir puertas")}</button>}
            {caps.drawers && <button aria-pressed={drawers} onClick={() => setDrawers(!drawers)} className={btn(drawers)} data-testid="portal-drawers-btn"><Archive size={13} />{drawers ? t("Cerrar gavetas") : t("Abrir gavetas")}</button>}
            <DropdownMenu>
              <DropdownMenuTrigger data-testid="portal-dims-btn" aria-label={t("Medidas")} className={btn(dimMode !== "off")}>
                <Ruler size={13} />{dimMode === "off" ? t("Medidas") : t(PORTAL_DIM_MODES.find(([k]) => k === dimMode)?.[1])}<ChevronDown size={12} />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start" className="w-56">
                <DropdownMenuRadioGroup value={dimMode} onValueChange={setDimMode}>
                  {PORTAL_DIM_MODES.map(([k, l]) => (
                    <DropdownMenuRadioItem key={k} value={k} className="text-xs" data-testid={`portal-dims-${k}`}>
                      <span>{t(l)}<span className="block text-[10px] text-slate-500">{t(DIM_HINTS[k])}</span></span>
                    </DropdownMenuRadioItem>
                  ))}
                </DropdownMenuRadioGroup>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        )}
        {!is3d && walls.length > 1 && (
          <div data-viewer-overlay role="group" aria-label={t("Pared")} className="absolute left-2 top-2 z-10 flex max-w-[calc(100%-1rem)] flex-wrap items-center gap-1 rounded-2xl bg-white/90 p-1 shadow-sm backdrop-blur" data-testid="portal-walls">
            {walls.map((w) => (
              <button key={w} aria-pressed={wall === w} onClick={() => setChosenWall(w)} className={btn(wall === w)} data-testid={`portal-wall-${w}`}>{t("Pared {wall}", { wall: w })}</button>
            ))}
          </div>
        )}
        {is3d ? (
          <Viewer3D geometry={geometry} space={space} testId="portal-3d" selectedId={sel} onSelect={setSel} modulesSelectable
            doorsOpen={doors ? 1 : 0} drawersOpen={drawers} dimMode={dimMode} cameraControls />
        ) : (
          <div className="h-full p-4"><Elevation2D geometry={geometry} space={space} wall={wall} selectedId={sel} onSelect={setSel} testId="portal-2d" /></div>
        )}
      </div>
      {/* DEV-027: la ayuda va debajo del visor, fuera del área donde están los botones de vista (abajo a la derecha). */}
      {is3d && <p className="border-t px-2 py-1.5 text-center text-[11px] text-slate-500" data-testid="portal-viewer-hint">{t("Arrastra para girar · pellizca o usa la rueda para acercar · toca un mueble para ver sus medidas")}</p>}
    </div>
  );
};
