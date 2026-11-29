import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls, Edges, Html, Line } from "@react-three/drei";
import { Box3, Vector3 } from "three";
import { ChevronDown, RotateCcw, X } from "lucide-react";
import { placeCard, rectFromPoints, sameRect } from "../lib/cardPlacement";
import { CAMERA_VIEWS, fitView, framingBounds } from "../lib/cameraViews";
import { sysText, t } from "../lib/i18n";
import { zoneBox3D } from "../lib/collisionZones";
import { isBase } from "../lib/geometry";
import {
  ANIMATION_SECONDS, DEFAULT_OBSTACLE_DEPTH, SOLID_OBSTACLES, placeBox, explosionOffsets, moduleClearances, stepToward,
  drawerIsOpen, drawerTargets, drawerOffsets,
} from "../lib/explodedView";
import {
  pieceKey, findPiece, isSelectable, pieceTitle, pieceDimensionLines, moduleDimensionLines,
  assemblyBounds, totalDimensionLines, formatMm, visibleDimensions, pieceSummary, pieceDetailRows, moduleSummary, moduleDetailRows,
} from "../lib/pieceInfo";

const S = 0.001;
const HIGHLIGHT = "#FF7300"; // mismo naranja que la selección de módulo
const DIM_STYLE = {
  piece: { color: "#B45309", label: "text-[#92400E] ring-amber-200" },
  module: { color: "#1F2937", label: "text-slate-800 ring-slate-300" },
  total: { color: "#8B5A3C", label: "text-[#6B3F24] ring-[#E5D3C3] text-[11px]" },
};

// `shift` (mm) mueve el módulo a lo largo de su pared; solo es distinto de 0 en la vista explotada.
const placement = (g, spaceW, shift = 0) => {
  const w = g.outer.width;
  if (g.wall === "B") return { position: [0, g.elevation * S, (g.x + w + shift) * S], rotation: [0, Math.PI / 2, 0] };
  if (g.wall === "C") return { position: [spaceW * S, g.elevation * S, (g.x + shift) * S], rotation: [0, -Math.PI / 2, 0] };
  return { position: [(g.x + shift) * S, g.elevation * S, 0], rotation: [0, 0, 0] };
};

// Columnas y vigas en su pared.
const obstacleMesh = (o, spaceW, H) => {
  const d = Number(o.depth) || DEFAULT_OBSTACLE_DEPTH, w = Number(o.width), h = Number(o.height) || H;
  const u = (Number(o.x) || 0) + w / 2, y = (Number(o.y) || 0) + h / 2;
  if (o.wall === "B") return { position: [d / 2, y, u], size: [d, h, w] };
  if (o.wall === "C") return { position: [spaceW - d / 2, y, u], size: [d, h, w] };
  return { position: [u, y, d / 2], size: [w, h, d] };
};

const prefersReducedMotion = () => typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const duration = () => (prefersReducedMotion() ? 0 : ANIMATION_SECONDS);

// Valor que se acerca al objetivo en ANIMATION_SECONDS (0 s con «reducir movimiento»). Solo vuelve a pintar mientras se mueve.
const useAnimated = (target) => {
  const [value, setValue] = useState(target);
  const current = useRef(target);
  useFrame((_, delta) => {
    if (current.current === target) return;
    current.current = stepToward(current.current, target, Math.min(delta, 0.1), duration());
    setValue(current.current);
  });
  return value;
};

// Igual que useAnimated, para un conjunto de valores { clave: 0..1 } (la apertura de cada cajón).
const useAnimatedMap = (targets) => {
  const [, setTick] = useState(0);
  const current = useRef({ ...targets });
  useFrame((_, delta) => {
    let changed = false;
    const next = {};
    for (const [k, t] of Object.entries(targets)) {
      const c = current.current[k] ?? 0;
      next[k] = c === t ? t : stepToward(c, t, Math.min(delta, 0.1), duration());
      if (next[k] !== c) changed = true;
    }
    if (changed) { current.current = next; setTick((n) => n + 1); }
  });
  return current.current;
};

const toScene = (v) => v.map((n) => n * S);

