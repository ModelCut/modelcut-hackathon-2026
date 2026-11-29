import { useNavigate } from "react-router-dom";
import { FileText, Grid3x3, Clock, Sparkles, Users, Palette, FolderOpen, Wrench, CalendarDays, Plus } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "../lib/auth";
import { api, errMsg } from "../lib/api";
import { t } from "../lib/i18n";

export const SHORTCUTS = {
  clients: ["Mis clientes", "/clientes", Users], quotes: ["Mis cotizaciones", "/trabajos?f=cotizacion_enviada", FileText],
  materials: ["Mis materiales", "/catalogo", Palette], hardware: ["Mis herrajes", "/catalogo?tab=hardware", Wrench],
  projects: ["Proyectos", "/trabajos", FolderOpen], calendar: ["Agenda y tareas", "/clientes?view=tareas", CalendarDays],
};

const ACTIONS = [
  { k: "quote", icon: FileText, to: "/cotizar", cls: "bg-[var(--mc-ink)] text-white", sub: "text-slate-300", n: "01" },
  { k: "cut", icon: Grid3x3, cls: "bg-white", sub: "text-slate-500", n: "02" },
  { k: "continue", icon: Clock, to: "/trabajos", cls: "bg-white", sub: "text-slate-500", n: "03" },
  { k: "ai", icon: Sparkles, to: "/ia", cls: "bg-[var(--mc-chestnut)] text-white", sub: "text-orange-100", n: "04" },
];

export default function Home() {
  const { session } = useAuth();
  const nav = useNavigate();
  const shortcuts = session.company?.prefs?.home_shortcuts || [];

  const startCut = async () => {
    try {
      const { data } = await api.post("/projects", { name: t("Despiece sin título"), kind: "despiece", category: "personalizado", last_step: "design" });
      nav(`/proyecto/${data.id}?tab=design`);
    } catch (e) { toast.error(errMsg(e)); }
  };

  return (
    <div className="mc-fade">
      <p className="mc-label">{t("Hola, {name}", { name: session.user.name?.split(" ")[0] || "" })}</p>
      <h1 className="mt-1 text-3xl font-extrabold sm:text-4xl lg:text-5xl">{t("¿Qué vamos a hacer hoy?")}</h1>
      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        {ACTIONS.map((a, i) => (
          <button key={a.k} data-testid={`home-action-${a.k}`} onClick={() => (a.k === "cut" ? startCut() : nav(a.to))}
            style={{ animationDelay: `${i * 70}ms` }}
            className={`mc-fade group relative flex min-h-[150px] flex-col justify-between overflow-hidden rounded-3xl border border-[var(--mc-line)] p-6 text-left transition-transform duration-200 hover:-translate-y-1 active:scale-[0.99] sm:min-h-[200px] ${a.cls}`}>
            <div className="flex items-start justify-between">
              <a.icon size={30} strokeWidth={1.6} />
              <span className="font-mono text-xs opacity-60">{a.n}</span>
            </div>
            <div>
              <h2 className="text-2xl font-bold sm:text-3xl">{t(`home.${a.k}`)}</h2>
              <p className={`mt-1 text-sm ${a.sub}`}>{t(`home.${a.k}.d`)}</p>
            </div>
            <span className="absolute -bottom-10 -right-10 h-32 w-32 rounded-full bg-[var(--mc-orange)] opacity-0 blur-2xl transition-opacity duration-300 group-hover:opacity-30" />
          </button>
        ))}
      </div>
      <div className="mt-8 flex flex-wrap gap-2" data-testid="home-shortcuts">
        {shortcuts.filter((s) => SHORTCUTS[s]).map((s) => {
          const [label, to, Icon] = SHORTCUTS[s];
          return (
            <button key={s} data-testid={`shortcut-${s}`} onClick={() => nav(to)} className="flex items-center gap-2 rounded-full border bg-white px-4 py-2 text-sm hover:bg-[var(--mc-chestnut-soft)]">
              <Icon size={15} />{t(label)}
            </button>
          );
        })}
        <button data-testid="customize-home-btn" onClick={() => nav("/perfil?tab=home")} className="flex items-center gap-1 rounded-full px-3 py-2 text-sm text-slate-500 hover:text-[var(--mc-chestnut)]">
          <Plus size={15} /> {t("Personalizar inicio")}
        </button>
      </div>
    </div>
  );
}
