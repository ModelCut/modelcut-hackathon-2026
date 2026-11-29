import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { api, errMsg } from "../lib/api";
import { sysText, t } from "../lib/i18n";

const STATS = [["users", "Usuarios"], ["companies", "Empresas"], ["clients", "Clientes"], ["projects", "Proyectos"], ["quotes", "Cotizaciones"]];
const ROLES = [["admin", "Administrador"], ["carpenter", "Carpintero"], ["collaborator", "Colaborador"], ["supplier", "Proveedor"]];
// Ejemplo de configuración (código, no se traduce).
const AI_EXAMPLE = JSON.stringify({ tasks: { fast: { provider: "gemini", model: "gemini-3-flash-preview" } }, fallbacks: {} });

const JsonEditor = ({ value, onSave, testId }) => {
  const [v, setV] = useState(JSON.stringify(value, null, 2));
  useEffect(() => { setV(JSON.stringify(value, null, 2)); }, [value]);
  return (
    <div className="space-y-2">
      <textarea value={v} onChange={(e) => setV(e.target.value)} rows={8} className="w-full rounded-lg border bg-white p-2 font-mono text-xs" data-testid={testId} />
      <Button size="sm" onClick={() => { try { onSave(JSON.parse(v)); } catch (e) { toast.error(t("JSON no válido")); } }} data-testid={`${testId}-save`}>{t("Guardar")}</Button>
    </div>
  );
};

export default function Admin() {
  const [tab, setTab] = useState("stats");
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [plans, setPlans] = useState([]);
  const [countries, setCountries] = useState([]);
  const [ai, setAi] = useState([]);
  const load = () => {
    api.get("/admin/stats").then((r) => setStats(r.data));
    api.get("/admin/users").then((r) => setUsers(r.data));
    api.get("/admin/plans").then((r) => setPlans(r.data));
    api.get("/countries").then((r) => setCountries(r.data));
    api.get("/admin/ai-config").then((r) => setAi(r.data));
  };
  useEffect(() => { load(); }, []);
  const call = async (fn) => { try { await fn(); toast.success(t("Guardado")); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="mc-fade space-y-5" data-testid="admin-page">
      <h1 className="text-3xl font-bold">{t("Administración ModelCut")}</h1>
      <div className="no-scrollbar flex gap-1 overflow-x-auto">
        {[["stats", "Métricas"], ["users", "Usuarios"], ["plans", "Planes"], ["countries", "Países"], ["ai", "Proveedores IA"]].map(([k, l]) => (
          <button key={k} onClick={() => setTab(k)} data-testid={`admin-tab-${k}`} className={`rounded-full px-4 py-1.5 text-sm ${tab === k ? "bg-[var(--mc-ink)] text-white" : "bg-white"}`}>{t(l)}</button>
        ))}
      </div>
      {tab === "stats" && stats && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {STATS.map(([k, l]) => <div key={k} className="mc-card p-4"><p className="mc-label">{t(l)}</p><p className="text-2xl font-bold" data-testid={`admin-stat-${k}`}>{stats[k]}</p></div>)}
          </div>
          <div className="mc-card overflow-x-auto p-4">
            <p className="mc-label mb-2">{t("Consumo IA · {month} (caracteres como proxy; coste real según facturación del proveedor)", { month: stats.month })}</p>
            <table className="w-full text-sm" data-testid="admin-ai-usage"><thead><tr className="text-left text-xs text-slate-500">{["Tarea", "País", "Plan", "Modelo", "Llamadas", "OK", "Entrada", "Salida", "Imágenes"].map((h) => <th key={h} className="pr-3">{t(h)}</th>)}</tr></thead>
              <tbody>{stats.ai_usage_month.map((r, i) => <tr key={i} className="border-t">{[r.task, r.country, sysText(r.plan), r.model, r.calls, r.ok, r.in_chars, r.out_chars, r.images].map((v, j) => <td key={j} className="py-1 pr-3 font-mono text-xs">{v}</td>)}</tr>)}</tbody></table>
            {/* Los errores técnicos del proveedor se muestran tal cual (diagnóstico para el administrador). */}
            {stats.ai_errors.length > 0 && <p className="mt-3 text-xs text-red-700">{t("Últimos errores:")} {stats.ai_errors.slice(0, 3).map((e) => e.error).join(" | ")}</p>}
          </div>
        </div>
      )}
      {tab === "users" && (
        <div className="mc-card overflow-x-auto p-4">
          <table className="w-full min-w-[700px] text-sm" data-testid="admin-users"><tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-b">
                <td className="py-2">{u.name}<div className="text-xs text-slate-500">{u.email}</div></td>
                <td>{u.company?.name} · {u.company?.country}</td>
                <td><select value={u.role} aria-label={t("Rol")} onChange={(e) => call(() => api.put(`/admin/users/${u.id}`, { role: e.target.value }))} className="rounded border p-1 text-xs" data-testid={`admin-role-${u.id}`}>{ROLES.map(([r, l]) => <option key={r} value={r}>{t(l)}</option>)}</select></td>
                <td><select value={u.company?.plan_id} aria-label={t("Plan")} onChange={(e) => call(() => api.put(`/admin/companies/${u.company_id}`, { plan_id: e.target.value }))} className="rounded border p-1 text-xs">{plans.map((p) => <option key={p.id} value={p.id}>{sysText(p.name)}</option>)}</select></td>
                <td><Button size="sm" variant="ghost" onClick={() => call(() => api.put(`/admin/users/${u.id}`, { disabled: !u.disabled }))}>{u.disabled ? t("Habilitar") : t("Deshabilitar")}</Button></td>
              </tr>
            ))}
          </tbody></table>
        </div>
      )}
      {tab === "plans" && <div className="grid gap-4 md:grid-cols-3">{plans.map((p) => <div key={p.id} className="mc-card p-4"><p className="mb-2 font-semibold">{sysText(p.name)} {p.provisional && <span className="text-xs text-amber-700">({t("provisional")})</span>}</p><JsonEditor value={{ limits: p.limits, price_usd: p.price_usd }} onSave={(v) => call(() => api.put(`/admin/plans/${p.id}`, v))} testId={`admin-plan-${p.id}`} /></div>)}</div>}
      {tab === "countries" && <div className="grid gap-4 md:grid-cols-2">{countries.map((c) => { const { code, ...rest } = c; return <div key={code} className="mc-card p-4"><p className="mb-2 font-semibold">{c.name}</p><JsonEditor value={rest} onSave={(v) => call(() => api.put(`/admin/countries/${code}`, v))} testId={`admin-country-${code}`} /></div>; })}</div>}
      {tab === "ai" && (
        <div className="grid gap-4 md:grid-cols-2">
          {ai.map((c) => <div key={c.country} className="mc-card p-4"><p className="mb-1 font-semibold">{c.country}</p><p className="mb-2 text-xs text-slate-500">{t("Tareas: fast, vision, design. Ej: {example}. Respaldo solo si está configurado y probado.", { example: AI_EXAMPLE })}</p><JsonEditor value={{ tasks: c.tasks, fallbacks: c.fallbacks }} onSave={(v) => call(() => api.put(`/admin/ai-config/${c.country}`, v))} testId={`admin-ai-${c.country}`} /></div>)}
        </div>
      )}
    </div>
  );
}