// Dibuja cotas ya calculadas (en mm, en el sistema de coordenadas del grupo que las contiene).
// `assembled`: la vista está separada y la cota es la del mueble montado (línea discontinua y «montado»).
const Dimensions = ({ lines, kind = "piece", testPrefix = "dim", assembled = false }) => {
  const st = DIM_STYLE[kind];
  const dash = assembled ? { dashed: true, dashSize: 0.035, gapSize: 0.02 } : {};
  return (
    <group>
      {lines.map((d) => (
        <group key={d.axis}>
          <Line points={[toScene(d.from), toScene(d.to)]} color={st.color} lineWidth={1.5} depthTest={false} renderOrder={10} {...dash} />
          {d.ticks.map((tk, i) => <Line key={i} points={tk.map(toScene)} color={st.color} lineWidth={1.5} depthTest={false} renderOrder={10} />)}
          <Html position={toScene(d.label)} center zIndexRange={[20, 10]} style={{ pointerEvents: "none" }}>
            <div className={`whitespace-nowrap rounded bg-white/95 px-1.5 py-0.5 font-mono text-[10px] font-semibold shadow-sm ring-1 ${st.label}`} data-testid={`${testPrefix}-${d.axis}`}>
              {formatMm(d.value)} mm{assembled ? <span className="font-sans font-normal text-slate-500"> · {t("montado")}</span> : null}
            </div>
          </Html>
        </group>
      ))}
    </group>
  );
};

const Piece = ({ box, outer, view, g, selected, picked, showPieceDims, onPick, onToggleDrawer, objectName }) => {
  const p = placeBox(box, outer, view);
  if (!p.visible) return null;
  const selectable = !!onPick && isSelectable(box);
  const isDrawer = box.drawerIndex != null && !!onToggleDrawer;
  const handlers = selectable ? {
    onClick: (e) => { e.stopPropagation(); onPick(); },
    // Doble clic sobre cualquier pieza de un cajón (frente o caja): abrirlo o cerrarlo. Un clic solo selecciona.
    onDoubleClick: isDrawer ? (e) => { e.stopPropagation(); onToggleDrawer(box.drawerIndex); } : undefined,
    onPointerOver: (e) => { e.stopPropagation(); document.body.style.cursor = "pointer"; },
    onPointerOut: () => { document.body.style.cursor = ""; },
  } : {};
  const content = (pos) => (
    <group position={pos}>
      {/* name + userData: el seguidor de la tarjeta encuentra la pieza y mide solo sus mallas (no las cotas). */}
      <mesh castShadow name={objectName} userData={{ mcPiece: true }} {...handlers}>
        <boxGeometry args={[p.size.x * S, p.size.y * S, p.size.z * S]} />
        <meshStandardMaterial color={g.colors[box.role] || g.colors.carcass} transparent={g.visual_only} opacity={g.visual_only ? 0.5 : 1}
          emissive={picked ? HIGHLIGHT : "#000000"} emissiveIntensity={picked ? 0.45 : 0} />
        <Edges color={picked ? "#C2410C" : selected ? HIGHLIGHT : "#3f3f46"} />
      </mesh>
      {/* Pieza: solo largo y ancho; el espesor no se acota. */}
      {picked && showPieceDims && <Dimensions lines={pieceDimensionLines(p.size, box.part?.thickness, box.part)} />}
    </group>
  );
  if (p.pivot) {
    // Puerta: el grupo gira alrededor del eje de la bisagra y la caja queda desplazada respecto a él.
    return (
      <group position={[p.pivot.x * S, p.pivot.y * S, p.pivot.z * S]} rotation={[0, p.angleY, 0]}>
        {content([(p.center.x - p.pivot.x) * S, 0, (p.center.z - p.pivot.z) * S])}
      </group>
    );
  }
  return content([p.center.x * S, p.center.y * S, p.center.z * S]);
};

