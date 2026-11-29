import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useParams, useSearchParams, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Undo2, Redo2, Box, Square, Eye, EyeOff, Cloud, CloudOff, Loader2, Sparkles, Copy, Layers, DoorOpen, Ruler, Archive, ChevronDown, AlertTriangle, ChevronLeft } from "lucide-react";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "../components/ui/alert-dialog";
import { Button } from "../components/ui/button";
import { createSaveController, draftRecord, leaveDraft, readDraft, recoverDraft } from "../lib/saveController";
import { DropdownMenu, DropdownMenuContent, DropdownMenuRadioGroup, DropdownMenuRadioItem, DropdownMenuTrigger } from "../components/ui/dropdown-menu";
import { DIM_MODES } from "../lib/pieceInfo";
import { projectProfile } from "../lib/effectiveRules";
import { Switch } from "../components/ui/switch";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { toGeometry } from "../lib/geometry";
import { collisionZones } from "../lib/collisionZones";
import { statusLabel } from "../lib/format";
import { spaceName, t } from "../lib/i18n";
import { Elevation2D } from "../components/Elevation2D";
import { Viewer3D } from "../components/Viewer3D";
import { Warnings } from "../components/Warnings";
import { StageNav } from "../components/StageNav";
import { SpacePanel } from "./editor/SpacePanel";
import { ModulePanel } from "./editor/ModulePanel";
import { AddModule } from "./editor/AddModule";
import { PartsPanel } from "./editor/PartsPanel";
import { CostsPanel } from "./editor/CostsPanel";
import { QuotesPanel } from "./editor/QuotesPanel";
import { NextSteps } from "./editor/NextSteps";
import { fabricationOf } from "../lib/fabrication";
import { isAiSessionProject } from "../lib/aiSession";
import { Assistant } from "./editor/Assistant";

const TABS = [["space", "1 · Espacio"], ["design", "2 · Diseño"], ["parts", "3 · Despiece"], ["costs", "4 · Costes"], ["quotes", "5 · Cotización"]];
const KEYS = ["name", "status", "spaces", "pricing", "commercial", "cut_settings", "ai_mode", "client_id", "last_step"];
const DIM_HINTS = {
  off: "Ninguna medida visible",
  total: "Ancho, alto y fondo del conjunto",
  module: "Toca un módulo para ver sus medidas",
  piece: "Toca una pieza para ver su largo y ancho",
};

