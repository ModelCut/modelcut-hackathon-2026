import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Plus, Star } from "lucide-react";
import { Button } from "../components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { NumField, SelectField, TextField } from "../components/Field";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { money } from "../lib/format";
import { sysText, t } from "../lib/i18n";

const MCATS = [["", "Todos"], ["solidos", "Colores sólidos"], ["maderas_claras", "Maderas claras"], ["maderas_oscuras", "Maderas oscuras"], ["texturas_naturales", "Texturas naturales"], ["piedras", "Piedras"], ["mate", "Mate"], ["brillante", "Brillantes"], ["especiales", "Especiales"]];
const HTYPES = [["hinge", "Bisagra"], ["slide", "Corredera"], ["handle", "Manija / tirador"], ["push", "Sistema push"], ["lift", "Apertura elevable"], ["leg", "Pata"], ["profile", "Perfil"], ["accessory", "Accesorio"]];
const BLANK = { materials: { name: "", kind: "melamina", thickness: 18, board_length: 2440, board_width: 1830, price_per_board: 0, color: "#C9A27A", has_grain: false, category: "solidos", brand: "", supplier: "" },
  edgebands: { name: "", thickness: 0.45, width: 22, color: "#FFFFFF", price_per_m: 0, supplier: "" },
  hardware: { name: "", type: "hinge", manufacturer: "", reference: "", price: 0, supplier: "", notes: "", specs: {} } };
const tr = (list) => list.map(([k, l]) => [k, t(l)]);

