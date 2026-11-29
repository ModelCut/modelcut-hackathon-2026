// Base de la API (parte pura, sin dependencias: se prueba con node --test).
//
// REACT_APP_BACKEND_URL vacío (recomendado): la aplicación llama a rutas relativas `/api/...` del mismo origen. En local el
// servidor de desarrollo reenvía `/api` al backend (craco.config.js); con Tailscale Serve, `/` va al frontend y `/api` al
// backend, así que no hay CORS entre sitios y las cookies, la protección CSRF y los enlaces funcionan con cualquier host.
//
// Con una URL absoluta (p. ej. http://localhost:8001) todo sigue como antes. Si esa URL apunta a la propia máquina
// (localhost, 127.0.0.1…) y la página se abrió desde otro host (otro computador por Tailscale), se ignora y se usa el mismo
// origen: «localhost» desde otro equipo sería ese equipo, no el servidor.
const LOOPBACK = new Set(["localhost", "127.0.0.1", "0.0.0.0", "::1", "[::1]"]);

const hostOf = (url) => {
  try { return new URL(url).hostname.toLowerCase(); } catch (e) { return ""; }
};

export const isLoopbackHost = (host) => {
  const h = String(host || "").toLowerCase();
  return LOOPBACK.has(h) || h.endsWith(".localhost");
};

/** URL base del backend sin barra final; "" = mismo origen. */
export function resolveBackendBase(envUrl, pageHostname = "") {
  const base = String(envUrl ?? "").trim().replace(/\/+$/, "");
  if (!base || base === "undefined" || base === "null") return "";
  if (!/^https?:\/\//i.test(base)) return ""; // solo URLs absolutas http(s); cualquier otra cosa se trata como relativa
  if (pageHostname && isLoopbackHost(hostOf(base)) && !isLoopbackHost(pageHostname)) return "";
  return base;
}

/** DEV-029b: modo depuración de App Check solo si se pidió (exactamente "true") y la página es de esta máquina. */
export const appCheckDebugAllowed = (flag, pageHostname) => flag === "true" && isLoopbackHost(pageHostname);

/** Prefijo de la API: `/api` (mismo origen) o `<backend>/api`. */
export const resolveApiBase = (envUrl, pageHostname = "") => `${resolveBackendBase(envUrl, pageHostname)}/api`;
