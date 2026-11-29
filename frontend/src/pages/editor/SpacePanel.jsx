import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Plus, Trash2, Camera, Sparkles, Check, Loader2 } from "lucide-react";
import { Button } from "../../components/ui/button";
import { NumField, SelectField, TextField } from "../../components/Field";
import { VoiceButton } from "../../components/VoiceButton";
import { api, errMsg } from "../../lib/api";
import { runHybrid, fileToPart } from "../../lib/hybridAI";
import { AI_LOCAL_TIMEOUT_MS, createRequestGate } from "../../lib/aiRequest";
import { SPACE_TYPES, normalizeSpaceType } from "../../lib/spaceTypes";
import { formatMm } from "../../lib/pieceInfo";
import { spaceName, t } from "../../lib/i18n";

// Claves internas (se guardan tal cual) → etiqueta en español, traducida al mostrarla.
const OBS = [["columna", "Columna"], ["viga", "Viga"], ["ventana", "Ventana"], ["puerta", "Puerta"], ["toma", "Toma eléctrica"], ["agua", "Punto de agua"], ["desague", "Desagüe"], ["otro", "Otro"]];
const CT = [["madera", "Madera"], ["laminado", "Laminado"], ["granito", "Granito"], ["cuarzo", "Cuarzo"], ["porcelanico", "Porcelánico"], ["otro", "Otro"]];
const CT_MODE = [["included", "Incluida en la cotización"], ["external", "Suministrada por proveedor externo"], ["visual", "Solo visualización (no cotizada)"], ["excluded", "Excluida / sin encimera"]];
const tr = (list) => list.map(([k, l]) => [k, t(l)]);
const n = (v) => (v === null || v === undefined ? "?" : formatMm(v));
const FIELD_LABEL = { width: "Ancho", height: "Alto", depth: "Fondo", x: "Desde izq.", y: "Desde suelo" };
// Nombre visible de un campo comprobado por reconcileSpace ("width" u "obstacles.0.x").
const fieldLabel = (field, obstacles = []) => {
  const [a, i, k] = field.split(".");
  if (a !== "obstacles") return t(FIELD_LABEL[a] || a);
  const o = obstacles[Number(i)] || {};
  return `${o.label || t(o.type || "otro")} · ${t(FIELD_LABEL[k] || k)}`;
};

