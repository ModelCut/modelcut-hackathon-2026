import axios from "axios";
import { t, tServer } from "./i18n";
import { resolveApiBase } from "./apiBase";

// DEV-030: `/api` del mismo origen (REACT_APP_BACKEND_URL vacío) o la URL del backend; ver lib/apiBase.js.
export const API = resolveApiBase(process.env.REACT_APP_BACKEND_URL, typeof window !== "undefined" ? window.location.hostname : "");
export const api = axios.create({ baseURL: API, withCredentials: true });

let refreshing = null;
api.interceptors.response.use(
  (r) => r,
  async (err) => {
    const cfg = err.config || {};
    const url = cfg.url || "";
    if (err.response?.status === 401 && !cfg._retry && !url.includes("/auth/login") && !url.includes("/auth/refresh")) {
      cfg._retry = true;
      refreshing = refreshing || api.post("/auth/refresh").finally(() => { refreshing = null; });
      try {
        await refreshing;
        return api(cfg);
      } catch (e) {
        window.dispatchEvent(new Event("mc:logout"));
      }
    }
    return Promise.reject(err);
  }
);

/** Mensaje de error para el usuario. DEV-028: los mensajes conocidos del servidor se traducen; los demás, tal cual. */
export function errMsg(e) {
  const d = e?.response?.data?.detail;
  if (!e?.response) return t("Sin conexión con el servidor. Tu trabajo se conserva en este dispositivo.");
  if (d == null) return t("Algo salió mal. Intenta de nuevo.");
  if (typeof d === "string") return tServer(d);
  if (Array.isArray(d)) return d.map((x) => x?.msg || JSON.stringify(x)).join(" ");
  return tServer(d.msg) || String(d);
}