const Module = ({ g, spaceW, showFronts, selected, onSelect, countertop, view, shift, pickedKey, onPick, dims, drawersAll, drawerOverrides, onToggleDrawer }) => {
  const pl = placement(g, spaceW, shift);
  const fractions = useAnimatedMap(drawerTargets(g, drawersAll, drawerOverrides));
  const v = { ...view, drawerOffsets: drawerOffsets(g, fractions) };
  const showCountertop = countertop && countertop.mode !== "excluded" && isBase(g) && !view.interior;
  const ctBox = { role: "countertop", b: [0, g.outer.height, 0, g.outer.width, 30, g.outer.total_depth + 20] };
  const ct = showCountertop ? placeBox(ctBox, g.outer, v) : null;
  const toggle = onToggleDrawer && ((i) => { const d = g.drawers.find((x) => x.index === i); if (d) onToggleDrawer(d.key); });
  return (
    <group {...pl} name={moduleObjectName(g.id)} onClick={(e) => { e.stopPropagation(); onSelect?.(g.id); }}>
      {/* El índice se toma de g.boxes completo, para que la clave no cambie al ocultar frentes. */}
      {g.boxes.map((bx, i) => (showFronts || bx.role !== "front") && (
        <Piece key={i} box={bx} outer={g.outer} view={v} g={g} selected={selected} showPieceDims={dims.pieceKey === pieceKey(g.id, i)} onToggleDrawer={toggle}
          objectName={pieceKey(g.id, i)} picked={pickedKey === pieceKey(g.id, i)} onPick={onPick && (() => { onSelect?.(g.id); onPick(pieceKey(g.id, i)); })} />
      ))}
      {ct && (
        <mesh position={[ct.center.x * S, ct.center.y * S, ct.center.z * S]}>
          <boxGeometry args={[g.outer.width * S, 30 * S, (g.outer.total_depth + 20) * S]} />
          <meshStandardMaterial color={countertop.mode === "visual" ? "#A8A29E" : "#57534E"} transparent opacity={countertop.mode === "visual" ? 0.75 : 1} />
        </mesh>
      )}
      {/* Por módulo: solo el módulo seleccionado, sobre el mueble montado. */}
      {dims.moduleId === g.id && <Dimensions kind="module" testPrefix={`mdim-${g.id}`} lines={moduleDimensionLines(g.outer)} assembled={view.explosion > 0} />}
    </group>
  );
};

/**
 * DEV-024: coloca la cámara y el objetivo de OrbitControls solo cuando cambia `request.key` (carga del diseño, botón
 * de vista o «Restablecer»). Editar medidas o materiales cambia `bounds`, pero no mueve la cámara.
 * `onUserMove`: el usuario gira o acerca a mano (la vista elegida deja de estar marcada).
 */
const CameraRig = ({ request, bounds, onUserMove }) => {
  const { camera, controls, size } = useThree();
  const applied = useRef(null);
  useEffect(() => {
    if (!controls || !request || applied.current === request.key) return;
    const f = fitView(bounds, request.view, { fov: camera.fov, aspect: size.width / Math.max(1, size.height) });
    camera.position.set(...f.position);
    controls.target.set(...f.target);
    camera.updateProjectionMatrix();
    controls.update();
    applied.current = request.key;
  }, [request, controls, bounds, camera, size]);
  useEffect(() => {
    if (!controls || !onUserMove) return undefined;
    controls.addEventListener("start", onUserMove);
    return () => controls.removeEventListener("start", onUserMove);
  }, [controls, onUserMove]);
  return null;
};

/**
 * DEV-025: intersección entre dos módulos (del servidor), como caja roja semitransparente en su pared. No recibe
 * clics ni escribe profundidad, para no tapar ni impedir seleccionar las piezas. Se oculta en la vista explotada,
 * donde los módulos ya no están en su posición de montaje.
 */
const CollisionZone = ({ zone, spaceW }) => {
  const zb = zoneBox3D(zone);
  return (
    <group {...placement(zb.placementGeom, spaceW)}>
      <mesh position={toScene(zb.center)} raycast={() => null} renderOrder={5} name={`collision:${zone.key}`}>
        <boxGeometry args={toScene(zb.size)} />
        <meshStandardMaterial color="#DC2626" transparent opacity={0.35} depthWrite={false} emissive="#7F1D1D" emissiveIntensity={0.25} />
        <Edges color="#B91C1C" />
      </mesh>
    </group>
  );
};