const Editor = ({ kind, item, onClose, onSaved }) => {
  const [f, setF] = useState(item);
  useEffect(() => { setF(item); }, [item]);
  if (!f) return null;
  const s = (k) => (v) => setF({ ...f, [k]: v });
  const save = async () => {
    try { f.id ? await api.put(`/catalog/${kind}/${f.id}`, f) : await api.post(`/catalog/${kind}`, f); onSaved(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-h-[90vh] overflow-y-auto" data-testid="catalog-editor">
        <DialogHeader><DialogTitle>{f.id ? t("Editar") : t("Nuevo")}</DialogTitle></DialogHeader>
        <div className="grid grid-cols-2 gap-2">
          {/* El nombre se edita tal como está guardado (dato del catálogo). */}
          <div className="col-span-2"><TextField label={t("Nombre")} value={f.name} onCommit={s("name")} testId="cat-name" /></div>
          {kind === "materials" && <>
            <NumField label={t("Espesor")} value={f.thickness} onCommit={s("thickness")} testId="cat-thickness" />
            <NumField label={t("Precio por tablero")} suffix="$" value={f.price_per_board} onCommit={s("price_per_board")} testId="cat-price" />
            <NumField label={t("Largo tablero")} value={f.board_length} onCommit={s("board_length")} />
            <NumField label={t("Ancho tablero")} value={f.board_width} onCommit={s("board_width")} />
            <SelectField label={t("Categoría")} value={f.category} onChange={s("category")} options={tr(MCATS.slice(1))} />
            <div><label className="text-xs text-slate-600">{t("Color")}</label><input type="color" value={f.color} onChange={(e) => s("color")(e.target.value)} className="mt-1 h-10 w-full rounded" data-testid="cat-color" /></div>
            <TextField label={t("Marca")} value={f.brand} onCommit={s("brand")} /><TextField label={t("Proveedor")} value={f.supplier} onCommit={s("supplier")} />
            <label className="col-span-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={!!f.has_grain} onChange={(e) => s("has_grain")(e.target.checked)} data-testid="cat-grain" />{t("Tiene veta (no rotar en el corte)")}</label>
          </>}
          {kind === "edgebands" && <>
            <NumField label={t("Espesor")} step={0.05} value={f.thickness} onCommit={s("thickness")} /><NumField label={t("Ancho")} value={f.width} onCommit={s("width")} />
            <NumField label={t("Precio por metro")} suffix="$" value={f.price_per_m} onCommit={s("price_per_m")} testId="cat-edge-price" /><TextField label={t("Proveedor")} value={f.supplier} onCommit={s("supplier")} />
          </>}
          {kind === "hardware" && <>
            <SelectField label={t("Tipo")} value={f.type} onChange={s("type")} options={tr(HTYPES)} /><NumField label={t("Precio unidad")} suffix="$" value={f.price} onCommit={s("price")} testId="cat-hw-price" />
            <TextField label={t("Fabricante")} value={f.manufacturer} onCommit={s("manufacturer")} /><TextField label={t("Referencia")} value={f.reference} onCommit={s("reference")} />
            {f.type === "slide" && <>
              <NumField label={t("Holgura total verificada")} value={f.specs?.clearance_total} onCommit={(v) => s("specs")({ ...f.specs, clearance_total: v })} hint={t("Según ficha del fabricante")} testId="cat-slide-clearance" />
              <TextField label={t("Largos disponibles (mm, coma)")} value={(f.specs?.lengths || []).join(",")} onCommit={(v) => s("specs")({ ...f.specs, lengths: v.split(",").map(Number).filter(Boolean) })} />
            </>}
            <div className="col-span-2"><TextField area label={t("Instrucciones de instalación / notas")} value={f.notes} onCommit={s("notes")} /></div>
          </>}
        </div>
        <Button onClick={save} data-testid="cat-save-btn">{t("Guardar")}</Button>
      </DialogContent>
    </Dialog>
  );
};

export default function Catalog() {
  const [sp, setSp] = useSearchParams();
  const kind = sp.get("tab") || "materials";
  const [items, setItems] = useState([]);
  const [cat, setCat] = useState("");
  const [edit, setEdit] = useState(null);
  const [fav, setFav] = useState(() => JSON.parse(localStorage.getItem("mc:fav") || "[]"));
  const [compare, setCompare] = useState([]);
  const { session } = useAuth();
  const load = () => api.get(`/catalog/${kind}`).then((r) => setItems(r.data));
  useEffect(() => { load(); setCompare([]); }, [kind]); // eslint-disable-line react-hooks/exhaustive-deps
  const toggleFav = (id) => { const n = fav.includes(id) ? fav.filter((x) => x !== id) : [...fav, id]; setFav(n); localStorage.setItem("mc:fav", JSON.stringify(n)); };
  const shown = items.filter((i) => !cat || i.category === cat || (cat === "fav" && fav.includes(i.id)));
  const priceOf = (i) => i.price_per_board ?? i.price_per_m ?? i.price;
  return (
    <div className="mc-fade space-y-5" data-testid="catalog-page">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-3xl font-bold">{t("nav.catalog")}</h1>
        <div className="flex rounded-full bg-white p-1 text-sm">
          {[["materials", "Tableros y colores"], ["edgebands", "Cantos"], ["hardware", "Herrajes"]].map(([k, l]) => (
            <button key={k} onClick={() => setSp({ tab: k })} data-testid={`catalog-tab-${k}`} className={`rounded-full px-3 py-1 ${kind === k ? "bg-[var(--mc-ink)] text-white" : ""}`}>{t(l)}</button>
          ))}
        </div>
        <Button className="rounded-full" onClick={() => setEdit({ ...BLANK[kind] })} data-testid="catalog-add-btn"><Plus size={16} className="mr-1" />{t("Agregar")}</Button>
      </div>
      {kind === "materials" && (
        <div className="no-scrollbar flex gap-2 overflow-x-auto">
          {[...MCATS, ["fav", "★ Favoritos"]].map(([k, l]) => <button key={k} onClick={() => setCat(k)} data-testid={`mcat-${k || "all"}`} className={`whitespace-nowrap rounded-full border px-3 py-1 text-xs ${cat === k ? "bg-[var(--mc-chestnut)] text-white" : "bg-white"}`}>{t(l)}</button>)}
        </div>
      )}
      {compare.length > 1 && (
        <div className="mc-card flex gap-2 p-3" data-testid="compare-panel">
          {compare.map((id) => { const m = items.find((x) => x.id === id); return <div key={id} className="flex-1 text-center text-xs"><div className="h-24 rounded-lg border" style={{ background: m?.color }} />{sysText(m?.name)}</div>; })}
        </div>
      )}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {shown.map((i) => (
          <div key={i.id} className="mc-card overflow-hidden" data-testid={`catalog-item-${i.id}`}>
            <button className="block h-24 w-full" aria-label={t("Editar")} style={{ background: i.color || "var(--mc-chestnut-soft)" }} onClick={() => setEdit(i)} />
            <div className="space-y-1 p-3">
              <p className="text-sm font-medium leading-tight">{sysText(i.name)}</p>
              <p className={`font-mono text-xs ${priceOf(i) ? "" : "text-amber-700"}`}>{priceOf(i) ? money(priceOf(i), session.country) : t("Sin precio")}{kind === "hardware" && Object.keys(i.specs || {}).length ? ` · ${t("verificada")}` : ""}</p>
              <div className="flex gap-2 text-slate-400">
                <button onClick={() => toggleFav(i.id)} aria-label={t("Favorito")} data-testid={`fav-${i.id}`}><Star size={14} className={fav.includes(i.id) ? "fill-[var(--mc-orange)] text-[var(--mc-orange)]" : ""} /></button>
                {kind === "materials" && <button className="text-[11px] hover:text-[var(--mc-ink)]" onClick={() => setCompare(compare.includes(i.id) ? compare.filter((x) => x !== i.id) : [...compare, i.id].slice(-3))} data-testid={`compare-${i.id}`}>{compare.includes(i.id) ? t("Quitar") : t("Comparar")}</button>}
              </div>
            </div>
          </div>
        ))}
      </div>
      <p className="text-xs text-slate-500">{t("Colores en pantalla orientativos hasta confirmar muestra física. Los precios son tuyos: configúralos según tu proveedor.")}</p>
      {edit && <Editor kind={kind} item={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); toast.success(t("Guardado")); }} />}
    </div>
  );
}
