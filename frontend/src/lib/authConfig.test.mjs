// DEV-029a: Google y recuperación de contraseña desactivados temporalmente; correo y contraseña siguen activos (ES/EN).
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { AUTH_CONFIG_OFF, parseAuthConfig } from "./authConfigCore.js";
import { EN } from "./i18n/en.js";
import { SERVER_EN } from "./i18n/server.en.js";

const read = (rel) => readFileSync(new URL(rel, import.meta.url), "utf8");

test("el servidor decide: sin respuesta o con valores que no son true, todo queda desactivado", () => {
  assert.deepEqual(AUTH_CONFIG_OFF, { googleLogin: false, passwordRecovery: false, registration: false, loaded: false });
  assert.deepEqual(parseAuthConfig({ google_login: false, password_recovery: false }), { googleLogin: false, passwordRecovery: false, registration: false, loaded: true });
  assert.deepEqual(parseAuthConfig({ google_login: true, password_recovery: true, registration: true }), { googleLogin: true, passwordRecovery: true, registration: true, loaded: true });
  for (const bad of [undefined, null, {}, { google_login: "true" }, { google_login: 1, password_recovery: "yes", registration: "true" }, "x", []]) {
    const c = parseAuthConfig(bad);
    assert.equal(c.googleLogin, false, JSON.stringify(bad));
    assert.equal(c.passwordRecovery, false, JSON.stringify(bad));
    assert.equal(c.registration, false, JSON.stringify(bad));
  }
});

test("DEV-029b: con el registro cerrado no se ofrece «Crear cuenta» (ES/EN)", () => {
  const login = read("../pages/Login.jsx");
  assert.match(login, /\{cfg\.registration \? <button[\s\S]*?data-testid="switch-register"/);
  assert.match(login, /data-testid="registration-closed-note"/);
  assert.ok(EN["Cuentas nuevas: pide acceso al administrador."]);
  for (const k of ["El registro de cuentas nuevas está cerrado. Pide acceso al administrador de ModelCut.", "La solicitud es demasiado grande.",
    "Formato no permitido. Sube una imagen PNG, JPG, WebP o GIF, o un PDF.", "El logotipo debe ser una imagen PNG, JPG, WebP o GIF.",
    "Alcanzaste el espacio de almacenamiento de tu plan. Elimina archivos que no uses o cambia de plan."]) assert.ok(SERVER_EN.exact[k], k);
});

test("pantalla de acceso: el botón de Google y el enlace de recuperación dependen de la configuración del servidor", () => {
  const login = read("../pages/Login.jsx");
  assert.match(login, /useAuthConfig\(\)/);
  assert.match(login, /mode !== "forgot" && cfg\.googleLogin &&/); // sin Google activo no se muestra el botón ni el separador
  assert.match(login, /cfg\.passwordRecovery && <button[\s\S]*?data-testid="switch-forgot"/); // sin recuperación activa no hay enlace
  assert.match(login, /data-testid="recovery-disabled-note"/);
  assert.match(login, /const google = \(\) =>/); // la integración se conserva
  assert.match(login, /auth-submit-btn/); // el acceso con correo y contraseña sigue
  const reset = read("../pages/AuthTokens.jsx");
  assert.match(reset, /cfg\.loaded && !cfg\.passwordRecovery/);
  assert.match(reset, /recovery-disabled-back/);
  const cb = read("../pages/AuthCallback.jsx");
  assert.match(cb, /toast\.error\(errMsg\(e\)\)/); // si Google está desactivado se explica y se vuelve al acceso con correo
});

test("la configuración se pide sin sesión y no se confía en ningún valor local", () => {
  const src = read("./authConfig.js");
  assert.match(src, /api\.get\("\/auth\/config"\)/);
  assert.doesNotMatch(src, /process\.env|localStorage|sessionStorage/); // no depende de variables ni de datos del navegador
  assert.match(src, /\.catch\(\(\) => \{ cached = \{ \.\.\.AUTH_CONFIG_OFF, loaded: true \}; \}\)/); // un error deja todo desactivado
  assert.match(src, /useState\(cached \|\| AUTH_CONFIG_OFF\)/); // hasta que responde, todo desactivado
});

test("mensajes nuevos en español e inglés", () => {
  for (const k of ["Recuperación de contraseña desactivada temporalmente. Si no puedes entrar, contacta con el administrador de ModelCut.", "Volver a iniciar sesión"]) assert.ok(EN[k], k);
  for (const k of [
    "La recuperación de contraseña está desactivada temporalmente. Contacta con el administrador de ModelCut para recuperar tu acceso.",
    "El envío de correos está desactivado temporalmente.",
    "El acceso con Google está desactivado temporalmente. Entra con tu correo y contraseña.",
    "Sesión revocada. Inicia sesión de nuevo.",
    "Solicitud bloqueada por seguridad: el origen no está permitido.",
    "Ya existe una cuenta con este correo. Inicia sesión.",
  ]) assert.ok(SERVER_EN.exact[k], k);
  assert.equal(SERVER_EN.exact["Ya existe una cuenta con este correo. Inicia sesión o usa Google."], undefined); // ya no se ofrece Google
});
