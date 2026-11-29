import { useEffect, useState } from "react";
import { api } from "./api";
import { AUTH_CONFIG_OFF, parseAuthConfig } from "./authConfigCore";

// DEV-029a: accesos activos según el backend (GET /auth/config). Un solo origen de verdad: no hace falta recompilar para
// activarlos. Un error de red deja todo desactivado.
let cached = null;

export function useAuthConfig() {
  const [cfg, setCfg] = useState(cached || AUTH_CONFIG_OFF);
  useEffect(() => {
    if (cached) return undefined;
    let live = true;
    api.get("/auth/config")
      .then(({ data }) => { cached = parseAuthConfig(data); })
      .catch(() => { cached = { ...AUTH_CONFIG_OFF, loaded: true }; })
      .finally(() => { if (live) setCfg(cached); });
    return () => { live = false; };
  }, []);
  return cfg;
}
