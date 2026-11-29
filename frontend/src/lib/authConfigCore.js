// DEV-029a/b: accesos activos según el backend (GET /auth/config). Parte pura, sin dependencias: se prueba con node --test.
// Sin respuesta o con cualquier valor que no sea exactamente `true`, todo queda desactivado: nunca se ofrece un acceso que
// el servidor no confirmó (Google, recuperación de contraseña ni registro de cuentas nuevas).
export const AUTH_CONFIG_OFF = { googleLogin: false, passwordRecovery: false, registration: false, loaded: false };

export const parseAuthConfig = (d) => ({ googleLogin: d?.google_login === true, passwordRecovery: d?.password_recovery === true,
  registration: d?.registration === true, loaded: true });
