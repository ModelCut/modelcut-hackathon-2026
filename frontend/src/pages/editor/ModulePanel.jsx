import { toast } from "sonner";
import { Copy, Trash2, BookmarkPlus, X, AlignVerticalJustifyCenter } from "lucide-react";
import { Button } from "../../components/ui/button";
import { Switch } from "../../components/ui/switch";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "../../components/ui/alert-dialog";
import { NumField, SelectField, TextField } from "../../components/Field";
import { api, errMsg } from "../../lib/api";
import { alignWithNeighbors, describeChanges } from "../../lib/alignModules";
import { effectiveHint, effectiveRule } from "../../lib/effectiveRules";
import { dimValidator } from "../../lib/moduleDims";
import { formatMm } from "../../lib/pieceInfo";
import { sysText, t } from "../../lib/i18n";

const Section = ({ title, children }) => (
  <div className="space-y-2"><p className="mc-label">{title}</p>{children}</div>
);
const tr = (list) => list.map(([k, l]) => [k, t(l)]);

export const ModulePanel = ({ module, modCompute, space, updateSpace, updateModule, setSel, cat, proj, session }) => {
  const p = module.params || {};
  const r = module.rules || {};
  const prefs = session.company.prefs;
  const mm = { ...prefs.default_materials, ...(module.materials || {}) };
  const hw = { ...prefs.default_hardware, ...(module.hardware || {}) };
  const setP = (k) => (v) => updateModule(module.id, { params: { ...p, [k]: v } });
  const setR = (k) => (v) => updateModule(module.id, { rules: { ...r, [k]: v } });
  const setM = (k) => (v) => updateModule(module.id, { materials: { ...(module.materials || {}), [k]: v } });
  const setH = (k) => (v) => updateModule(module.id, { hardware: { ...(module.hardware || {}), [k]: v } });
  // Nombres del catálogo: los genéricos de ModelCut se traducen; los del carpintero, no.
  const matOpts = (filter) => cat.materials.filter(filter).map((m) => [m.id, `${sysText(m.name)}${m.price_per_board ? "" : ` (${t("sin precio")})`}`]);
  const hwOpts = (type) => cat.hardware.filter((h) => h.type === type).map((h) => [h.id, sysText(h.name)]);
  const edgeOpts = cat.edgebands.map((e) => [e.id, sysText(e.name)]);
  const swatch = (id) => cat.materials.find((m) => m.id === id)?.color;
  // Reglas efectivas que devuelve el backend (solo proyectos con perfil nuevo); null en proyectos antiguos.
  const eDoorGap = effectiveRule(modCompute, "door_gap");
  const eEdgeGap = effectiveRule(modCompute, "edge_gap");
  const eGroove = effectiveRule(modCompute, "groove_depth");

  const duplicate = async () => {
    const { data } = await api.post("/modules/default", { template: module.template });
    updateSpace({ modules: [...space.modules, { ...module, id: data.id, name: t("{name} (copia)", { name: sysText(module.name) }), x: (module.x || 0) + (p.width || 600) }] });
  };
  const remove = () => { updateSpace({ modules: space.modules.filter((m) => m.id !== module.id) }); setSel(null); };
  const align = () => {
    const res = alignWithNeighbors(space.modules, module.id);
    if (res.error) { toast.info(res.error); return; }
    if (!res.changes.length) { toast.success(t("Ya está alineado con «{name}».", { name: sysText(res.reference.name) })); return; }
    updateSpace({ modules: res.modules });
    toast.success(t("Alineado con «{name}»: {changes}. Se recalculan despiece y costes.", { name: sysText(res.reference.name), changes: describeChanges(res.changes) }));
    res.warnings.forEach((w) => toast.warning(w));
  };
  const saveTpl = async () => {
    try { await api.post(`/projects/${proj.id}/save-template`, { module_id: module.id, name: module.name }); toast.success(t("Guardado en Mis plantillas")); }
    catch (e) { toast.error(`${errMsg(e)} (${t("guarda primero el proyecto")})`); }
  };

  return (
    <div className="mc-card space-y-4 p-4" data-testid="module-panel">
      <div className="flex items-start gap-2">
        {/* Nombre predeterminado (de la plantilla) mostrado en el idioma activo; solo se guarda si el carpintero lo cambia
            (TextField confirma únicamente cuando el texto difiere del mostrado). Un nombre propio se muestra tal cual. */}
        <TextField value={sysText(module.name)} onCommit={(v) => updateModule(module.id, { name: v })} testId="module-name-input" />
        <button onClick={() => setSel(null)} aria-label={t("Cerrar")} className="mt-2 p-1 text-slate-400" data-testid="module-close-btn"><X size={18} /></button>
      </div>
      <Section title={t("Medidas del mueble")}>
        <div className="grid grid-cols-3 gap-2">
          {/* DEV-023: medidas obligatorias (mismas reglas que DEV-020); un valor inválido no se envía al servidor. */}
          {/* key por mueble: al cambiar de mueble, un texto inválido a medio escribir no pasa al siguiente. */}
          <NumField key={`${module.id}-width`} label={t("Ancho")} value={p.width} onCommit={setP("width")} validate={dimValidator("width")} testId="module-width-input" />
          <NumField key={`${module.id}-height`} label={t("Alto")} value={p.height} onCommit={setP("height")} validate={dimValidator("height")} testId="module-height-input" />
          <NumField key={`${module.id}-depth`} label={t("Fondo")} value={p.depth} onCommit={setP("depth")} validate={dimValidator("depth")} testId="module-depth-input" />
        </div>
        <p className="text-xs text-slate-500" data-testid="module-total-depth">{t("Profundidad total con frentes:")} {modCompute?.outer?.total_depth != null ? formatMm(modCompute.outer.total_depth) : "—"} mm</p>
        <div className="grid grid-cols-3 gap-2">
          <NumField label={t("Zócalo")} value={p.plinth} onCommit={setP("plinth")} testId="module-plinth-input" />
          <NumField label={t("Posición X")} value={module.x} onCommit={(v) => updateModule(module.id, { x: v || 0 })} testId="module-x-input" />
          <NumField label={t("Elevación")} value={p.elevation || 0} onCommit={setP("elevation")} testId="module-elevation-input" />
        </div>
        <SelectField label={t("Pared")} value={module.wall || "A"} onChange={(v) => updateModule(module.id, { wall: v })} options={tr([["A", "Pared A (fondo)"], ["B", "Pared B (izquierda)"], ["C", "Pared C (derecha)"]])} testId="module-wall-select" />
        <Button size="sm" variant="outline" onClick={align} data-testid="module-align-btn" title={t("Iguala el alto, el zócalo o la elevación con el mueble vecino del mismo tipo. Puedes seguir ajustando a mano.")}>
          <AlignVerticalJustifyCenter size={14} className="mr-1" />{t("Alinear con módulos vecinos")}
        </Button>
      </Section>
      <Section title={t("Interior y frentes")}>
        <div className="grid grid-cols-3 gap-2">
          <NumField label={t("Puertas")} suffix={t("u")} min={0} value={p.doors} onCommit={setP("doors")} testId="module-doors-input" />
          <NumField label={t("Cajones")} suffix={t("u")} min={0} value={p.drawers} onCommit={setP("drawers")} testId="module-drawers-input" />
          <NumField label={t("Estantes")} suffix={t("u")} min={0} value={p.shelves} onCommit={setP("shelves")} testId="module-shelves-input" />
        </div>
        {/* Posición de los cajones (motor: params.drawer_position). Sin valor = arriba, el cálculo de siempre. No se
            ofrece en la torre con nicho, donde el motor no la aplica. */}
        {Number(p.drawers) > 0 && module.template !== "tall" && (
          <SelectField label={t("Posición de los cajones")} value={p.drawer_position === "bottom" ? "bottom" : "top"} onChange={setP("drawer_position")}
            options={tr([["top", "Arriba"], ["bottom", "Abajo (altura accesible)"]])} testId="module-drawer-position-select" />
        )}
        {module.template === "tall" && (
          <div className="grid grid-cols-2 gap-2">
            <NumField label={t("Alto del hueco")} value={p.niche_height} onCommit={setP("niche_height")} testId="module-niche-input" />
            <NumField label={t("Hueco desde base")} value={p.niche_bottom} onCommit={setP("niche_bottom")} />
          </div>
        )}
        <SelectField label={t("Amarre superior")} value={p.top} onChange={setP("top")} options={tr([["rails", "Travesaños (bajo encimera)"], ["full", "Techo completo"]])} testId="module-top-select" />
      </Section>
      <Section title={t("Materiales y acabados")}>
        {/* «label.back»: la pieza de fondo (en inglés «back panel»), distinta de la medida «Fondo» (depth). */}
        {[["carcass", "Estructura"], ["front", "Puertas y frentes"], ["back", "label.back"], ["drawer", "Cajas de cajón"]].map(([k, l]) => (
          <div key={k} className="flex items-end gap-2">
            <span className="mb-2 h-6 w-6 shrink-0 rounded-md border" style={{ background: swatch(mm[k]) || "#fff" }} />
            <div className="flex-1"><SelectField label={t(l)} value={mm[k]} onChange={setM(k)} options={matOpts((m) => (k === "back" ? m.thickness <= 9 : m.thickness >= 9))} testId={`module-mat-${k}`} /></div>
          </div>
        ))}
        <div className="grid grid-cols-2 gap-2">
          <SelectField label={t("Canto estructura")} value={mm.edge} onChange={setM("edge")} options={edgeOpts} allowEmpty={t("Sin asignar")} testId="module-edge-select" />
          <SelectField label={t("Canto frentes")} value={mm.edge_front} onChange={setM("edge_front")} options={edgeOpts} allowEmpty={t("Sin asignar")} testId="module-edge-front-select" />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <SelectField label={t("Veta de frentes")} value={r.front_grain || prefs.rules?.front_grain || "vertical"} onChange={setR("front_grain")} options={tr([["vertical", "Vertical"], ["horizontal", "Horizontal"]])} testId="module-grain-select" />
          <label className="mt-6 flex items-center gap-2 text-xs"><Switch checked={r.grain_continuity ?? true} onCheckedChange={setR("grain_continuity")} data-testid="module-grain-continuity" />{t("Continuidad de veta")}</label>
        </div>
      </Section>
      <Section title={t("Herrajes")}>
        <div className="grid grid-cols-3 gap-2">
          <SelectField label={t("Bisagra")} value={hw.hinge} onChange={setH("hinge")} options={hwOpts("hinge")} allowEmpty={t("Ninguna")} testId="module-hinge-select" />
          <SelectField label={t("Corredera")} value={hw.slide} onChange={setH("slide")} options={hwOpts("slide")} allowEmpty={t("Ninguna")} testId="module-slide-select" />
          <SelectField label={t("Manija")} value={hw.handle} onChange={setH("handle")} options={[...hwOpts("handle"), ...hwOpts("push")]} allowEmpty={t("Ninguna")} testId="module-handle-select" />
        </div>
      </Section>
      <details className="rounded-lg border p-3 text-sm">
        <summary className="cursor-pointer text-slate-600" data-testid="module-advanced-toggle">{t("Sistema constructivo y holguras")}</summary>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <SelectField label={t("Ensamble")} value={r.assembly || prefs.rules?.assembly || "between"} onChange={setR("assembly")} options={tr([["between", "Base entre laterales"], ["over", "Laterales sobre base"]])} testId="module-assembly-select" />
          <SelectField label={t("label.back")} value={r.back_mount || prefs.rules?.back_mount || "groove"} onChange={setR("back_mount")} options={tr([["groove", "Ranurado"], ["overlay", "Clavado atrás"], ["none", "Sin fondo"]])} testId="module-back-select" />
          {/* Paso 1.6: con perfil nuevo se muestra el valor que usó el motor y su origen (lo devuelve el backend).
              Proyectos antiguos: sin cambios. */}
          <NumField label={t("Separación puertas")} step={0.5} value={eDoorGap ? eDoorGap.value : (r.door_gap ?? prefs.rules?.door_gap ?? 3)} onCommit={setR("door_gap")}
            hint={effectiveHint(eDoorGap)} testId="module-door-gap-input" />
          <NumField label={t("Holgura perimetral")} step={0.5} value={eEdgeGap ? eEdgeGap.value : (r.edge_gap ?? prefs.rules?.edge_gap ?? 1.5)} onCommit={setR("edge_gap")}
            hint={effectiveHint(eEdgeGap)} testId="module-edge-gap-input" />
          <NumField label={t("Holgura correderas (total)")} value={r.slide_clearance ?? prefs.rules?.slide_clearance ?? 26} onCommit={setR("slide_clearance")} />
          <NumField label={t("Largo corredera")} value={r.slide_length ?? prefs.rules?.slide_length ?? 450} onCommit={setR("slide_length")} />
        </div>
        {eGroove && (
          <p className="mt-2 text-xs text-slate-600" data-testid="module-groove-depth-effective">
            {t("Profundidad de ranura del fondo:")} <span className="font-mono">{formatMm(eGroove.value)} mm</span> · {t("origen:")} {eGroove.sourceLabel}
          </p>
        )}
      </details>
      <label className="flex items-center gap-2 text-xs text-slate-600"><Switch checked={!!module.visual_only} onCheckedChange={(v) => updateModule(module.id, { visual_only: v })} data-testid="module-visual-only" />{t("Solo visualización (mueble existente del cliente)")}</label>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" onClick={duplicate} data-testid="module-duplicate-btn"><Copy size={14} className="mr-1" />{t("Duplicar")}</Button>
        <Button size="sm" variant="outline" onClick={saveTpl} data-testid="module-save-template-btn"><BookmarkPlus size={14} className="mr-1" />{t("Plantilla")}</Button>
        <AlertDialog>
          <AlertDialogTrigger asChild><Button size="sm" variant="ghost" className="text-red-600" data-testid="module-delete-btn"><Trash2 size={14} className="mr-1" />{t("Eliminar")}</Button></AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader><AlertDialogTitle>{t("¿Eliminar «{name}»?", { name: sysText(module.name) })}</AlertDialogTitle></AlertDialogHeader>
            <AlertDialogFooter><AlertDialogCancel>{t("Cancelar")}</AlertDialogCancel><AlertDialogAction onClick={remove} data-testid="module-delete-confirm">{t("Eliminar")}</AlertDialogAction></AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </div>
    </div>
  );
};
