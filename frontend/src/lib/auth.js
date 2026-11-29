import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "./api";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [state, setState] = useState(null); // null=checking, false=anon, object=session

  const load = useCallback(async () => {
    try {
      const { data } = await api.get("/auth/me");
      setState(data);
      return data;
    } catch (e) {
      setState(false);
      return false;
    }
  }, []);

  useEffect(() => {
    if (window.location.hash?.includes("session_id=")) {
      setState(false);
    } else {
      load();
    }
    const out = () => setState(false);
    window.addEventListener("mc:logout", out);
    return () => window.removeEventListener("mc:logout", out);
  }, [load]);

  const logout = async () => {
    await api.post("/auth/logout").catch(() => {});
    setState(false);
  };

  return <AuthCtx.Provider value={{ session: state, reload: load, logout, setSession: setState }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);
