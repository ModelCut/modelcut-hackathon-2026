import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import { Toaster } from "./components/ui/sonner";
import { AuthProvider, useAuth } from "./lib/auth";
import { useLang } from "./lib/useLang";
import { AppShell } from "./components/AppShell";
import Login from "./pages/Login";
import AuthCallback from "./pages/AuthCallback";
import { ResetPassword, VerifyEmail } from "./pages/AuthTokens";
import Onboarding from "./pages/Onboarding";
import Home from "./pages/Home";
import Clients from "./pages/Clients";
import ClientDetail from "./pages/ClientDetail";
import NewQuote from "./pages/NewQuote";
import Works from "./pages/Works";
import Editor from "./pages/Editor";
import QuoteView from "./pages/QuoteView";
import Portal from "./pages/Portal";
import AiStart from "./pages/AiStart";
import Catalog from "./pages/Catalog";
import Profile from "./pages/Profile";
import Admin from "./pages/Admin";

const Loading = () => (
  <div className="flex h-screen items-center justify-center" data-testid="app-loading">
    <img src="/brand/icon-192.png" alt="" className="h-12 w-12 animate-pulse" />
  </div>
);

function Protected({ children, admin }) {
  const { session } = useAuth();
  const loc = useLocation();
  if (session === null) return <Loading />;
  if (!session) return <Navigate to="/login" state={{ from: loc.pathname }} replace />;
  if (admin && session.user.role !== "admin") return <Navigate to="/" replace />;
  if (!session.user.onboarded && loc.pathname !== "/bienvenida") return <Navigate to="/bienvenida" replace />;
  return <AppShell>{children}</AppShell>;
}

function Router() {
  const location = useLocation();
  if (location.hash?.includes("session_id=")) return <AuthCallback />;
  const P = (el, admin) => <Protected admin={admin}>{el}</Protected>;
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/restablecer" element={<ResetPassword />} />
      <Route path="/verificar" element={<VerifyEmail />} />
      <Route path="/p/:token" element={<Portal />} />
      <Route path="/bienvenida" element={P(<Onboarding />)} />
      <Route path="/" element={P(<Home />)} />
      <Route path="/clientes" element={P(<Clients />)} />
      <Route path="/clientes/:id" element={P(<ClientDetail />)} />
      <Route path="/cotizar" element={P(<NewQuote />)} />
      <Route path="/trabajos" element={P(<Works />)} />
      <Route path="/proyecto/:id" element={P(<Editor />)} />
      <Route path="/cotizacion/:id" element={P(<QuoteView />)} />
      <Route path="/ia" element={P(<AiStart />)} />
      <Route path="/catalogo" element={P(<Catalog />)} />
      <Route path="/perfil" element={P(<Profile />)} />
      <Route path="/admin" element={P(<Admin />, true)} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  useLang(); // DEV-028: al cambiar de idioma se vuelve a dibujar toda la aplicación (sin perder el estado)
  return (
    <AuthProvider>
      <BrowserRouter>
        <Router />
      </BrowserRouter>
      <Toaster position="top-center" richColors />
    </AuthProvider>
  );
}
