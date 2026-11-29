---
inclusion: always
---

# ModelCut — Seguridad y privacidad

> Adaptado de `Kiro/.kiro/steering/seguridad-y-privacidad.md` a ModelCut Emergent, 2026-11-19. Reglas sin excepciones para cualquier código o acción que toque credenciales, autenticación, cotizaciones, portal, archivos o datos personales.

## Credenciales y secretos

- Los secretos viven solo en `backend/.env` y `frontend/.env`, ignorados por Git. Nunca en el repositorio, en logs, en respuestas de API ni en el chat.
- **Nunca leer, imprimir, buscar con grep ni copiar el contenido de un `.env`.** Para comprobar una variable, usar un script que informe solo si existe, su longitud o su formato, nunca su valor. Los `.env.example` sí se pueden leer.
- No pasar a subagentes tareas que impliquen leer `.env`.
- Los commits incluyen archivos concretos (`git add -- <archivos>`), nunca `git add -A`. Antes de confirmar, comprobar que no contienen valores de `.env`.

## Autenticación (estado real)

- Contraseñas con hash (`core/security.py`). JWT en cookies `httponly`; `COOKIE_SECURE` y `SameSite=None` en producción. Bloqueo por intentos fallidos.
- Pendiente conocido: `routes/auth.py` escribe el token de recuperación en el log porque no hay proveedor de correo. No copiar ese patrón y no dar por resuelta la recuperación.
- Google login depende de Emergent (`auth.emergentagent.com`): dependencia a retirar con autorización.

## Separación de datos

- Toda consulta filtra por `company_id` del usuario autenticado. Los permisos se comprueban en el backend (`require_member`, rol `admin`).
- El portal (`/portal/{token}`) usa tokens `secrets.token_urlsafe(24)`, revocables; una revisión nueva revoca el enlace anterior. Nunca expone costes, márgenes, IP ni navegador del cliente.
- Ante la duda de si un dato es privado o público, tratarlo como privado.

## Archivos

- Validar tipo (lista blanca) y tamaño al subir. Hoy se guardan en base64 en MongoDB (desviación conocida). No servirlos por URL pública directa.

## Entradas

- Validar en el servidor. Errores comprensibles, sin detalles internos.

## Herramientas de terceros en el frontend

- PostHog y `emergent-main.js` se retiraron de `public/index.html`. No reintroducir analítica ni scripts externos sin autorización.

## Responsabilidad

Cualquier cambio en autenticación, autorización, sesiones o acceso a datos y archivos requiere autorización explícita del fundador que dirige el desarrollo.
