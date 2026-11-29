import { useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { Bell, Home, Users, FolderOpen, Palette, User, Shield, LogOut, WifiOff } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger, DropdownMenuSeparator } from "./ui/dropdown-menu";
import { Logo } from "./Logo";
import { AiSourceBadge } from "./AiSourceBadge";
import { useAuth } from "../lib/auth";
import { api } from "../lib/api";
import { t, tServer } from "../lib/i18n";
import { LanguageSwitch } from "./LanguageSwitch";

const NAV = [["/", "nav.home", Home], ["/clientes", "nav.clients", Users], ["/trabajos", "nav.works", FolderOpen], ["/catalogo", "nav.catalog", Palette]];

const Notifications = () => {
  const [items, setItems] = useState([]);
  const nav = useNavigate();
  const load = () => api.get("/notifications").then((r) => setItems(r.data)).catch(() => {});
  useEffect(() => { load(); const i = setInterval(load, 60000); return () => clearInterval(i); }, []);
  const unread = items.filter((n) => !n.read).length;
  return (
    <DropdownMenu onOpenChange={(o) => { if (o && unread) api.post("/notifications/read").then(load); }}>
      <DropdownMenuTrigger data-testid="notifications-btn" aria-label={t("Notificaciones")} className="relative rounded-full p-2 hover:bg-[var(--mc-chestnut-soft)]">
        <Bell size={18} />
        {unread > 0 && <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-[var(--mc-orange)]" data-testid="notifications-dot" />}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        {items.length === 0 && <div className="p-3 text-sm text-slate-500">{t("Sin notificaciones")}</div>}
        {items.slice(0, 8).map((n) => (
          <DropdownMenuItem key={n.id} onClick={() => nav(`/cotizacion/${n.ref}`)} className="text-sm">{tServer(n.text)}</DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
};

export const AppShell = ({ children }) => {
  const { session, logout } = useAuth();
  const nav = useNavigate();
  const [offline, setOffline] = useState(!navigator.onLine);
  useEffect(() => {
    const on = () => setOffline(false);
    const off = () => setOffline(true);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", off); };
  }, []);
  const isAdmin = session?.user?.role === "admin";
  return (
    <div className="min-h-screen pb-20 md:pb-0">
      <header className="no-print sticky top-0 z-40 border-b border-[var(--mc-line)] bg-[var(--mc-cream)]/80 backdrop-blur-xl">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-4 px-4">
          <Link to="/" data-testid="header-home-link"><Logo className="h-7" /></Link>
          <nav className="ml-6 hidden gap-1 md:flex">
            {NAV.map(([to, k]) => (
              <NavLink key={to} to={to} end={to === "/"} data-testid={`nav-${k.split(".")[1]}`}
                className={({ isActive }) => `rounded-full px-3 py-1.5 text-sm transition-colors ${isActive ? "bg-[var(--mc-ink)] text-white" : "text-slate-600 hover:bg-[var(--mc-chestnut-soft)]"}`}>
                {t(k)}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            {offline && <span className="flex items-center gap-1 rounded-full bg-amber-100 px-2 py-1 text-xs text-amber-900" data-testid="offline-badge"><WifiOff size={12} /> {t("Sin conexión")}</span>}
            <LanguageSwitch scope="app" className="mr-1" />
            <AiSourceBadge />
            <Notifications />
            <DropdownMenu>
              <DropdownMenuTrigger data-testid="profile-menu-btn" aria-label={t("Menú de la cuenta")} className="flex h-9 w-9 items-center justify-center rounded-full bg-[var(--mc-chestnut)] text-sm font-semibold text-white">
                {(session?.user?.name || "?").slice(0, 1).toUpperCase()}
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <div className="px-2 py-1.5 text-xs text-slate-500">{session?.user?.email}</div>
                <DropdownMenuItem data-testid="menu-profile" onClick={() => nav("/perfil")}><User size={14} className="mr-2" />{t("Perfil y preferencias")}</DropdownMenuItem>
                {isAdmin && <DropdownMenuItem data-testid="menu-admin" onClick={() => nav("/admin")}><Shield size={14} className="mr-2" />{t("Administración")}</DropdownMenuItem>}
                <DropdownMenuSeparator />
                <DropdownMenuItem data-testid="menu-logout" onClick={async () => { await logout(); nav("/login"); }}><LogOut size={14} className="mr-2" />{t("Cerrar sesión")}</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
      <nav className="no-print fixed inset-x-0 bottom-0 z-40 grid grid-cols-4 border-t border-[var(--mc-line)] bg-white/95 backdrop-blur md:hidden">
        {NAV.map(([to, k, Icon]) => (
          <NavLink key={to} to={to} end={to === "/"} data-testid={`mobile-nav-${k.split(".")[1]}`}
            className={({ isActive }) => `flex flex-col items-center gap-0.5 py-2 text-[11px] ${isActive ? "text-[var(--mc-chestnut)]" : "text-slate-500"}`}>
            <Icon size={20} />{t(k)}
          </NavLink>
        ))}
      </nav>
    </div>
  );
};
