import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { NumField, SelectField, TextField } from "../components/Field";
import { api, API, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { LANGUAGES, getLang, sysText, t } from "../lib/i18n";
import { SHORTCUTS } from "./Home";

const TABS = [["company", "Empresa"], ["build", "Constructivo"], ["commercial", "Comercial"], ["ai", "IA"], ["home", "Inicio"], ["account", "Cuenta"]];
/** Opciones [clave, etiqueta en español] → etiqueta traducida (las claves internas no cambian). */
const tr = (list) => list.map(([k, l]) => [k, t(l)]);

export default function Profile() {
  const { session, reload } = useAuth();
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "company";
  const c = session.company;
  const [cat, setCat] = useState({ materials: [], edgebands: [], hardware: [] });
  useEffect(() => { Promise.all(["materials", "edgebands", "hardware"].map((k) => api.get(`/catalog/${k}`))).then(([m, e, h]) => setCat({ materials: m.data, edgebands: e.data, hardware: h.data })); }, []);
  const save = async (patch) => { try { await api.put("/company", patch); await reload(); toast.success(t("Guardado")); } catch (e) { toast.error(errMsg(e)); } };
  const setC = (k) => (v) => save({ [k]: v });
  const setCom = (k) => (v) => save({ commercial: { ...c.commercial, [k]: v } });
  const prefs = c.prefs || {};
  const setPref = (sec, k) => (v) => save({ prefs: { ...prefs, [sec]: { ...(prefs[sec] || {}), [k]: v } } });
  const logo = async (e) => {
    const fd = new FormData();
    fd.append("file", e.target.files[0]);
    try { const { data } = await api.post("/files", fd); save({ logo_file_id: data.id }); } catch (e2) { toast.error(errMsg(e2)); }
  };
  // Nombres del catálogo: los genéricos de ModelCut se traducen; los que escribió el carpintero, no.
  const opts = (list) => list.map((x) => [x.id, sysText(x.name)]);
  const rules = prefs.rules || {};
  return (
    <div className="mx-auto max-w-3xl mc-fade space-y-5" data-testid="profile-page">
      <h1 className="text-3xl font-bold">{t("Perfil y preferencias")}</h1>
      <div className="no-scrollbar flex gap-1 overflow-x-auto">
        {TABS.map(([k, l]) => <button key={k} onClick={() => setSp({ tab: k })} data-testid={`profile-tab-${k}`} className={`whitespace-nowrap rounded-full px-4 py-1.5 text-sm ${tab === k ? "bg-[var(--mc-ink)] text-white" : "bg-white"}`}>{t(l)}</button>)}
      </div>
      <div className="mc-card grid gap-3 p-5 sm:grid-cols-2">
        {tab === "company" && <>
          <TextField label={t("Nombre comercial")} value={c.name} onCommit={setC("name")} testId="pf-name" />
          <TextField label={t("NIT / RIF")} value={c.tax_id} onCommit={setC("tax_id")} testId="pf-taxid" />
          <TextField label={t("Teléfono")} value={c.phone} onCommit={setC("phone")} /><TextField label="WhatsApp" value={c.whatsapp} onCommit={setC("whatsapp")} />
          <TextField label={t("Correo")} value={c.email} onCommit={setC("email")} /><TextField label={t("Dirección")} value={c.address} onCommit={setC("address")} />
          <TextField label={t("Ciudad")} value={c.city} onCommit={setC("city")} />
          <SelectField label={t("País")} value={c.country} onChange={setC("country")} options={[["CO", "Colombia"], ["VE", "Venezuela"]]} testId="pf-country" />
          <p className="text-xs text-slate-500 sm:col-span-2">{t("Moneda: {currency} · {tax} {pct}% · unidades en mm · idioma de la interfaz: {lang}", { currency: session.country?.currency, tax: session.country?.tax_name, pct: session.country?.tax_pct, lang: LANGUAGES[getLang()].label })}</p>
          <label className="text-sm sm:col-span-2">{t("Logotipo:")} <input type="file" accept="image/*" onChange={logo} data-testid="pf-logo-upload" /> {c.logo_file_id && `✓ ${t("cargado")}`}</label>
        </>}
        {tab === "build" && <>
          {[["carcass", "Material de estructura"], ["front", "Material de frentes"], ["back", "Material de fondos"], ["drawer", "Material de cajas de cajón"]].map(([k, l]) => (
            <SelectField key={k} label={t(l)} value={prefs.default_materials?.[k]} onChange={setPref("default_materials", k)} options={opts(cat.materials)} testId={`pf-mat-${k}`} />
          ))}
          <SelectField label={t("Canto estructura")} value={prefs.default_materials?.edge} onChange={setPref("default_materials", "edge")} options={opts(cat.edgebands)} />
          <SelectField label={t("Canto frentes")} value={prefs.default_materials?.edge_front} onChange={setPref("default_materials", "edge_front")} options={opts(cat.edgebands)} />
          {[["hinge", "Bisagra favorita"], ["slide", "Corredera favorita"], ["handle", "Manija favorita"]].map(([k, l]) => (
            <SelectField key={k} label={t(l)} value={prefs.default_hardware?.[k]} onChange={setPref("default_hardware", k)} options={opts(cat.hardware)} allowEmpty={t("Ninguna")} />
          ))}
          <SelectField label={t("Sistema de ensamble")} value={rules.assembly || "between"} onChange={setPref("rules", "assembly")} options={tr([["between", "Base entre laterales"], ["over", "Laterales sobre base"]])} testId="pf-assembly" />
          <SelectField label={t("Montaje del fondo")} value={rules.back_mount || "groove"} onChange={setPref("rules", "back_mount")} options={tr([["groove", "Ranurado"], ["overlay", "Clavado atrás"], ["none", "Sin fondo"]])} />
          <NumField label={t("Separación entre puertas")} step={0.5} value={rules.door_gap ?? 3} onCommit={setPref("rules", "door_gap")} testId="pf-door-gap" />
          <NumField label={t("Holgura perimetral frentes")} step={0.5} value={rules.edge_gap ?? 1.5} onCommit={setPref("rules", "edge_gap")} />
          <NumField label={t("Holgura correderas (total)")} value={rules.slide_clearance ?? 26} onCommit={setPref("rules", "slide_clearance")} />
          <NumField label={t("Profundidad ranura fondo")} value={rules.groove_depth ?? 8} onCommit={setPref("rules", "groove_depth")} />
          <NumField label={t("Altura habitual de zócalo")} value={prefs.plinth_height ?? 100} onCommit={(v) => save({ prefs: { ...prefs, plinth_height: v } })} testId="pf-plinth" />
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!rules.edge_deduct_cut} onChange={(e) => setPref("rules", "edge_deduct_cut")(e.target.checked)} />{t("Descontar canto en medida de corte")}</label>
        </>}
        {tab === "commercial" && <>
          <SelectField label={t("Cálculo del beneficio")} value={c.commercial.margin_mode} onChange={setCom("margin_mode")} options={tr([["markup_on_cost", "Recargo sobre coste"], ["margin_on_sale", "Margen sobre venta"]])} testId="pf-margin-mode" />
          <NumField label={t("Porcentaje")} suffix="%" value={c.commercial.margin_pct} onCommit={setCom("margin_pct")} testId="pf-margin-pct" />
          <NumField label={t("Impuesto")} suffix="%" value={c.commercial.tax_pct} onCommit={setCom("tax_pct")} />
          <NumField label={t("Mano de obra por mueble")} suffix="$" value={c.commercial.labor_per_module} onCommit={setCom("labor_per_module")} testId="pf-labor" />
          <NumField label={t("Corte por tablero")} suffix="$" value={c.commercial.cutting_per_board} onCommit={setCom("cutting_per_board")} />
          <NumField label={t("Instalación")} suffix="$" value={c.commercial.installation_cost} onCommit={setCom("installation_cost")} />
          <NumField label={t("Transporte")} suffix="$" value={c.commercial.transport_cost} onCommit={setCom("transport_cost")} />
          <NumField label={t("Montaje")} suffix="$" value={c.commercial.assembly_cost} onCommit={setCom("assembly_cost")} />
          <NumField label={t("Vigencia cotización")} suffix={t("días")} value={c.commercial.validity_days} onCommit={setCom("validity_days")} />
          <NumField label={t("Anticipo")} suffix="%" value={c.commercial.deposit_pct} onCommit={setCom("deposit_pct")} />
          <TextField label={t("Forma de pago")} value={c.commercial.payment_terms} onCommit={setCom("payment_terms")} />
          <TextField label={t("Garantía")} value={c.commercial.warranty} onCommit={setCom("warranty")} />
          <div className="sm:col-span-2"><TextField area label={t("Condiciones comerciales")} value={c.commercial.conditions} onCommit={setCom("conditions")} /></div>
        </>}
        {tab === "ai" && <>
          <SelectField label={t("Nivel de asistencia")} value={prefs.ai?.level} onChange={setPref("ai", "level")} options={tr([["completa", "Asistencia completa"], ["moderada", "Moderada"], ["solicitud", "Solo cuando lo pida"], ["ninguna", "Sin ayuda"]])} testId="pf-ai-level" />
          <NumField label={t("Propuestas en «Desde cero con IA»")} suffix={t("u")} min={1} value={prefs.ai?.proposals ?? 3} onCommit={setPref("ai", "proposals")} testId="pf-ai-proposals" />
          <SelectField label={t("Detalle de explicaciones")} value={prefs.ai?.detail} onChange={setPref("ai", "detail")} options={tr([["breve", "Breve"], ["normal", "Normal"], ["detallado", "Detallado"]])} />
          <SelectField label={t("Prioridad")} value={prefs.ai?.priority} onChange={setPref("ai", "priority")} options={tr([["economia", "Economía"], ["estetica", "Estética"], ["funcionalidad", "Funcionalidad"], ["facilidad", "Facilidad constructiva"]])} />
          <SelectField label={t("Experiencia")} value={c.experience} onChange={setC("experience")} options={tr([["principiante", "Principiante"], ["intermedio", "Intermedio"], ["experto", "Experto"]])} />
          <p className="text-xs text-slate-500 sm:col-span-2">{t("Plan actual: {plan} (límites provisionales). La IA nunca recibe datos personales de tus clientes.", { plan: sysText(session.plan?.name) || "—" })}</p>
        </>}
        {tab === "home" && Object.entries(SHORTCUTS).map(([k, [label]]) => {
          const on = (prefs.home_shortcuts || []).includes(k);
          return <label key={k} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={on} data-testid={`pf-shortcut-${k}`} onChange={() => save({ prefs: { ...prefs, home_shortcuts: on ? prefs.home_shortcuts.filter((x) => x !== k) : [...(prefs.home_shortcuts || []), k] } })} />{t(label)}</label>;
        })}
        {tab === "account" && <>
          <p className="text-sm sm:col-span-2">{session.user.email} · {session.user.email_verified ? t("correo verificado") : t("correo sin verificar")} · {t("acceso:")} {(session.user.auth_providers || []).join(", ")}</p>
          {!session.user.email_verified && <p className="text-xs text-amber-800 sm:col-span-2">{t("El envío de correos aún no está configurado: el enlace de verificación queda registrado en el servidor.")}</p>}
          <Button variant="outline" asChild data-testid="pf-export-btn"><a href={`${API}/account/export`} target="_blank" rel="noreferrer">{t("Exportar mis datos (JSON)")}</a></Button>
          <Button variant="ghost" className="text-red-600" data-testid="pf-delete-btn" onClick={async () => { if (window.confirm(t("¿Eliminar tu cuenta y todos tus datos? No se puede deshacer."))) { await api.delete("/account").catch((e) => toast.error(errMsg(e))); window.location.href = "/login"; } }}>{t("Eliminar cuenta")}</Button>
        </>}
      </div>
    </div>
  );
}