export const SpacePanel = ({ space, updateSpace, aiOn }) => {
  const [dict, setDict] = useState("");
  const [aiRes, setAiRes] = useState(null);
  const [busy, setBusy] = useState(false);
  // Una sola solicitud de IA a la vez; una respuesta tardía (de otra solicitud o de otro espacio) no se muestra.
  const gate = useRef(createRequestGate()).current;
  const obs = space.obstacles || [];
  const setOb = (i, patch) => updateSpace({ obstacles: obs.map((o, j) => (j === i ? { ...o, ...patch } : o)) });
  useEffect(() => { setAiRes(null); setBusy(false); return () => gate.cancel(); }, [space.id, gate]);

  // Ejecuta una solicitud de IA con el control anterior. `fn` devuelve el resultado que se muestra.
  const ask = async (fn) => {
    const id = gate.start();
    if (id === null) return;
    setBusy(true);
    setAiRes(null);
    try {
      const r = await fn();
      if (gate.isCurrent(id) && r) setAiRes(r);
    } catch (e) {
      if (gate.isCurrent(id)) toast.error(e.response ? errMsg(e) : e.message);
    } finally {
      gate.finish(id);
      setBusy(gate.busy);
    }
  };
  const parse = () => ask(async () => (await runHybrid("space", { text: dict })).data);
  const applyAi = () => {
    const patch = { measurements_confirmed: false };
    ["width", "height", "depth"].forEach((k) => { if (aiRes[k]) patch[k] = aiRes[k]; });
    if (aiRes.obstacles?.length) patch.obstacles = [...obs, ...aiRes.obstacles.map((o) => ({ ...o, wall: "A", source: "ia" }))];
    if (aiRes.irregularities?.length) patch.irregularities = [...(space.irregularities || []), ...aiRes.irregularities];
    updateSpace(patch);
    setAiRes(null);
    toast.success(t("Datos aplicados. Revísalos y confirma las medidas."));
  };
  const upload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const { data } = await api.post("/files", fd);
      updateSpace({ photos: [...(space.photos || []), { id: data.id, note: "" }] });
      if (aiOn) {
        await ask(async () => {
          const image = ["image/jpeg", "image/png"].includes(file.type) ? await fileToPart(file) : null;
          return { photo: (await runHybrid("photo", { file_id: data.id, image })).data };
        });
      }
    } catch (e2) { toast.error(e2.response ? errMsg(e2) : e2.message); }
  };
  const discard = () => { gate.cancel(); setBusy(false); setAiRes(null); };
  const checks = aiRes?.checks;

  return (
    <div className="mc-card space-y-4 p-4" data-testid="space-panel">
      <div className="grid grid-cols-2 gap-3">
        {/* Nombre predeterminado («Espacio 1») mostrado en el idioma activo; solo se guarda si el carpintero lo cambia. */}
        <TextField label={t("Nombre del espacio")} value={spaceName(space.name)} onCommit={(v) => updateSpace({ name: v })} testId="space-name-input" />
        <SelectField label={t("Tipo")} value={normalizeSpaceType(space.type)} onChange={(v) => updateSpace({ type: v })} testId="space-type-select"
          options={tr(SPACE_TYPES)} />
      </div>
      <p className="mc-label">{t("Medidas del espacio (no del mueble)")}</p>
      <div className="grid grid-cols-3 gap-2">
        <NumField label={t("Ancho")} value={space.width} onCommit={(v) => updateSpace({ width: v, measurements_confirmed: false })} testId="space-width-input" />
        <NumField label={t("Alto")} value={space.height} onCommit={(v) => updateSpace({ height: v, measurements_confirmed: false })} testId="space-height-input" />
        <NumField label={t("Fondo")} value={space.depth} onCommit={(v) => updateSpace({ depth: v, measurements_confirmed: false })} testId="space-depth-input" />
      </div>
      <button data-testid="confirm-measurements-btn" onClick={() => updateSpace({ measurements_confirmed: !space.measurements_confirmed })} disabled={!space.width}
        className={`flex w-full items-center justify-center gap-2 rounded-xl border px-3 py-2.5 text-sm font-medium transition-colors disabled:opacity-40 ${space.measurements_confirmed ? "border-green-600 bg-green-50 text-green-800" : "border-amber-400 bg-amber-50 text-amber-900"}`}>
        <Check size={16} /> {space.measurements_confirmed ? t("Medidas confirmadas en obra") : t("Confirmar medidas tomadas en obra")}
      </button>

      {aiOn && (
        <div className="rounded-xl bg-[var(--mc-chestnut-soft)] p-3">
          <p className="text-xs font-medium text-[var(--mc-chestnut)]">{t("Dicta o escribe el espacio y la IA lo estructura")}</p>
          <div className="mt-2 flex gap-2">
            <textarea data-testid="space-dictation-input" value={dict} onChange={(e) => setDict(e.target.value)} rows={2} aria-label={t("Dicta o escribe el espacio y la IA lo estructura")}
              placeholder={t("La pared mide 3,20 m, hay una columna de 25 cm a 80 cm de la esquina…")} className="flex-1 rounded-lg border bg-white p-2 text-sm" />
            <div className="flex flex-col gap-1">
              <VoiceButton onText={(txt) => setDict((d) => `${d} ${txt}`.trim())} testId="space-voice-btn" />
              <Button size="icon" variant="outline" aria-label={t("Estructurar con IA")} title={t("Estructurar con IA")} disabled={!dict || busy} onClick={parse} data-testid="space-parse-ai-btn" className="rounded-full">
                {busy ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
              </Button>
            </div>
          </div>
          {busy && (
            <div className="mt-2 flex items-start gap-2 text-xs text-[var(--mc-chestnut)]" role="status" aria-live="polite" data-testid="space-ai-busy">
              <Loader2 size={14} className="mt-0.5 shrink-0 animate-spin" />
              <div>
                <p className="font-medium">{t("La IA está procesando…")}</p>
                <p className="text-slate-600">{t("Si la IA del dispositivo tarda más de {s} s, se usa la IA en la nube.", { s: Math.round(AI_LOCAL_TIMEOUT_MS / 1000) })}</p>
              </div>
            </div>
          )}
        </div>
      )}
      {aiOn && aiRes && !aiRes.photo && (
        <div className="space-y-2 rounded-xl border border-[var(--mc-orange)] p-3 text-sm" data-testid="space-ai-result">
          <p className="font-medium">{t("Propuesta de la IA (sin aplicar)")}</p>
          <p>{t("Ancho {w} · Alto {h} · Fondo {d} mm", { w: n(aiRes.width), h: n(aiRes.height), d: n(aiRes.depth) })}</p>
          {/* Etiqueta escrita por la IA: tal cual; tipo de obstáculo (clave interna): traducido. */}
          {aiRes.obstacles?.map((o, i) => <p key={i} className="text-xs">• {o.label || t(o.type)}: {t("x={x} ancho={w}", { x: n(o.x), w: n(o.width) })}</p>)}
          {/* Comprobación determinista contra las medidas con unidad del texto (measureParse.reconcileSpace). */}
          {checks?.corrected?.map((c, i) => (
            <p key={`c${i}`} className="text-xs text-[var(--mc-chestnut)]" data-testid={`space-ai-corrected-${i}`}>
              ✓ {t("Corregido por unidad: {field} {from} → {to} mm", { field: fieldLabel(c.field, aiRes.obstacles), from: formatMm(c.from), to: formatMm(c.to) })}
            </p>
          ))}
          {checks?.unverified?.map((c, i) => (
            <p key={`u${i}`} className="text-xs text-amber-800" data-testid={`space-ai-unverified-${i}`}>
              ⚠ {t("{field}: {value} no coincide con ninguna medida con unidad del texto; no se aplica. Escríbela con unidad (m, cm o mm) o introdúcela a mano.", { field: fieldLabel(c.field, aiRes.obstacles), value: formatMm(c.value) })}
            </p>
          ))}
          {[...(aiRes.missing_info || []), ...(aiRes.questions || [])].map((q, i) => <p key={i} className="text-xs text-amber-800">? {q}</p>)}
          <div className="flex gap-2"><Button size="sm" onClick={applyAi} data-testid="space-ai-apply-btn">{t("Aplicar")}</Button><Button size="sm" variant="ghost" onClick={discard}>{t("Descartar")}</Button></div>
        </div>
      )}
      {aiOn && aiRes?.photo && (
        <div className="space-y-1 rounded-xl border border-[var(--mc-orange)] p-3 text-xs" data-testid="photo-ai-result">
          <p className="text-sm font-medium">{t("Análisis de la foto (orientativo)")}</p>
          <p>{aiRes.photo.description}</p>
          {aiRes.photo.features?.map((f, i) => <p key={i}>• {f}</p>)}
          {aiRes.photo.possible_issues?.map((f, i) => <p key={`p${i}`} className="text-amber-800">⚠ {f}</p>)}
          {aiRes.photo.questions?.map((f, i) => <p key={`q${i}`} className="text-slate-600">? {f}</p>)}
          <Button size="sm" variant="ghost" onClick={discard}>{t("Cerrar")}</Button>
        </div>
      )}

      <div>
        <div className="flex items-center justify-between"><p className="mc-label">{t("Obstáculos e instalaciones")}</p>
          <Button size="sm" variant="ghost" data-testid="add-obstacle-btn" onClick={() => updateSpace({ obstacles: [...obs, { type: "columna", label: "", wall: "A", x: 0, width: 250, y: 0, height: null }] })}><Plus size={14} />{t("Agregar")}</Button>
        </div>
        <div className="space-y-2">
          {obs.map((o, i) => (
            <div key={i} className="grid grid-cols-[1fr_1fr_auto] gap-2 rounded-lg border p-2" data-testid={`obstacle-${i}`}>
              <SelectField value={o.type} onChange={(v) => setOb(i, { type: v })} options={tr(OBS)} testId={`obstacle-type-${i}`} />
              <SelectField value={o.wall || "A"} onChange={(v) => setOb(i, { wall: v })} options={["A", "B", "C"].map((w) => [w, t("Pared {wall}", { wall: w })])} />
              <button onClick={() => updateSpace({ obstacles: obs.filter((_, j) => j !== i) })} aria-label={t("Eliminar obstáculo")} className="p-2 text-slate-400 hover:text-red-600" data-testid={`obstacle-delete-${i}`}><Trash2 size={16} /></button>
              <NumField label={t("Desde izq.")} value={o.x} onCommit={(v) => setOb(i, { x: v })} />
              <NumField label={t("Ancho")} value={o.width} onCommit={(v) => setOb(i, { width: v })} />
              <span />
              <NumField label={t("Desde suelo")} value={o.y} onCommit={(v) => setOb(i, { y: v })} />
              <NumField label={t("Alto (vacío = total)")} value={o.height} onCommit={(v) => setOb(i, { height: v })} />
            </div>
          ))}
        </div>
      </div>
      <TextField area label={t("Irregularidades, desniveles, notas")} value={[...(space.irregularities || []), space.notes].filter(Boolean).join("\n")} onCommit={(v) => updateSpace({ notes: v, irregularities: [] })} testId="space-notes-input" />

      <div>
        <p className="mc-label">{t("Fotografías")}</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {(space.photos || []).map((p) => <PhotoThumb key={p.id} id={p.id} />)}
          <label className="flex h-20 w-20 cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed text-xs text-slate-500" data-testid="space-photo-upload">
            <Camera size={18} />{t("Foto")}<input type="file" accept="image/*" capture="environment" className="hidden" onChange={upload} />
          </label>
        </div>
      </div>

      {normalizeSpaceType(space.type) === "cocina" && (
        <div className="grid grid-cols-2 gap-2 rounded-xl border p-3">
          <p className="mc-label col-span-2">{t("Encimera")}</p>
          <SelectField label={t("Material")} value={space.countertop?.type} onChange={(v) => updateSpace({ countertop: { ...space.countertop, type: v } })} options={tr(CT)} testId="countertop-type-select" />
          <SelectField label={t("En la cotización")} value={space.countertop?.mode} onChange={(v) => updateSpace({ countertop: { ...space.countertop, mode: v } })} options={tr(CT_MODE)} testId="countertop-mode-select" />
          {space.countertop?.mode === "included" && (
            <>
              <NumField label={t("Metros lineales")} suffix="m" step={0.01} value={space.countertop?.length_m} onCommit={(v) => updateSpace({ countertop: { ...space.countertop, length_m: v } })} testId="countertop-length-input" />
              <NumField label={t("Precio por metro")} suffix="$" value={space.countertop?.price_per_m} onCommit={(v) => updateSpace({ countertop: { ...space.countertop, price_per_m: v } })} testId="countertop-price-input" />
            </>
          )}
        </div>
      )}
    </div>
  );
};

const PhotoThumb = ({ id }) => {
  const [src, setSrc] = useState(null);
  if (!src) api.get(`/files/${id}`, { responseType: "blob" }).then((r) => setSrc(URL.createObjectURL(r.data))).catch(() => {});
  return src ? <img src={src} alt={t("Foto del espacio")} className="h-20 w-20 rounded-lg object-cover" /> : <div className="h-20 w-20 rounded-lg bg-slate-100" />;
};
