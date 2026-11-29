import { useEffect, useRef } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../lib/auth";
import { t } from "../lib/i18n";

export default function AuthCallback() {
  const done = useRef(false);
  const nav = useNavigate();
  const loc = useLocation();
  const { reload } = useAuth();
  useEffect(() => {
    if (done.current) return;
    done.current = true;
    const sid = new URLSearchParams(loc.hash.slice(1)).get("session_id");
    api.post("/auth/google/session", { session_id: sid })
      .then(async () => { await reload(); nav("/", { replace: true }); })
      .catch((e) => { toast.error(errMsg(e)); nav("/login", { replace: true }); }); // DEV-029a: Google desactivado → mensaje y vuelta al acceso con correo
  }, [loc.hash, nav, reload]);
  return <div className="flex h-screen items-center justify-center text-sm text-slate-500" data-testid="auth-callback">{t("Conectando con Google…")}</div>;
}
