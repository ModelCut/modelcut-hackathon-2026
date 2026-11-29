import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Sparkles, Camera, Wand2, ArrowRight, ArrowLeft } from "lucide-react";
import { Button } from "../components/ui/button";
import { NumField } from "../components/Field";
import { VoiceButton } from "../components/VoiceButton";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { getLang, sysText, t } from "../lib/i18n";
import { drawerIntent, enforceDrawerRequirement, normalizeDrawerPosition, withDrawerPosition } from "../lib/drawerPosition";
import { mergeSpaceFields, spaceFieldsFromText } from "../lib/measureParse";
import { clearAiSession, designKey, designPath, loadAiSession, saveAiSession, selectionAction } from "../lib/aiSession";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { formatMm } from "../lib/pieceInfo";

const FIELD_LABEL = { width: "Ancho", height: "Alto", depth: "Fondo" };
const POS_LABEL = { top: "arriba", bottom: "abajo" };

const Sketch = ({ modules = [] }) => {
  const total = Math.max(1, modules.reduce((s, m) => s + (m.width || 600), 0));
  let x = 0;
  return (
    <svg viewBox={`0 0 ${total} 2400`} className="h-28 w-full rounded-lg bg-[var(--mc-cream)]" role="img" aria-label={t("Boceto de la propuesta")}>
      {modules.map((m, i) => {
        const w = m.width || 600;
        const tall = ["tall", "closet", "open"].includes(m.template);
        const wall = m.template === "wall";
        const h = tall ? 2100 : wall ? 700 : 870;
        const y = wall ? 2400 - 1450 - h : 2400 - h;
        const r = <rect key={i} x={x + 8} y={y} width={w - 16} height={h} fill={tall ? "#8B5A3C" : wall ? "#F5EBE4" : "#111827"} opacity={0.85} rx={20} />;
        x += w;
        return r;
      })}
    </svg>
  );
};

