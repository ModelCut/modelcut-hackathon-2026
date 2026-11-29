import { useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Logo } from "../components/Logo";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useAuthConfig } from "../lib/authConfig";
import { t, tServer } from "../lib/i18n";

export default function Login() {
  const cfg = useAuthConfig(); // accesos activos según el servidor (Google y recuperación de contraseña, desactivados por ahora)
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ email: "", password: "", name: "", business_name: "", country: "CO" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const { reload } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      if (mode === "forgot") {
        const { data } = await api.post("/auth/forgot-password", { email: f.email });
        toast.success(tServer(data.message));
        setMode("login");
      } else {
        await api.post(mode === "login" ? "/auth/login" : "/auth/register", f);
        await reload();
        nav(loc.state?.from || "/");
      }
    } catch (e2) {
      setErr(errMsg(e2));
    } finally {
      setBusy(false);
    }
  };

  const google = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + "/";
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden lg:block">
        <img src="/brand/banner.webp" alt="ModelCut" className="absolute inset-0 h-full w-full object-cover object-right" />
      </div>
      <div className="mc-grain flex items-center justify-center px-6 py-10">
        <form onSubmit={submit} className="mc-fade w-full max-w-sm space-y-5" data-testid="auth-form">
          <div className="flex items-center justify-between gap-3"><Logo className="h-10" /><LanguageSwitch scope="app" /></div>
          <div>
            <h1 className="text-3xl font-bold">{mode === "login" ? t("Bienvenido de nuevo") : mode === "register" ? t("Crea tu cuenta") : t("Recuperar contraseña")}</h1>
            <p className="mt-1 text-sm text-slate-500">{t("Del diseño al corte, sin complicaciones.")}</p>
          </div>
          {mode !== "forgot" && cfg.googleLogin && (
            <>
              <Button type="button" variant="outline" className="h-11 w-full rounded-full bg-white" onClick={google} data-testid="google-login-btn">
                <img src="https://www.google.com/favicon.ico" alt="" className="mr-2 h-4 w-4" /> {t("Continuar con Google")}
              </Button>
              <div className="flex items-center gap-3 text-xs text-slate-400"><span className="h-px flex-1 bg-slate-200" />{t("o con correo")}<span className="h-px flex-1 bg-slate-200" /></div>
            </>
          )}
          {mode === "register" && (
            <>
              <div><Label>{t("Tu nombre")}</Label><Input data-testid="register-name-input" value={f.name} onChange={set("name")} required className="h-11 bg-white" /></div>
              <div><Label>{t("Nombre comercial (opcional)")}</Label><Input data-testid="register-business-input" value={f.business_name} onChange={set("business_name")} className="h-11 bg-white" /></div>
              <div><Label>{t("País")}</Label>
                <select data-testid="register-country-select" value={f.country} onChange={set("country")} className="h-11 w-full rounded-md border bg-white px-3 text-sm">
                  <option value="CO">Colombia</option><option value="VE">Venezuela</option>
                </select>
              </div>
            </>
          )}
          <div><Label>{t("Correo")}</Label><Input data-testid="auth-email-input" type="email" value={f.email} onChange={set("email")} required className="h-11 bg-white" /></div>
          {mode !== "forgot" && <div><Label>{t("Contraseña")}</Label><Input data-testid="auth-password-input" type="password" minLength={mode === "register" ? 8 : 1} value={f.password} onChange={set("password")} required className="h-11 bg-white" /></div>}
          {err && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" data-testid="auth-error">{err}</p>}
          <Button disabled={busy} className="h-11 w-full rounded-full" data-testid="auth-submit-btn">
            {busy ? t("Un momento…") : mode === "login" ? t("Entrar") : mode === "register" ? t("Crear cuenta") : t("Enviar enlace")}
          </Button>
          <div className="flex justify-between text-sm">
            {mode === "login" ? (
              <>
                {cfg.registration ? <button type="button" className="text-[var(--mc-chestnut)] hover:underline" onClick={() => setMode("register")} data-testid="switch-register">{t("Crear cuenta")}</button>
                  : cfg.loaded && <span className="text-xs text-slate-500" data-testid="registration-closed-note">{t("Cuentas nuevas: pide acceso al administrador.")}</span>}
                {cfg.passwordRecovery && <button type="button" className="text-slate-500 hover:underline" onClick={() => setMode("forgot")} data-testid="switch-forgot">{t("¿Olvidaste tu contraseña?")}</button>}
              </>
            ) : (
              <button type="button" className="text-[var(--mc-chestnut)] hover:underline" onClick={() => setMode("login")} data-testid="switch-login">{t("Ya tengo cuenta")}</button>
            )}
          </div>
          {mode === "login" && cfg.loaded && !cfg.passwordRecovery && (
            <p className="text-xs text-slate-500" data-testid="recovery-disabled-note">{t("Recuperación de contraseña desactivada temporalmente. Si no puedes entrar, contacta con el administrador de ModelCut.")}</p>
          )}
        </form>
      </div>
    </div>
  );
}