const Scene = ({ mods, space, W, H, D, showFronts, selectedId, onSelect, explosion, interior, doorsOpen, pickedKey, onPick, dimMode, drawersAll, drawerOverrides, onToggleDrawer, trackName, onTargetRect, cameraRig, collisionZones = [] }) => {
  const dims = visibleDimensions(dimMode, { selectedId, pickedKey });
  const exp = useAnimated(explosion);
  const open = useAnimated(doorsOpen);
  const offsets = explosionOffsets(mods, exp);
  const clearances = moduleClearances(mods, space);
  const ct = space.countertop;
  return (
    <>
      <color attach="background" args={["#FBF5EE"]} />
      <ambientLight intensity={0.75} />
      <directionalLight position={[2, 4, 3]} intensity={1.1} castShadow />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[(W * S) / 2, 0, (D * S) / 2]} receiveShadow>
        <planeGeometry args={[W * S, D * S]} />
        <meshStandardMaterial color="#E7DED4" />
      </mesh>
      <mesh position={[(W * S) / 2, (H * S) / 2, -0.001]}>
        <planeGeometry args={[W * S, H * S]} />
        <meshStandardMaterial color="#FFFDF9" />
      </mesh>
      <mesh position={[-0.001, (H * S) / 2, (D * S) / 2]} rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[D * S, H * S]} />
        <meshStandardMaterial color="#F7F1EA" />
      </mesh>
      {(space.obstacles || []).filter((o) => o.width && SOLID_OBSTACLES.includes(o.type)).map((o, i) => {
        const m = obstacleMesh(o, W, H);
        return (
          <mesh key={i} position={toScene(m.position)}>
            <boxGeometry args={toScene(m.size)} />
            <meshStandardMaterial color="#9CA3AF" transparent opacity={0.6} />
          </mesh>
        );
      })}
      {mods.map((g) => <Module key={g.id} g={g} spaceW={W} showFronts={showFronts} selected={g.id === selectedId} onSelect={onSelect} countertop={ct}
        view={{ explosion: exp, interior, open, clearance: clearances[g.id] }} shift={offsets[g.id] || 0} pickedKey={pickedKey} onPick={onPick}
        dims={dims} drawersAll={drawersAll} drawerOverrides={drawerOverrides} onToggleDrawer={onToggleDrawer} />)}
      {exp === 0 && collisionZones.map((z) => <CollisionZone key={z.key} zone={z} spaceW={W} />)}
      {/* Medidas totales: límites reales del conjunto montado (no de la habitación). */}
      {dims.total && <Dimensions kind="total" testPrefix="tdim" lines={totalDimensionLines(assemblyBounds(mods, W))} assembled={exp > 0} />}
      {trackName && <SelectionTracker key={trackName} name={trackName} onRect={onTargetRect} />}
      {ct?.mode === "visual" && !interior && mods.some(isBase) && (
        <Html position={[0.05, 1.05, 0.6]}><div className="whitespace-nowrap rounded bg-[var(--mc-orange)] px-2 py-0.5 text-[10px] text-white" data-testid="countertop-3d-note">{t("Encimera solo visualización · no cotizada")}</div></Html>
      )}
      {/* Con controles de cámara (editor), el objetivo lo fija CameraRig; sin ellos (portal), el de siempre. */}
      {cameraRig ? <OrbitControls makeDefault enableDamping /> : <OrbitControls target={[(W * S) / 2, 0.9, 0.4]} makeDefault enableDamping />}
      {cameraRig && <CameraRig {...cameraRig} />}
    </>
  );
};

const moduleObjectName = (id) => `module:${id}`;

/**
 * Dentro del lienzo: mide en cada fotograma el rectángulo de pantalla que ocupa el objeto `name` (solo sus mallas
 * de pieza, no las cotas) proyectando las 8 esquinas de su caja envolvente. Solo avisa (`onRect`) si el rectángulo
 * se mueve más de MOVE_THRESHOLD píxeles, así la tarjeta no tiembla y no se recalcula mientras la cámara está quieta.
 */
