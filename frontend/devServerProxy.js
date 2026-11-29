// Servidor de desarrollo (DEV-030): reenvía `/api` al backend local y limita los hosts aceptados.
// Parte pura (CommonJS) usada por craco.config.js y probada en src/lib/devProxy.test.mjs.
//
// - Con Tailscale Serve el proxy lo hace Tailscale (`/api` → :8001 y `/` → :3000) y este reenvío no interviene. Sirve para
//   usar rutas relativas también en http://localhost:3000, sin Tailscale.
// - El destino solo puede ser la propia máquina (loopback): este proxy nunca reenvía a otra red.
// - changeOrigin queda desactivado a propósito: el backend recibe el mismo `Host` que el navegador, que es lo que compara la
//   protección CSRF (backend/core/csrf.py) con el origen de la petición.

const DEFAULT_TARGET = "http://127.0.0.1:8001";
const LOOPBACK = ["localhost", "127.0.0.1", "[::1]", "::1"];

function loopbackTarget(value) {
  try {
    const u = new URL(String(value || "").trim());
    if (!/^https?:$/.test(u.protocol) || !LOOPBACK.includes(u.hostname.toLowerCase())) return null;
    return `${u.protocol}//${u.host}`;
  } catch (e) {
    return null;
  }
}

/** Valores que craco debe poner en devServer: { proxy, allowedHosts, warnings }. `current` es la configuración de CRA. */
function devServerOverrides(env = process.env, current = {}) {
  const warnings = [];
  let target = DEFAULT_TARGET;
  if (env.BACKEND_PROXY_TARGET) {
    const ok = loopbackTarget(env.BACKEND_PROXY_TARGET);
    if (ok) target = ok;
    else warnings.push("BACKEND_PROXY_TARGET debe ser una URL http(s) de esta máquina (localhost o 127.0.0.1): se usa " + DEFAULT_TARGET);
  }
  // Si ya hay un proxy configurado (package.json "proxy"), se respeta.
  const hasProxy = Array.isArray(current.proxy) ? current.proxy.length > 0 : Boolean(current.proxy);
  const proxy = hasProxy ? current.proxy : [{ context: ["/api"], target, changeOrigin: false, ws: false }];

  // IP y localhost siempre se aceptan; los nombres (MagicDNS de Tailscale: *.ts.net) se listan. «all» solo si se pide.
  const extra = String(env.DEV_ALLOWED_HOSTS || "").split(",").map((s) => s.trim()).filter(Boolean);
  const allowedHosts = extra.includes("all") ? "all" : ["localhost", ".localhost", ".ts.net", ...extra];
  // CRA escucha en 0.0.0.0 (toda la red local) si no se define HOST. Tailscale Serve solo reenvía a 127.0.0.1, así que el
  // servidor de desarrollo escucha solo ahí. Quien necesite la red local puede definir HOST=0.0.0.0.
  const host = env.HOST ? env.HOST : "127.0.0.1";
  return { proxy, allowedHosts, host, warnings };
}

module.exports = { DEFAULT_TARGET, devServerOverrides, loopbackTarget };