export default function AiStart() {
  const nav = useNavigate();
  const { session } = useAuth();
  // Sesión de esta pestaña (lib/aiSession.js): al volver desde el diseño o con «Atrás» se recupera todo, sin llamar a la IA.
  const companyId = session.company.id;
  const [restored] = useState(() => loadAiSession(companyId));
  const [space, setSpace] = useState(restored?.space || { width: null, height: null, depth: null, confirmed: false, description: "" });
  const [photos, setPhotos] = useState(restored?.photos || []);
  const [needs, setNeeds] = useState(restored?.needs || "");
  const [res, setRes] = useState(restored?.res || null);
  const [instr, setInstr] = useState(restored?.instr || "");
  const [busy, setBusy] = useState(false);
  // Proyecto creado con una propuesta: { projectId, appliedKey (huella del diseño aplicado), title, proposalKey }.
  const [applied, setApplied] = useState(restored?.applied || null);
  const [replaceDlg, setReplaceDlg] = useState(null); // { p, project }
  const n = session.company.prefs?.ai?.proposals || 3;
  // Medidas del espacio escritas en la descripción (sin IA, conversor de unidades de measureParse): rellenan los campos
  // vacíos; las que escribió el carpintero no se sobrescriben. `auto`: campos rellenados desde la descripción.
  const [auto, setAuto] = useState(restored?.auto || []);
  useEffect(() => {
    saveAiSession(companyId, { space, auto, photos, needs, res, instr, applied });
  }, [companyId, space, auto, photos, needs, res, instr, applied]);
  const restart = () => {
    clearAiSession();
    setSpace({ width: null, height: null, depth: null, confirmed: false, description: "" });
    setAuto([]); setPhotos([]); setNeeds(""); setRes(null); setInstr(""); setApplied(null);
  };
  const extracted = useMemo(() => spaceFieldsFromText(space.description), [space.description]);
  const merged = useMemo(() => mergeSpaceFields(space, extracted, auto), [space, extracted, auto]);
  useEffect(() => {
    const changed = ["width", "height", "depth"].some((f) => merged.space[f] !== space[f]);
    if (changed) setSpace((s) => ({ ...s, width: merged.space.width, height: merged.space.height, depth: merged.space.depth }));
    if (merged.auto.join() !== auto.join()) setAuto(merged.auto);
  }, [merged]); // eslint-disable-line react-hooks/exhaustive-deps
  const setField = (f) => (v) => { setAuto((a) => a.filter((x) => x !== f)); setSpace((s) => ({ ...s, [f]: v })); };
  // Posición de gavetas pedida expresamente (sin IA, con negaciones): prevalece sobre los valores predeterminados.
  const intent = useMemo(() => drawerIntent(needs, space.description), [needs, space.description]);
  const requirements = { drawer_position: intent.position || null, drawer_mixed: !!intent.mixed };
  const blocked = merged.contradictions.length > 0 || !!intent.ambiguous;
  // Validación en el navegador (además de la del servidor): cada propuesta cumple el requisito explícito.
  const checked = (p) => {
    const { modules, corrected } = enforceDrawerRequirement(p.modules || [], intent.position);
    return intent.position
      ? { ...p, modules, required_position: intent.position, requirements_check: { drawer_position: intent.position, corrected: Math.max(corrected, p.requirements_check?.corrected || 0) } }
      : { ...p, required_position: null };
  };

  const upload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try { const { data } = await api.post("/files", fd); setPhotos([...photos, data.id]); } catch (e2) { toast.error(errMsg(e2)); }
  };
  const run = async (fn) => { setBusy(true); try { await fn(); } catch (e) { toast.error(errMsg(e)); } setBusy(false); };
  // DEV-028c: las propuestas se redactan en el idioma de la interfaz (lang); las claves de plantilla no cambian.
  const generate = () => run(async () => {
    if (blocked) return;
    const { data } = await api.post("/ai/proposals", { space: { width: space.width, height: space.height, depth: space.depth, description: space.description }, needs, photo_ids: photos, count: n, lang: getLang(), requirements });
    setRes({ ...data, proposals: (data.proposals || []).map(checked) });
  });
  const refine = () => run(async () => {
    // La instrucción de combinar también puede pedir una posición: cuenta como requisito explícito.
    const ri = drawerIntent(needs, space.description, instr);
    const req = ri.ambiguous ? requirements : { drawer_position: ri.position || null, drawer_mixed: !!ri.mixed };
    const { data } = await api.post("/ai/refine", { proposals: res.proposals, instruction: instr, lang: getLang(), requirements: req });
    const fixed = req.drawer_position ? { ...data, ...enforceDrawerRequirement(data.modules || [], req.drawer_position) } : data;
    setRes({ ...res, proposals: [...res.proposals, { ...fixed, key: data.key || `R${res.proposals.length + 1}`, refined: true, required_position: req.drawer_position }] });
    setInstr("");
  });
  // Módulos de la propuesta, con la posición de gavetas pedida validada otra vez (el requisito explícito prevalece sobre
  // lo que trajo la propuesta y sobre el valor predeterminado del módulo).
  const buildModules = async (p) => {
    const mods = [];
    const xs = {};
    const required = p.required_position ?? intent.position;
    for (const s of enforceDrawerRequirement(p.modules || [], required).modules) {
      const zone = `${s.wall || "A"}:${s.template === "wall" ? "wall" : "low"}`;
      xs[zone] = xs[zone] || 0;
      const { data: m } = await api.post("/modules/default", { template: s.template, x: xs[zone] });
      if (s.width) m.params.width = s.width;
      m.name = s.name || m.name;
      m.wall = s.wall || "A";
      xs[zone] += m.params.width;
      mods.push(withDrawerPosition(m, normalizeDrawerPosition(s.drawer_position)));
    }
    return mods;
  };
  const spaceFor = (base, mods) => ({ ...base, width: space.width, height: space.height, depth: space.depth, measurements_confirmed: false,
    notes: space.description, photos: photos.map((id) => ({ id })), modules: mods });
  const remember = (projectId, savedSpaces, p) => setApplied({ projectId, appliedKey: designKey(savedSpaces), title: p.title, proposalKey: p.key });
  // Sustituye el diseño del proyecto ya creado en esta sesión (sin crear otro). base_version: si cambió en otro sitio, 409.
  const replace = async (p, project) => {
    const sp = spaceFor(project.spaces[0], await buildModules(p));
    const renamed = project.name === applied?.title; // el nombre sigue siendo el de la propuesta anterior: se actualiza
    const { data } = await api.put(`/projects/${project.id}`, { spaces: [sp], needs, base_version: project.version,
      ...(renamed ? { name: p.title, description: `${p.approach || ""}\n${p.explanation || ""}`.trim() } : {}) });
    remember(project.id, data.project.spaces, p);
    toast.success(t("Diseño sustituido por la propuesta {key}.", { key: p.key }));
    nav(`/proyecto/${project.id}?tab=space`);
  };
  const convert = (p) => run(async () => {
    if (applied?.projectId) {
      let project = null;
      try { project = (await api.get(`/projects/${applied.projectId}`)).data.project; } catch (e) { if (e.response?.status !== 404) throw e; }
      // Cambios del carpintero en el diseño (no basta con haber visitado etapas): se pregunta antes de sustituirlo,
      // también si vuelve a elegir la propuesta de origen. Sin cambios y misma propuesta: se abre tal cual.
      const action = selectionAction(applied, project, p.key);
      if (action === "ask") { setReplaceDlg({ p, project }); return; }
      if (action === "open") { backToDesign(); return; }
      if (action === "replace") { await replace(p, project); return; }
    }
    await create(p);
  });
  // «Volver a mi diseño»: solo abre el proyecto asociado; no escribe, no llama a la IA ni crea nada.
  const backToDesign = () => { setReplaceDlg(null); nav(designPath(applied)); };
  const create = async (p) => {
    const { data: proj } = await api.post("/projects", { name: p.title, kind: "ai", description: `${p.approach || ""}\n${p.explanation || ""}`.trim() });
    const sp = spaceFor(proj.spaces[0], await buildModules(p));
    const { data } = await api.put(`/projects/${proj.id}`, { spaces: [sp], needs });
    remember(proj.id, data.project.spaces, p);
    toast.success(t("Convertido en diseño paramétrico. Confirma medidas, módulos y materiales antes de fabricar."));
    nav(`/proyecto/${proj.id}?tab=space`);
  };

  return (
    <div className="mx-auto max-w-5xl mc-fade space-y-6" data-testid="ai-start">
      <div>
        <p className="mc-label flex items-center gap-1"><Sparkles size={12} className="text-[var(--mc-orange)]" />{t("home.ai")}</p>
        <h1 className="mt-1 text-3xl font-bold sm:text-4xl">{t("Cuéntame del espacio y del cliente")}</h1>
        {(res || applied) && (
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-600" data-testid="ai-session-bar">
            {applied && <span>{t("Diseño creado con la propuesta {key}. Puedes elegir otra: se sustituye en el mismo proyecto.", { key: applied.proposalKey })}</span>}
            {applied && (
              <Button size="sm" className="w-full rounded-full sm:w-auto" onClick={backToDesign} disabled={busy} data-testid="ai-back-to-design">
                <ArrowLeft size={14} className="mr-1" />{t("Volver a mi diseño")}
              </Button>
            )}
            <Button size="sm" variant="ghost" onClick={restart} disabled={busy} data-testid="ai-restart">{t("Empezar de nuevo")}</Button>
          </div>
        )}
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <div className="mc-card space-y-3 p-4">
          <p className="font-semibold">{t("1 · El espacio")}</p>
          <div className="grid grid-cols-3 gap-2">
            <NumField label={t("Ancho")} value={space.width} onCommit={setField("width")} testId="ai-space-width" />
            <NumField label={t("Alto")} value={space.height} onCommit={setField("height")} testId="ai-space-height" />
            <NumField label={t("Fondo")} value={space.depth} onCommit={setField("depth")} testId="ai-space-depth" />
          </div>
          {auto.length > 0 && (
            <p className="rounded-lg bg-[var(--mc-chestnut-soft)] p-2 text-xs text-[var(--mc-chestnut)]" data-testid="ai-space-extracted">
              {t("Medidas tomadas de la descripción (revísalas): {list}", { list: auto.map((f) => `${t(FIELD_LABEL[f])} ${formatMm(space[f])} mm («${extracted.sources[f]}»)`).join(" · ") })}
            </p>
          )}
          {merged.contradictions.map((c, i) => (
            <p key={i} className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900" data-testid={`ai-space-contradiction-${i}`}>
              ⚠ {c.reason === "form"
                ? t("{field}: el campo dice {a} mm y la descripción {b} mm. Corrige uno de los dos antes de generar.", { field: t(FIELD_LABEL[c.field]), a: formatMm(c.form), b: formatMm(c.values[0]) })
                : t("{field}: la descripción tiene varias medidas ({list} mm). Indica cuál es antes de generar.", { field: t(FIELD_LABEL[c.field]), list: c.values.map(formatMm).join(", ") })}
            </p>
          ))}
          <div className="flex gap-2">
            <textarea rows={3} value={space.description} onChange={(e) => setSpace({ ...space, description: e.target.value })} data-testid="ai-space-description"
              aria-label={t("1 · El espacio")} placeholder={t("La pared mide 3,20 m pero hay una columna de 25 cm a 80 cm de la esquina; el suelo está desnivelado…")} className="flex-1 rounded-lg border bg-white p-2 text-sm" />
            <VoiceButton onText={(txt) => setSpace((s) => ({ ...s, description: `${s.description} ${txt}`.trim() }))} testId="ai-space-voice" />
          </div>
          <label className="flex w-fit cursor-pointer items-center gap-2 rounded-full border bg-white px-3 py-1.5 text-sm" data-testid="ai-photo-upload">
            <Camera size={15} />{t("Fotos ({n})", { n: photos.length })}<input type="file" accept="image/*" capture="environment" className="hidden" onChange={upload} />
          </label>
        </div>
        <div className="mc-card space-y-3 p-4">
          <p className="font-semibold">{t("2 · Necesidades del cliente")}</p>
          <div className="flex gap-2">
            <textarea rows={6} value={needs} onChange={(e) => setNeeds(e.target.value)} data-testid="ai-needs-input" aria-label={t("2 · Necesidades del cliente")}
              placeholder={t("La clienta quiere una cocina moderna, tiene muchas ollas, necesita dos placas, tres hornos, nevera grande y mucho almacenamiento…")} className="flex-1 rounded-lg border bg-white p-2 text-sm" />
            <VoiceButton onText={(txt) => setNeeds((x) => `${x} ${txt}`.trim())} testId="ai-needs-voice" />
          </div>
          {intent.position && <p className="text-xs text-[var(--mc-chestnut)]" data-testid="ai-drawer-intent">{t("Gavetas {pos}, como pediste: se aplicará en todas las propuestas.", { pos: t(POS_LABEL[intent.position]) })}</p>}
          {intent.mixed && <p className="text-xs text-[var(--mc-chestnut)]" data-testid="ai-drawer-intent">{t("Pediste posiciones de gavetas distintas según el mueble: se respetarán en cada uno.")}</p>}
          {intent.ambiguous && <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900" data-testid="ai-drawer-ambiguous">⚠ {t("No queda claro si las gavetas van arriba o abajo. Indícalo (por ejemplo, «gavetas abajo») antes de generar.")}</p>}
          <Button className="w-full rounded-full" disabled={!needs || busy || blocked} onClick={generate} data-testid="ai-generate-btn">
            <Wand2 size={16} className="mr-1" />{busy ? t("Pensando propuestas…") : t("Generar {n} propuestas", { n })}
          </Button>
        </div>
      </div>
      {res && (
        <div className="space-y-4" data-testid="ai-proposals">
          {/* Textos redactados por la IA en el idioma pedido: se muestran tal cual. */}
          {[...(res.missing_info || []), ...(res.questions || [])].length > 0 && (
            <div className="rounded-xl bg-amber-50 p-3 text-sm text-amber-900">{[...(res.missing_info || []), ...(res.questions || [])].map((x, i) => <p key={i}>? {x}</p>)}</div>
          )}
          <div className="grid gap-4 md:grid-cols-3">
            {res.proposals?.map((p, i) => {
              const origin = !!applied && p.key === applied.proposalKey; // propuesta con la que se creó el diseño
              return (
              <div key={i} className={`mc-card flex flex-col space-y-2 p-4 ${origin ? "border-2 border-[var(--mc-chestnut)]" : p.refined ? "border-[var(--mc-orange)]" : ""}`} data-testid={`ai-proposal-${i}`} data-origin={origin ? "true" : undefined}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-mono text-xs text-[var(--mc-chestnut)]">{t("Propuesta {key}", { key: p.key })}</p>
                  {origin && <span className="rounded-full bg-[var(--mc-chestnut)] px-2 py-0.5 text-[11px] font-semibold text-white" data-testid={`ai-proposal-origin-${i}`}>{t("Origen de tu diseño")}</span>}
                </div>
                <h3 className="text-lg font-bold">{p.title}</h3>
                <Sketch modules={p.modules} />
                <p className="text-xs">{p.approach}</p>
                <p className="text-xs">{(p.modules || []).map((m) => `${sysText(m.name)} ${m.width || ""}`).join(" · ")}</p>
                {p.materials_hint && <p className="text-xs text-slate-500">{t("Materiales:")} {p.materials_hint}</p>}
                <p className="text-xs">{p.explanation}</p>
                {p.pros?.map((x, j) => <p key={j} className="text-xs text-green-800">+ {x}</p>)}
                {p.cons?.map((x, j) => <p key={`c${j}`} className="text-xs text-red-700">− {x}</p>)}
                {p.changes?.map((x, j) => <p key={`ch${j}`} className="text-xs text-[var(--mc-orange)]">Δ {x}</p>)}
                {p.required_position && (
                  <p className="text-xs text-[var(--mc-chestnut)]" data-testid={`ai-proposal-drawers-${i}`}>
                    {p.requirements_check?.corrected
                      ? t("Gavetas {pos}, como pediste (ajustado en {n} mueble(s)).", { pos: t(POS_LABEL[p.required_position]), n: p.requirements_check.corrected })
                      : t("Gavetas {pos}, como pediste.", { pos: t(POS_LABEL[p.required_position]) })}
                  </p>
                )}
                <Button className="mt-auto" variant="outline" disabled={busy} onClick={() => convert(p)} data-testid={`ai-convert-${i}`}>{t("Usar esta propuesta")} <ArrowRight size={14} className="ml-1" /></Button>
              </div>
              );
            })}
          </div>
          <div className="mc-card flex gap-2 p-3">
            <input value={instr} onChange={(e) => setInstr(e.target.value)} aria-label={t("Combinar")} placeholder={t("Quiero la distribución de A con la torre de C y los colores de B")} className="h-10 flex-1 rounded-lg border bg-white px-3 text-sm" data-testid="ai-refine-input" />
            <VoiceButton onText={(txt) => setInstr((x) => `${x} ${txt}`.trim())} testId="ai-refine-voice" />
            <Button disabled={!instr || busy} onClick={refine} data-testid="ai-refine-btn">{t("Combinar")}</Button>
          </div>
          <p className="text-xs text-slate-500">{t("Las propuestas son preliminares. El precio se calcula con el motor al convertir y configurar materiales; nada se considera apto para fabricar hasta que confirmes medidas.")}</p>
        </div>
      )}
      {/* El diseño creado con otra propuesta tiene cambios del carpintero: se pregunta antes de sustituirlo. */}
      <Dialog open={!!replaceDlg} onOpenChange={() => !busy && setReplaceDlg(null)}>
        <DialogContent data-testid="ai-replace-dialog">
          <DialogHeader><DialogTitle>{t("¿Sustituir el diseño?")}</DialogTitle></DialogHeader>
          <p className="text-sm text-slate-600">
            {replaceDlg?.p?.key === applied?.proposalKey
              ? t("Cambiaste el diseño creado con la propuesta {from}. Si la aplicas otra vez, tus cambios se reemplazan por la propuesta original (quedan en el historial de versiones del proyecto).", { from: applied?.proposalKey })
              : t("Cambiaste el diseño creado con la propuesta {from}. Si usas la propuesta {to}, esos cambios se reemplazan (quedan en el historial de versiones del proyecto).", { from: applied?.proposalKey, to: replaceDlg?.p?.key })}
          </p>
          <DialogFooter className="gap-2 sm:space-x-0">
            <Button variant="ghost" className="w-full sm:w-auto" onClick={() => setReplaceDlg(null)} disabled={busy} data-testid="ai-replace-cancel">{t("Cancelar")}</Button>
            <Button variant="outline" className="w-full sm:w-auto" onClick={backToDesign} disabled={busy} data-testid="ai-replace-back">
              <ArrowLeft size={14} className="mr-1" />{t("Volver a mi diseño")}
            </Button>
            <Button className="w-full sm:w-auto" onClick={() => { const d = replaceDlg; setReplaceDlg(null); run(() => replace(d.p, d.project)); }} disabled={busy} data-testid="ai-replace-confirm">{t("Sustituir diseño")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