const SelectionTracker = ({ name, onRect }) => {
  const { camera, size, scene } = useThree();
  const last = useRef(undefined);
  const box = useMemo(() => new Box3(), []);
  const tmp = useMemo(() => new Box3(), []);
  const v = useMemo(() => new Vector3(), []);
  useFrame(() => {
    const obj = scene.getObjectByName(name);
    let rect = null;
    if (obj) {
      box.makeEmpty();
      obj.updateWorldMatrix(true, true);
      obj.traverseVisible((o) => { if (o.userData?.mcPiece && o.geometry) { tmp.setFromObject(o); box.union(tmp); } });
      if (!box.isEmpty()) {
        const pts = [];
        for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
          v.set(x, y, z).project(camera);
          if (v.z < 1) pts.push({ x: ((v.x + 1) / 2) * size.width, y: ((1 - v.y) / 2) * size.height }); // delante de la cámara
        }
        rect = rectFromPoints(pts);
      }
    }
    if (last.current === undefined || !sameRect(rect, last.current)) { last.current = rect; onRect(rect); }
  });
  return null;
};

// Rectángulos de los controles del editor superpuestos al visor (marcados con data-viewer-overlay), en px del visor.
const overlayRects = (wrapper) => {
  const parent = wrapper?.parentElement;
  if (!parent) return [];
  const base = wrapper.getBoundingClientRect();
  return [...parent.querySelectorAll("[data-viewer-overlay]")].map((el) => {
    const r = el.getBoundingClientRect();
    return { x0: r.left - base.left, y0: r.top - base.top, x1: r.right - base.left, y1: r.bottom - base.top };
  });
};

/**
 * Tarjeta contextual compacta: nombre y medidas principales, detalles desplegables. Se coloca junto al rectángulo
 * que ocupa la selección en pantalla, sin taparla ni tapar los controles (ver lib/cardPlacement.js).
 * No dibuja cotas: es información técnica, independiente del menú «Cotas».
 */
const ContextCard = ({ wrapperRef, target, title, subtitle, summary, details, drawer, onClose, testId }) => {
  const cardRef = useRef(null);
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState(null);
  const prev = useRef(null);
  useLayoutEffect(() => {
    const wrapper = wrapperRef.current, card = cardRef.current;
    if (!wrapper || !card || target === undefined) return; // aún sin medir: se espera oculta, sin saltos
    const view = { w: wrapper.clientWidth, h: wrapper.clientHeight };
    const p = placeCard(target, { w: card.offsetWidth, h: card.offsetHeight }, view, overlayRects(wrapper), prev.current);
    prev.current = p;
    setPos((cur) => (cur && Math.abs(cur.left - p.left) < 1 && Math.abs(cur.top - p.top) < 1 && cur.side === p.side ? cur : { ...p, animate: !!cur }));
  }, [target, open, title, wrapperRef]);
  return (
    <div ref={cardRef} role="dialog" aria-label={title} data-testid={testId} data-side={pos?.side}
      className="absolute z-20 w-max min-w-[10rem] max-w-[15rem] rounded-xl bg-white/95 px-2.5 py-2 text-[11px] leading-tight shadow-md ring-1 ring-black/5 backdrop-blur"
      style={{ left: pos?.left ?? 0, top: pos?.top ?? 0, visibility: pos ? "visible" : "hidden", transition: pos?.animate ? "left 180ms ease-out, top 180ms ease-out" : "none" }}>
      <div className="flex items-start gap-1.5">
        <div className="min-w-0 flex-1">
          <p className="truncate font-display text-[12px] font-semibold text-slate-900" data-testid={`${testId}-title`}>{title}</p>
          <p className="font-mono text-[11px] text-[#6B3F24]" data-testid={`${testId}-summary`}>{summary}</p>
        </div>
        <button onClick={onClose} aria-label={t("Cerrar")} className="-mr-1 -mt-0.5 rounded-full p-0.5 text-slate-400 hover:bg-[var(--mc-chestnut-soft)] hover:text-slate-700" data-testid={`${testId}-close`}><X size={12} /></button>
      </div>
      <div className="mt-1.5 flex items-center gap-1">
        {drawer && (
          <button onClick={drawer.onToggle} className="rounded-full bg-[var(--mc-chestnut)] px-2 py-0.5 text-[10px] text-white" data-testid="piece-drawer-toggle" title={t("También con doble clic sobre el cajón")}>
            {drawer.open ? t("Cerrar cajón") : t("Abrir cajón")}
          </button>
        )}
        {details.length > 0 && (
          <button onClick={() => setOpen(!open)} aria-expanded={open} className="ml-auto flex items-center gap-0.5 rounded-full px-1.5 py-0.5 text-[10px] text-slate-500 hover:bg-[var(--mc-chestnut-soft)]" data-testid={`${testId}-details-btn`}>
            {t("Detalles")} <ChevronDown size={11} className={open ? "rotate-180" : ""} />
          </button>
        )}
      </div>
      {open && (
        <dl className="mt-1.5 grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5 border-t border-[var(--mc-line,#eee)] pt-1.5" data-testid={`${testId}-details`}>
          {subtitle && <div className="contents"><dt className="text-slate-500">{t("Módulo")}</dt><dd className="text-slate-800">{subtitle}</dd></div>}
          {details.map(([k, val]) => (
            <div key={k} className="contents"><dt className="text-slate-500">{t(k)}</dt><dd className="text-slate-800" data-testid={`piece-row-${k}`}>{val}</dd></div>
          ))}
          {drawer?.illustrative && <p className="col-span-2 mt-0.5 text-[10px] text-slate-400">{t("Posición de la caja en 3D ilustrativa (no la calcula el motor).")}</p>}
        </dl>
      )}
    </div>
  );
};