export default function Editor() {
  const { id } = useParams();
  const [sp, setSp] = useSearchParams();
  const nav = useNavigate();
  const { session } = useAuth();
  const [proj, setProj] = useState(null);
  const [compute, setCompute] = useState(null);
  const [cat, setCat] = useState({ materials: [], edgebands: [], hardware: [], templates: [] });
  const [hist, setHist] = useState({ past: [], future: [] });
  const [saveState, setSaveState] = useState("saved");
  const [sel, setSel] = useState(null);
  const [spaceIdx, setSpaceIdx] = useState(0);
  const [view, setView] = useState("2d");
  const [wall, setWall] = useState("A");
  const [fronts, setFronts] = useState(true);
  const [explosion, setExplosion] = useState(0); // 0 = ensamblado, 1 = piezas separadas (solo visual)
  const [interior, setInterior] = useState(false);
  const [doorsOpen, setDoorsOpen] = useState(false);
  const [dimMode, setDimMode] = useState("off"); // cotas 3D: off | total | module | piece
  const [drawersOpen, setDrawersOpen] = useState(false);
  const timer = useRef(null);
  const latest = useRef(null);
  const tab = sp.get("tab") || "space";
  const draftKey = `mc:draft:${id}`;

  useEffect(() => {
    Promise.all([api.get(`/projects/${id}`), ...["materials", "edgebands", "hardware", "templates"].map((k) => api.get(`/catalog/${k}`))])
      .then(([p, m, e, h, t]) => {
        // DEV-021: un borrador dañado ya no impide abrir el proyecto, y ninguno sobrescribe el servidor sin confirmar.
        const r = recoverDraft(p.data.project, readDraft(localStorage.getItem(draftKey)));
        const project = r.project;
        if (r.discard) localStorage.removeItem(draftKey); // el servidor ya tiene esos cambios
        if (r.recovered) {
          latest.current = project;
          if (r.conflict) {
            ctl.markConflict();
            toast.warning(t("Hay cambios de este dispositivo sin guardar por un conflicto de versiones. Elige qué versión conservar."));
          } else {
            // DEV-022: "pending" = cambios que no terminaron de guardarse al salir. Se guardan con su versión base:
            // si el servidor cambió entretanto, aparece el conflicto en lugar de sobrescribir.
            toast.info(r.kind === "pending" ? t("Recuperamos cambios que no se habían terminado de guardar al salir.")
              : t("Recuperamos cambios guardados en este dispositivo sin conexión."));
            setTimeout(() => flush(), 300);
          }
        }
        setProj(project);
        setCompute(p.data.compute);
        setCat({ materials: m.data, edgebands: e.data, hardware: h.data, templates: t.data });
      })
      .catch((e) => { toast.error(errMsg(e)); nav("/trabajos"); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  // Guardado en serie con detección de conflictos (DEV-021, lib/saveController.js). Si llega otro guardado mientras uno
  // está en curso, se repite al terminar con la versión nueva. Con 409, los cambios locales se conservan en el
  // dispositivo y no se envían hasta que el usuario elige, con confirmación, qué versión conservar.
  const getBody = () => (latest.current ? Object.fromEntries(KEYS.map((k) => [k, latest.current[k]])) : null);
  const ctl = useMemo(() => createSaveController({
    send: async (body, { force }) => (await api.put(`/projects/${id}`, { ...body, base_version: latest.current.version, ...(force ? { force: true } : {}) })).data,
    onSaved: (data) => {
      latest.current = { ...latest.current, version: data.project.version, updated_at: data.project.updated_at };
      setProj((cur) => ({ ...cur, version: data.project.version, updated_at: data.project.updated_at, spaces: cur.spaces.map((s, i) => ({ ...s, id: data.project.spaces[i]?.id || s.id })) }));
      setCompute(data.compute);
    },
    onState: setSaveState,
    onError: (e) => toast.error(errMsg(e)),
    storeDraft: (body, kind) => localStorage.setItem(draftKey, JSON.stringify(draftRecord(body, kind, latest.current?.version))),
    clearDraft: () => localStorage.removeItem(draftKey),
  }), [id, draftKey]);
  const flush = useCallback(async () => {
    timer.current = null; // ya no hay guardado programado
    return ctl.save(getBody);
  }, [ctl]); // eslint-disable-line react-hooks/exhaustive-deps

  // Resolver un conflicto de versiones. Solo se llama desde los diálogos de confirmación.
  const [resolving, setResolving] = useState(false);
  const keepLocalChanges = async () => {
    clearTimeout(timer.current);
    timer.current = null;
    setResolving(true);
    try { await ctl.keepLocal(getBody); } finally { setResolving(false); }
    if (!ctl.isConflict()) toast.success(t("Tus cambios se guardaron. El servidor conserva una copia de la versión anterior."));
  };
  const loadServerVersion = async () => {
    clearTimeout(timer.current);
    timer.current = null;
    setResolving(true);
    try {
      const { data } = await api.get(`/projects/${id}`);
      ctl.useServer();
      latest.current = data.project;
      setProj(data.project);
      setCompute(data.compute);
      setHist({ past: [], future: [] });
      setSpaceIdx(0);
      setSel(null);
      toast.success(t("Se cargó la versión del servidor."));
    } catch (e) {
      toast.error(errMsg(e)); // sigue en conflicto: los cambios locales continúan a salvo
    } finally {
      setResolving(false);
    }
  };

  useEffect(() => {
    const on = () => saveState === "offline" && flush();
    window.addEventListener("online", on);
    return () => window.removeEventListener("online", on);
  }, [saveState, flush]);

  // DEV-022: salir con cambios sin guardar (cerrar, recargar, cambiar de página o de pestaña en el móvil).
  // 1. Los cambios se copian al borrador del dispositivo en el momento (localStorage es síncrono), y al volver se
  //    recuperan con su versión base (si el servidor cambió, conflicto; nunca se sobrescribe sin confirmar).
  // 2. Si había un guardado programado, se lanza ya; si termina, borra el borrador.
  // 3. Al cerrar o recargar, el navegador pide confirmación. Con todo guardado no hay aviso ni borrador.
  const saveStateRef = useRef(saveState);
  saveStateRef.current = saveState;
  useEffect(() => {
    const keepPending = () => {
      const d = leaveDraft(saveStateRef.current, ctl.isConflict(), getBody(), latest.current?.version);
      if (d) localStorage.setItem(draftKey, JSON.stringify(d));
      if (timer.current && !ctl.isConflict()) { clearTimeout(timer.current); flush(); }
      return !!d;
    };
    const onBeforeUnload = (e) => {
      if (!keepPending()) return;
      e.preventDefault();
      e.returnValue = ""; // algunos navegadores lo necesitan para mostrar el aviso
    };
    const onVisibility = () => { if (document.visibilityState === "hidden") keepPending(); };
    window.addEventListener("beforeunload", onBeforeUnload);
    window.addEventListener("pagehide", keepPending);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
      window.removeEventListener("pagehide", keepPending);
      document.removeEventListener("visibilitychange", onVisibility);
      keepPending(); // salir del editor dentro de la app: se conserva y se sigue guardando
    };
  }, [ctl, flush, draftKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const commit = (next, record = true) => {
    if (record) setHist((h) => ({ past: [...h.past.slice(-40), Object.fromEntries(KEYS.map((k) => [k, proj[k]]))], future: [] }));
    const merged = { ...proj, ...next };
    setProj(merged);
    latest.current = merged;
    setSaveState(ctl.isConflict() ? "conflict" : "pending");
    clearTimeout(timer.current);
    timer.current = setTimeout(flush, 700);
  };
  const undo = () => {
    if (!hist.past.length) return;
    const prev = hist.past[hist.past.length - 1];
    setHist({ past: hist.past.slice(0, -1), future: [Object.fromEntries(KEYS.map((k) => [k, proj[k]])), ...hist.future] });
    commit(prev, false);
  };
  const redo = () => {
    if (!hist.future.length) return;
    const nx = hist.future[0];
    setHist({ past: [...hist.past, Object.fromEntries(KEYS.map((k) => [k, proj[k]]))], future: hist.future.slice(1) });
    commit(nx, false);
  };

  const mats = useMemo(() => Object.fromEntries(cat.materials.map((m) => [m.id, m])), [cat.materials]);
  const space = proj?.spaces[spaceIdx];
  const updateSpace = (patch) => commit({ spaces: proj.spaces.map((s, i) => (i === spaceIdx ? { ...s, ...patch } : s)) });
  const updateModule = (mid, patch) => updateSpace({ modules: space.modules.map((m) => (m.id === mid ? { ...m, ...patch } : m)) });
  const edgebands = useMemo(() => Object.fromEntries(cat.edgebands.map((e) => [e.id, e])), [cat.edgebands]);
  const geometry = useMemo(() => toGeometry((compute?.modules || []).filter((m) => m.space_id === space?.id), mats, edgebands), [compute, space?.id, mats, edgebands]);
  // Zonas de colisión del servidor (DEV-025) entre módulos del espacio visible. Solo se leen, no se detectan aquí.
  const zones = useMemo(() => collisionZones(compute?.warnings || [], geometry), [compute, geometry]);
  const module = space?.modules.find((m) => m.id === sel);
  const modCompute = compute?.modules.find((m) => m.id === sel);
  const aiOn = proj?.ai_mode !== "off";
  const setTab = (t) => { setSp({ tab: t }); if (proj && proj.last_step !== t) commit({ last_step: t }, false); };
  // Cambiar de etapa: si hay un guardado programado (p. ej. el campo que se acaba de dejar), se guarda antes,
  // así Despiece, Costes y Cotización muestran el cálculo de los últimos cambios.
  const [navBusy, setNavBusy] = useState(false);
  const goStage = async (t) => {
    if (t === tab) return;
    setTab(t); // registra last_step junto con lo pendiente (mismo estado del proyecto, sin copias desfasadas)
    window.scrollTo?.({ top: 0, behavior: "smooth" });
    if (timer.current) {
      clearTimeout(timer.current);
      setNavBusy(true);
      try { await flush(); } finally { setNavBusy(false); }
    }
  };

  if (!proj || !compute) return <div className="flex h-64 items-center justify-center"><Loader2 className="animate-spin" /></div>;
  const SaveIcon = { saved: Cloud, saving: Loader2, pending: Loader2, offline: CloudOff, error: CloudOff, conflict: AlertTriangle }[saveState] || Cloud;
  const errors = compute.warnings.filter((w) => w.level === "error").length;
  const fab = fabricationOf(compute);
  const fromAi = isAiSessionProject(session.company?.id, id);
  const fabOk = fab ? fab.ok : errors === 0;
  const ctx = { proj, compute, space, cat, mats, commit, updateSpace, updateModule, sel, setSel, aiOn, session, wall, setWall };

  return (
    <div className="space-y-4" data-testid="editor-page">
      {/* Diseño creado desde «Desde cero con IA» en esta pestaña: volver a las propuestas sin llamar otra vez a la IA. */}
      {fromAi && (
        <Button size="sm" variant="outline" className="w-fit" data-testid="back-to-proposals-btn"
          onClick={async () => { try { await flush(); } catch (e) { /* lo pendiente queda en el borrador del dispositivo */ } nav("/ia"); }}>
          <ChevronLeft size={16} className="mr-1" />{t("Volver a las propuestas")}
        </Button>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <input data-testid="project-name-input" value={proj.name} onChange={(e) => commit({ name: e.target.value }, false)}
          className="w-full min-w-0 bg-transparent font-display text-2xl font-bold focus:outline-none sm:w-auto sm:flex-1 sm:text-3xl" />
        <span className="rounded-full bg-[var(--mc-chestnut-soft)] px-3 py-1 text-xs text-[var(--mc-chestnut)]" data-testid="project-status">{statusLabel(proj.status)}</span>
        <span className="flex items-center gap-1 text-xs text-slate-500" data-testid="save-state">
          <SaveIcon size={14} className={saveState === "saving" || saveState === "pending" ? "animate-spin" : ""} />
          {t({ saved: "Guardado", saving: "Guardando…", pending: "Guardando…", offline: "Guardado en el dispositivo", error: "Error al guardar", conflict: "Conflicto: sin guardar" }[saveState])}
        </span>
        <button data-testid="undo-btn" onClick={undo} disabled={!hist.past.length} className="rounded-full p-2 hover:bg-white disabled:opacity-30" title={t("Deshacer")} aria-label={t("Deshacer")}><Undo2 size={18} /></button>
        <button data-testid="redo-btn" onClick={redo} disabled={!hist.future.length} className="rounded-full p-2 hover:bg-white disabled:opacity-30" title={t("Rehacer")} aria-label={t("Rehacer")}><Redo2 size={18} /></button>
        <button data-testid="duplicate-project-btn" title={t("Duplicar proyecto")} aria-label={t("Duplicar proyecto")} className="rounded-full p-2 hover:bg-white"
          onClick={async () => { const { data } = await api.post(`/projects/${id}/duplicate`); toast.success(t("Proyecto duplicado")); nav(`/proyecto/${data.id}`); }}><Copy size={18} /></button>
        <label className="flex items-center gap-2 rounded-full border bg-white px-3 py-1.5 text-xs" data-testid="ai-toggle">
          <Sparkles size={14} className={aiOn ? "text-[var(--mc-orange)]" : "text-slate-400"} />
          {aiOn ? t("IA activa") : t("Sin ayuda")}
          <Switch checked={aiOn} onCheckedChange={(v) => commit({ ai_mode: v ? "on" : "off" }, false)} data-testid="ai-toggle-switch" />
        </label>
      </div>

      {saveState === "conflict" && (
        <div role="alert" className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950" data-testid="save-conflict">
          <p className="flex items-center gap-2 font-semibold"><AlertTriangle size={16} className="shrink-0" />{t("Este proyecto cambió en otro dispositivo o pestaña.")}</p>
          <p className="mt-1 text-xs">{t("Tus cambios de aquí no se han guardado en el servidor, pero están a salvo en este dispositivo. Puedes seguir editando; no se guardará nada hasta que elijas qué versión conservar.")}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <AlertDialog>
              <AlertDialogTrigger asChild><Button size="sm" variant="outline" disabled={resolving} data-testid="conflict-load-server-btn">{t("Cargar la versión del servidor")}</Button></AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>{t("¿Descartar tus cambios de este dispositivo?")}</AlertDialogTitle>
                  <AlertDialogDescription>{t("Se cargará la versión guardada en el servidor. Los cambios que hiciste aquí y no se guardaron se perderán.")}</AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>{t("Cancelar")}</AlertDialogCancel>
                  <AlertDialogAction onClick={loadServerVersion} data-testid="conflict-load-server-confirm">{t("Cargar versión del servidor")}</AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
            <AlertDialog>
              <AlertDialogTrigger asChild><Button size="sm" disabled={resolving} data-testid="conflict-keep-local-btn">{t("Guardar mis cambios")}</Button></AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>{t("¿Sobrescribir la versión del servidor?")}</AlertDialogTitle>
                  <AlertDialogDescription>{t("Tus cambios reemplazarán los hechos en el otro dispositivo o pestaña. El servidor conserva una copia de la versión anterior.")}</AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>{t("Cancelar")}</AlertDialogCancel>
                  <AlertDialogAction onClick={keepLocalChanges} data-testid="conflict-keep-local-confirm">{t("Sobrescribir con mis cambios")}</AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        </div>
      )}

      <div className="no-scrollbar flex gap-1 overflow-x-auto" data-testid="editor-steps">
        {TABS.map(([k, l]) => (
          <button key={k} data-testid={`tab-${k}`} onClick={() => goStage(k)}
            className={`whitespace-nowrap rounded-full px-4 py-2 text-sm transition-colors ${tab === k ? "bg-[var(--mc-ink)] text-white" : "bg-white text-slate-600 hover:bg-[var(--mc-chestnut-soft)]"}`}>{t(l)}</button>
        ))}
      </div>

      {proj.spaces.length > 1 || tab === "space" || tab === "design" ? (
        <div className="flex flex-wrap items-center gap-2">
          {proj.spaces.map((s, i) => (
            <button key={s.id} data-testid={`space-tab-${i}`} onClick={() => { setSpaceIdx(i); setSel(null); }}
              className={`rounded-lg border px-3 py-1.5 text-sm ${i === spaceIdx ? "border-[var(--mc-chestnut)] bg-[var(--mc-chestnut-soft)]" : "bg-white"}`}>{spaceName(s.name)}</button>
          ))}
          {/* El espacio nuevo se guarda con el nombre predeterminado en español («Espacio N») y se muestra traducido. */}
          <button data-testid="add-space-btn" className="rounded-lg border border-dashed px-3 py-1.5 text-sm text-slate-500"
            onClick={() => { commit({ spaces: [...proj.spaces, { id: `tmp${Date.now()}`, name: `Espacio ${proj.spaces.length + 1}`, // i18n-ignore: dato guardado; spaceName() lo traduce al mostrarlo
              type: "otro", width: null, height: null, depth: null, measurements_confirmed: false, obstacles: [], photos: [], irregularities: [], countertop: { type: "laminado", mode: "excluded" }, modules: [] }] }); setSpaceIdx(proj.spaces.length); }}>+ {t("Espacio")}</button>
        </div>
      ) : null}

      {(tab === "space" || tab === "design") && (
        <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
          <div className="space-y-3">
            <div className="mc-card relative h-[46vh] overflow-hidden lg:h-[60vh]">
              <div data-viewer-overlay className="absolute left-3 top-3 z-10 flex gap-1 rounded-full bg-white/90 p-1 shadow-sm backdrop-blur">
                <button data-testid="view-2d-btn" onClick={() => setView("2d")} className={`flex items-center gap-1 rounded-full px-3 py-1 text-xs ${view === "2d" ? "bg-[var(--mc-ink)] text-white" : ""}`}><Square size={12} />2D</button>
                <button data-testid="view-3d-btn" onClick={() => setView("3d")} className={`flex items-center gap-1 rounded-full px-3 py-1 text-xs ${view === "3d" ? "bg-[var(--mc-ink)] text-white" : ""}`}><Box size={12} />3D</button>
                <button data-testid="toggle-fronts-btn" aria-pressed={fronts} onClick={() => setFronts(!fronts)} className="flex items-center gap-1 rounded-full px-3 py-1 text-xs">{fronts ? <Eye size={12} /> : <EyeOff size={12} />}{t("Frentes")}</button>
              </div>
              {view === "3d" && (
                <div data-viewer-overlay className="absolute left-3 top-14 z-10 flex max-w-[calc(100%-1.5rem)] flex-wrap items-center gap-1.5 rounded-2xl bg-white/90 px-2 py-1 text-xs shadow-sm backdrop-blur" data-testid="assembly-controls">
                  <Layers size={12} className="ml-1 text-slate-500" />
                  <input type="range" min="0" max="1" step="0.05" value={explosion} onChange={(e) => setExplosion(Number(e.target.value))}
                    aria-label={t("Separar piezas (vista explotada)")} data-testid="explode-slider" className="w-24 accent-[var(--mc-chestnut)]" />
                  <button data-testid="explode-toggle-btn" onClick={() => setExplosion(explosion > 0 ? 0 : 1)} className="rounded-full px-2.5 py-1 hover:bg-[var(--mc-chestnut-soft)]">{explosion > 0 ? t("Ensamblar") : t("Separar piezas")}</button>
                  <button data-testid="interior-btn" aria-pressed={interior} onClick={() => setInterior(!interior)} className={`rounded-full px-2.5 py-1 ${interior ? "bg-[var(--mc-chestnut)] text-white" : "hover:bg-[var(--mc-chestnut-soft)]"}`}>{t("Interior")}</button>
                  <button data-testid="doors-btn" aria-pressed={doorsOpen} onClick={() => setDoorsOpen(!doorsOpen)} className={`flex items-center gap-1 rounded-full px-2.5 py-1 ${doorsOpen ? "bg-[var(--mc-chestnut)] text-white" : "hover:bg-[var(--mc-chestnut-soft)]"}`}><DoorOpen size={12} />{t("Puertas")}</button>
                  <button data-testid="drawers-btn" aria-pressed={drawersOpen} onClick={() => setDrawersOpen(!drawersOpen)} title={t("Abrir o cerrar todos los cajones. Doble clic sobre un cajón para abrir solo ese.")} className={`flex items-center gap-1 rounded-full px-2.5 py-1 ${drawersOpen ? "bg-[var(--mc-chestnut)] text-white" : "hover:bg-[var(--mc-chestnut-soft)]"}`}><Archive size={12} />{t("Cajones")}</button>
                  <DropdownMenu>
                    <DropdownMenuTrigger data-testid="dims-menu-btn" aria-label={t("Cotas")} className={`flex items-center gap-1 rounded-full px-2.5 py-1 ${dimMode !== "off" ? "bg-[var(--mc-chestnut)] text-white" : "hover:bg-[var(--mc-chestnut-soft)]"}`}>
                      <Ruler size={12} />{dimMode === "off" ? t("Cotas") : t(DIM_MODES.find(([k]) => k === dimMode)[1])}<ChevronDown size={12} />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="start" className="w-56">
                      <DropdownMenuRadioGroup value={dimMode} onValueChange={setDimMode}>
                        {DIM_MODES.map(([k, l]) => (
                          <DropdownMenuRadioItem key={k} value={k} className="text-xs" data-testid={`dims-mode-${k}`}>
                            <span>{t(l)}<span className="block text-[10px] text-slate-500">{t(DIM_HINTS[k])}</span></span>
                          </DropdownMenuRadioItem>
                        ))}
                      </DropdownMenuRadioGroup>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              )}
              {view === "2d" && (
                <div data-viewer-overlay className="absolute bottom-3 right-3 z-10 flex gap-1 rounded-full bg-white/90 p-1 text-xs shadow-sm sm:bottom-auto sm:top-3">
                  {["A", "B", "C"].map((w) => <button key={w} data-testid={`wall-${w}-btn`} onClick={() => setWall(w)} className={`rounded-full px-2.5 py-1 ${wall === w ? "bg-[var(--mc-chestnut)] text-white" : ""}`}>{t("Pared {wall}", { wall: w })}</button>)}
                </div>
              )}
              {view === "2d" ? (
                <div className="h-full p-4"><Elevation2D geometry={geometry} space={space} wall={wall} selectedId={sel} onSelect={setSel} showFronts={fronts} onMove={(mid, x) => updateModule(mid, { x })} collisionZones={zones} /></div>
              ) : (
                <Viewer3D geometry={geometry} space={space} showFronts={fronts} selectedId={sel} onSelect={setSel} explosion={explosion} interior={interior} doorsOpen={doorsOpen ? 1 : 0} drawersOpen={drawersOpen} piecesSelectable dimMode={dimMode} cameraControls collisionZones={zones} />
              )}
            </div>
            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500" data-testid="compute-summary">
              <span>{t("{n} muebles", { n: compute.stats.modules })}</span><span>{t("{n} piezas", { n: compute.stats.parts })}</span><span>{t("{n} tableros", { n: compute.stats.boards })}</span>
              <span data-testid="calc-profile" title={t("Perfil de cálculo del proyecto: {label}", { label: projectProfile(compute).label })}>
                {t("Perfil de cálculo:")} <span className="font-mono">{projectProfile(compute).name}</span>
              </span>
              {/* DEV-028d: aptitud del servidor (errores del motor y cortes con decimales); las medidas sin confirmar no bloquean. */}
              <span className={fabOk ? "text-green-700" : "text-amber-700"} data-testid="fabricable-status">
                {fabOk ? t("Listo para fabricar") : t("{n} error(es) a corregir", { n: fab ? fab.issues.length : errors })}
              </span>
            </div>
            <Warnings items={compute.warnings} onSelect={(m) => { setSel(m); setTab("design"); }} max={8} />
          </div>
          <div className="space-y-4">
            {tab === "space" ? <SpacePanel {...ctx} /> : module ? <ModulePanel {...ctx} module={module} modCompute={modCompute} /> : <AddModule {...ctx} />}
            {tab === "design" && module && <AddModule {...ctx} compact />}
            {aiOn && <Assistant {...ctx} />}
          </div>
        </div>
      )}
      {tab === "parts" && <PartsPanel {...ctx} />}
      {tab === "costs" && <CostsPanel {...ctx} />}
      {/* DEV-028d: al final de Costes, continuar a la cotización o fabricar directamente. */}
      {tab === "costs" && <NextSteps proj={proj} compute={compute} flush={flush} onGo={goStage} />}
      {tab === "quotes" && <QuotesPanel {...ctx} flush={flush} />}
      <StageNav tabs={TABS} tab={tab} onGo={goStage} busy={navBusy} />
    </div>
  );
}
