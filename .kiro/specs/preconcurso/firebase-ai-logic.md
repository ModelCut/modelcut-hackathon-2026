# Activar Firebase AI Logic (acción manual del propietario)

ModelCut ya incluye la integración (`frontend/src/lib/hybridAI.js`): Gemini Nano en el navegador cuando está
disponible, Gemini en la nube de Firebase como respaldo y, si Firebase falla, el servidor de ModelCut.
Hoy no se activa porque faltan valores en `frontend/.env` (están vacíos: `REACT_APP_FIREBASE_API_KEY`,
`REACT_APP_FIREBASE_APP_ID`, `REACT_APP_FIREBASE_MESSAGING_SENDER_ID`, `REACT_APP_FIREBASE_MEASUREMENT_ID`,
`REACT_APP_RECAPTCHA_ENTERPRISE_SITE_KEY`). El código exige clave de API, id de la app, modelo en la nube y
(modo depuración o clave de reCAPTCHA).

Fuente: [Firebase AI Logic — hybrid web get started](https://firebase.google.com/docs/ai-logic/hybrid/web/get-started)
(contenido resumido). Desde el 2 de noviembre de 2026 Firebase exige App Check para usar Firebase AI Logic.

## Pasos en la consola de Firebase (los hace usted)
1. Abra el proyecto de Firebase cuyo `projectId` ya está en `REACT_APP_FIREBASE_PROJECT_ID`.
2. **Configuración del proyecto → Tus apps**: si no hay una app web, regístrela. Copie de su configuración
   `apiKey`, `appId`, `messagingSenderId` y `measurementId` a `frontend/.env`:
   `REACT_APP_FIREBASE_API_KEY`, `REACT_APP_FIREBASE_APP_ID`, `REACT_APP_FIREBASE_MESSAGING_SENDER_ID`,
   `REACT_APP_FIREBASE_MEASUREMENT_ID`. (La clave de API web de Firebase no es secreta como una clave de Gemini,
   pero igual no la pegue en el chat.)
3. **Servicios de IA → AI Logic → Comenzar**: elija **Gemini Developer API**. El asistente activa las API necesarias
   y aplica App Check a AI Logic.
4. **Seguridad → App Check → Apps**: registre la app web con **reCAPTCHA Enterprise** (para producción) y copie la
   clave del sitio a `REACT_APP_RECAPTCHA_ENTERPRISE_SITE_KEY`. Según la documentación, **no** agregue `localhost`
   a los dominios permitidos de reCAPTCHA; en local se usa el token de depuración (paso 6).
5. Compruebe en **App Check → API** que «Firebase AI Logic» figura como **aplicado** (enforced).
6. Token de depuración local:
   - `REACT_APP_APPCHECK_DEBUG=true` ya está en `frontend/.env` (solo para local; en una compilación de producción
     debe ser `false`).
   - Reinicie el frontend (`stop-local.ps1` y `start-local.ps1`), abra http://localhost:3000, inicie sesión y use
     una función de IA (p. ej. «Nueva cotización → interpretar»).
   - En la consola del navegador (F12) aparecerá `AppCheck debug token: "…"`. Regístrelo en
     **App Check → Apps → (menú de la app) → Administrar tokens de depuración**. No lo comparta ni lo suba al repositorio.
7. Modelo en la nube: `REACT_APP_FIREBASE_CLOUD_MODEL` ya tiene un valor. Compruebe que ese modelo existe en la lista
   de modelos de la Gemini Developer API (los identificadores cambian; el modelo por defecto del SDK se puede usar).

## Gemini Nano en el navegador (opcional, para la demostración)
- Chrome de escritorio 139 o posterior.
- Active `chrome://flags/#prompt-api-for-gemini-nano-multimodal-input` y reinicie Chrome.
- En la consola: `await LanguageModel.availability()` debe dar `available`, `downloadable` o `downloading`;
  con `downloadable`, `await LanguageModel.create()` descarga el modelo (varios minutos).
- La insignia de IA de ModelCut muestra el origen real de cada respuesta: «IA local», «IA en la nube · Firebase»
  o «· servidor».

## Cómo lo comprobaremos (cuando usted termine estos pasos)
1. Origen «IA en la nube · Firebase» con Chrome sin Nano.
2. Origen «IA local» con Nano disponible.
3. Respaldo: con Firebase fallando (p. ej. token de depuración no registrado → 403) la respuesta llega «· servidor».
4. Sin conexión y sin Nano: mensaje «IA no disponible sin conexión… Continúa manualmente.».
Ninguna de estas comprobaciones se ha hecho todavía: faltan las credenciales.