/**
 * Props opcionales (por defecto, el visor de siempre):
 * - explosion 0..1, interior, doorsOpen 0..1: vista de montaje.
 * - drawersOpen: abre (true) o cierra (false) todos los cajones; cada cajón se puede invertir con doble clic.
 * - piecesSelectable: permite tocar una pieza para ver sus datos (solo si la geometría trae `part`).
 * - modulesSelectable: permite tocar un módulo para ver su tarjeta de medidas, sin seleccionar piezas.
 * - dimMode: "off" | "total" (conjunto) | "module" (módulo seleccionado) | "piece" (pieza seleccionada).
 * - cameraControls (DEV-024): encuadre automático y botones de vista (3D, frente, lado, planta, restablecer).
 * - collisionZones (DEV-025): zonas de intersección entre módulos (lib/collisionZones.js), en rojo semitransparente.
 */
export const Viewer3D = ({ geometry = [], space = {}, showFronts = true, selectedId, onSelect, explosion = 0, interior = false, doorsOpen = 0,
  drawersOpen = false, piecesSelectable = false, modulesSelectable = false, dimMode = "off", testId = "viewer-3d", cameraControls = false,
  collisionZones = [] }) => {
  const [pickedKey, setPickedKey] = useState(null);
  const [drawerOverrides, setDrawerOverrides] = useState({});
  useEffect(() => { setDrawerOverrides({}); }, [drawersOpen]); // el botón general abre o cierra TODOS
  const mods = geometry.filter((g) => g.visible);
  const W = Number(space.width) || Math.max(1500, ...mods.map((g) => g.x + g.outer.width));
  const H = Number(space.height) || 2400;
  const D = 2500;
  const found = piecesSelectable ? findPiece(mods, pickedKey) : null;
  const activeKey = found ? pickedKey : null;
  const toggleDrawer = (key) => setDrawerOverrides((o) => ({ ...o, [key]: !drawerIsOpen(key, drawersOpen, o) }));
  const foundDrawer = found && found.box.drawerIndex != null ? found.module.drawers?.find((d) => d.index === found.box.drawerIndex) : null;
  // Tarjeta de módulo: si hay un módulo seleccionado y ninguna pieza (y no se ha cerrado la tarjeta de ese módulo).
  const [dismissedModule, setDismissedModule] = useState(null);
  useEffect(() => { setDismissedModule(null); }, [selectedId]);
  // modulesSelectable: tarjeta de módulo sin selección de piezas (visor del cliente, solo lectura).
  const selModule = (piecesSelectable || modulesSelectable) && !found && selectedId && dismissedModule !== selectedId ? mods.find((g) => g.id === selectedId) : null;
  const wrapperRef = useRef(null);
  // undefined = el seguidor aún no ha medido (la tarjeta espera oculta); null = la selección no se ve en pantalla.
  const [targetRect, setTargetRect] = useState(undefined);
  const trackName = found ? activeKey : selModule ? moduleObjectName(selModule.id) : null;
  useEffect(() => { setTargetRect(undefined); }, [trackName]);
  const deselect = () => { setPickedKey(null); setDismissedModule(selectedId); };

  // DEV-024, controles de cámara (solo si `cameraControls`; el portal no los usa y no cambia).
  // Encuadre automático al cargar el diseño, al cambiar de espacio y al añadir el primer módulo; nunca al editar
  // medidas o materiales. Botones: vistas 3D, frente, lado y planta; «Restablecer» vuelve a encuadrar la vista elegida.
  const bounds = framingBounds(assemblyBounds(mods, W), space);
  const [camReq, setCamReq] = useState(null);
  const [activeView, setActiveView] = useState("3d");
  const autoKey = `${space.id ?? ""}|${mods.length > 0}`;
  useEffect(() => {
    if (!cameraControls) return;
    setCamReq({ view: "3d", key: `auto|${autoKey}|${Date.now()}` });
    setActiveView("3d");
  }, [cameraControls, autoKey]);
  const showView = (view) => { setActiveView(view); setCamReq({ view, key: `${view}|${Date.now()}` }); };
  const userMoved = useMemo(() => () => setActiveView(null), []);
  const cameraRig = cameraControls ? { request: camReq, bounds, onUserMove: userMoved } : null;

  return (
    <div ref={wrapperRef} className="relative h-full w-full" data-testid={testId}>
      <Canvas camera={{ position: [W * S * 0.5, 1.6, 3.6], fov: 45 }} shadows dpr={[1, 2]} onPointerMissed={deselect}>
        <Scene mods={mods} space={space} W={W} H={H} D={D} showFronts={showFronts} selectedId={selectedId} onSelect={onSelect}
          explosion={explosion} interior={interior} doorsOpen={doorsOpen} dimMode={dimMode}
          drawersAll={drawersOpen} drawerOverrides={drawerOverrides} onToggleDrawer={piecesSelectable ? toggleDrawer : null}
          pickedKey={activeKey} onPick={piecesSelectable ? setPickedKey : null} trackName={trackName} onTargetRect={setTargetRect}
          cameraRig={cameraRig} collisionZones={collisionZones} />
      </Canvas>
      {cameraControls && (
        <div data-viewer-overlay role="toolbar" aria-label={t("Vistas de cámara")} data-testid="camera-views"
          className="absolute bottom-3 right-3 z-10 flex items-center gap-0.5 rounded-full bg-white/90 p-1 text-xs shadow-sm backdrop-blur">
          {CAMERA_VIEWS.map(([k, label, title]) => (
            <button key={k} type="button" onClick={() => showView(k)} title={t(title)} aria-label={t(title)} aria-pressed={activeView === k}
              data-testid={`camera-view-${k}`}
              className={`min-h-8 min-w-9 rounded-full px-2.5 py-1 ${activeView === k ? "bg-[var(--mc-ink)] text-white" : "hover:bg-[var(--mc-chestnut-soft)]"}`}>{t(label)}</button>
          ))}
          <button type="button" onClick={() => showView(activeView || "3d")} title={t("Restablecer vista: encuadrar todo el conjunto")} aria-label={t("Restablecer vista")}
            data-testid="camera-reset" className="flex min-h-8 min-w-8 items-center justify-center rounded-full px-2 py-1 hover:bg-[var(--mc-chestnut-soft)]">
            <RotateCcw size={14} />
          </button>
        </div>
      )}
      {found && (
        <ContextCard key={activeKey} wrapperRef={wrapperRef} target={targetRect} testId="piece-panel"
          title={pieceTitle(found.box)} subtitle={sysText(found.module.name)} summary={pieceSummary(found.box)} details={pieceDetailRows(found.box)}
          drawer={foundDrawer ? { open: drawerIsOpen(foundDrawer.key, drawersOpen, drawerOverrides), onToggle: () => toggleDrawer(foundDrawer.key), illustrative: !!found.box.illustrative } : null}
          onClose={deselect} />
      )}
      {selModule && (
        <ContextCard key={selModule.id} wrapperRef={wrapperRef} target={targetRect} testId="module-card"
          title={sysText(selModule.name)} summary={moduleSummary(selModule)} details={moduleDetailRows(selModule)}
          onClose={() => setDismissedModule(selModule.id)} />
      )}
    </div>
  );
};

export default Viewer3D;
