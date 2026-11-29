import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Logo } from "../components/Logo";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { api, errMsg } from "../lib/api";
import { useAuthConfig } from "../lib/authConfig";
import { t } from "../lib/i18n";

const Frame = ({ children }) => <div className="mc-grain flex min-h-screen items-center justify-center p-6"><div className="w-full max-w-sm space-y-4"><Logo className="h-9" />{children}</div></div>;

export function ResetPassword() {
  const [p] = useSearchParams();
  const [pw, setPw] = useState("");
  const nav = useNavigate();
  const cfg = useAuthConfig();
  const submit = async (e) => {
    e.preventDefault();
    try {
      await api.post("/auth/reset-password", { token: p.get("token"), password: pw });
      toast.success(t("Contraseña actualizada"));
      nav("/login");
    } catch (e2) { toast.error(errMsg(e2)); }
  };
  if (cfg.loaded && !cfg.passwordRecovery) {
    return (
      <Frame>
        <div className="flex items-center justify-end"><LanguageSwitch scope="app" /></div>
        <p className="text-sm text-slate-600" data-testid="recovery-disabled-note">{t("Recuperación de contraseña desactivada temporalmente. Si no puedes entrar, contacta con el administrador de ModelCut.")}</p>
        <Button variant="outline" className="w-full rounded-full" onClick={() => nav("/login")} data-testid="recovery-disabled-back">{t("Volver a iniciar sesión")}</Button>
      </Frame>
    );
  }
  return (
    <Frame>
      <form onSubmit={submit} className="space-y-3">
        <div className="flex items-center justify-between gap-3"><h1 className="text-2xl font-bold">{t("Nueva contraseña")}</h1><LanguageSwitch scope="app" /></div>
        <Input data-testid="reset-password-input" type="password" aria-label={t("Nueva contraseña")} minLength={8} value={pw} onChange={(e) => setPw(e.target.value)} required className="h-11 bg-white" />
        <Button className="w-full rounded-full" data-testid="reset-submit-btn">{t("Guardar")}</Button>
      </form>
    </Frame>
  );
}

export function VerifyEmail() {
  const [p] = useSearchParams();
  // El error se guarda sin traducir para que siga el idioma elegido.
  const [state, setState] = useState(null);
  useEffect(() => {
    api.post("/auth/verify-email", { token: p.get("token") }).then(() => setState("ok")).catch((e) => setState(e));
  }, [p]);
  return <Frame><LanguageSwitch scope="app" /><p data-testid="verify-status">{state === null ? "…" : state === "ok" ? t("Correo verificado. Ya puedes cerrar esta pestaña.") : errMsg(state)}</p></Frame>;
}
