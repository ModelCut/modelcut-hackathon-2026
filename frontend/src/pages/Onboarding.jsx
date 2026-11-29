import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { CATEGORIES } from "../lib/format";
import { t } from "../lib/i18n";

const EXP = [["principiante", "Estoy empezando"], ["intermedio", "Tengo experiencia"], ["experto", "Soy experto"]];
const FAB = [["", "Sin definir"], ["taller_propio", "Corto en mi taller"], ["centro_corte", "Uso centro de corte"], ["mixto", "Mixto"]];

export default function Onboarding() {
  const { session, reload } = useAuth();
  const c = session.company;
  const [f, setF] = useState({ name: c.name, phone: c.phone, whatsapp: c.whatsapp, city: c.city, country: c.country, experience: c.experience, furniture_types: c.furniture_types || [], fabrication_mode: c.fabrication_mode || "" });
  const nav = useNavigate();
  const finish = async (save) => {
    try {
      if (save) await api.put("/company", f);
      await api.put("/me", { onboarded: true });
      await reload();
      nav("/");
    } catch (e) { toast.error(errMsg(e)); }
  };
  const toggle = (k) => setF({ ...f, furniture_types: f.furniture_types.includes(k) ? f.furniture_types.filter((x) => x !== k) : [...f.furniture_types, k] });
  return (
    <div className="mx-auto max-w-2xl mc-fade space-y-6" data-testid="onboarding">
      <div>
        <p className="mc-label">{t("Configuración inicial · puedes completarla después")}</p>
        <h1 className="mt-1 text-3xl font-bold">{t("Cuéntanos de tu taller")}</h1>
      </div>
      <div className="mc-card grid gap-4 p-5 sm:grid-cols-2">
        <div><Label>{t("Nombre comercial")}</Label><Input data-testid="onb-name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></div>
        <div><Label>{t("Ciudad")}</Label><Input data-testid="onb-city" value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} /></div>
        <div><Label>{t("Teléfono")}</Label><Input data-testid="onb-phone" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></div>
        <div><Label>WhatsApp</Label><Input data-testid="onb-whatsapp" value={f.whatsapp} onChange={(e) => setF({ ...f, whatsapp: e.target.value })} /></div>
        <div><Label>{t("País")}</Label>
          <select data-testid="onb-country" className="h-10 w-full rounded-md border bg-white px-3 text-sm" value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })}>
            <option value="CO">Colombia</option><option value="VE">Venezuela</option>
          </select>
        </div>
        <div><Label>{t("Modalidad de fabricación")}</Label>
          <select data-testid="onb-fabrication" className="h-10 w-full rounded-md border bg-white px-3 text-sm" value={f.fabrication_mode} onChange={(e) => setF({ ...f, fabrication_mode: e.target.value })}>
            {FAB.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}
          </select>
        </div>
      </div>
      <div className="mc-card p-5">
        <Label>{t("Tu experiencia (la IA adapta sus explicaciones)")}</Label>
        <div className="mt-2 flex flex-wrap gap-2">
          {EXP.map(([k, l]) => (
            <button key={k} data-testid={`onb-exp-${k}`} onClick={() => setF({ ...f, experience: k })} className={`rounded-full border px-4 py-2 text-sm ${f.experience === k ? "bg-[var(--mc-ink)] text-white" : "bg-white"}`}>{t(l)}</button>
          ))}
        </div>
        <Label className="mt-5 block">{t("Muebles que haces habitualmente")}</Label>
        <div className="mt-2 flex flex-wrap gap-2">
          {CATEGORIES.map(([k, l]) => (
            <button key={k} data-testid={`onb-type-${k}`} onClick={() => toggle(k)} className={`rounded-full border px-3 py-1.5 text-sm ${f.furniture_types.includes(k) ? "border-[var(--mc-chestnut)] bg-[var(--mc-chestnut-soft)] text-[var(--mc-chestnut)]" : "bg-white"}`}>{t(l)}</button>
          ))}
        </div>
      </div>
      <div className="flex justify-between">
        <Button variant="ghost" onClick={() => finish(false)} data-testid="onb-skip">{t("Saltar por ahora")}</Button>
        <Button className="rounded-full px-8" onClick={() => finish(true)} data-testid="onb-save">{t("Guardar y empezar")}</Button>
      </div>
    </div>
  );
}
