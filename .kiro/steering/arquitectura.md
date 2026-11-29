---
inclusion: always
---

# ModelCut — Arquitectura

> Adaptado de `Kiro/.kiro/steering/arquitectura.md`. Los principios se mantienen; la tecnología es la real de ModelCut Emergent (2026-11-19). Donde el código actual no cumple un principio, se indica como desviación conocida: no corregirla sin autorización.

## Stack real

| Capa | Tecnología | Dónde |
|---|---|---|
| Frontend | React (Create React App + CRACO, JavaScript), Tailwind, shadcn/ui, three.js con react-three-fiber y drei | `frontend/` |
| Backend | FastAPI (Python), Motor (MongoDB asíncrono) | `backend/server.py`, `backend/routes/` |
| Base de datos | MongoDB; aislamiento por empresa con `company_id` | `backend/core/db.py` |
| Autenticación | JWT en cookies `access_token` y `refresh_token` (`core/security.py`); email y contraseña; Google vía Emergent (dependencia a retirar) | `routes/auth.py` |
| IA en el navegador | Firebase AI Logic, `InferenceMode.PREFER_ON_DEVICE`: Gemini Nano en Chrome, Gemini en la nube de Firebase como respaldo; App Check con reCAPTCHA Enterprise | `frontend/src/lib/hybridAI.js`, `aiSchemas.js`, `aiDiagnostics.js` |
| IA en el servidor | Gemini directo (`google-genai`) con modelos y respaldo configurables por `.env` | `backend/ai/service.py`, `routes/ai.py` |
| PDF | reportlab | `backend/pdf/quote_pdf.py` |

## Principios

- **Modularidad:** 3D, despiece, IA, cotización y exportación son módulos separados (`engine/`, `ai/`, `pdf/`, `routes/`; en el frontend `components/`, `lib/`, `pages/editor/`).
- **Motor determinista como única fuente de medidas:** `engine/parametric.py` (piezas), `project_calc.py` (proyecto, cantos, herrajes, costes), `optimizer.py` (corte). El 2D y el 3D dibujan la geometría que devuelve el backend (`compute`); no recalculan medidas.
- **Versiones inmutables:** una cotización compartida no se modifica (`PUT /quotes/{id}` devuelve 409 si no es borrador); los cambios crean una revisión (`/revise`). El proyecto guarda instantáneas (`versions`, últimas 50) con bloqueo optimista por `base_version`.
- **Datos privados frente a públicos:** el portal (`/portal/{token}`) nunca expone costes internos, márgenes ni precios de compra. La separación está en la API, no solo en la interfaz.
- **Multipaís:** país, moneda, IVA y métodos de pago están en el modelo (`countries`, `companies`).
- **Motor versionado:** `v1` es el predeterminado. `v2` (medidas exactas) solo se activa con `MODELCUT_ENGINE_V2=1` y `engine_version="v2"` en el proyecto o la empresa.

## Desviaciones conocidas (no corregir sin autorización)

- El documento del proyecto guarda también datos comerciales (`pricing`, `commercial`), separados por campo.
- i18n (DEV-028, completa desde el 2026-11-27): `lib/i18n.js` con español e inglés; los textos se traducen al mostrarlos (el texto español es la clave) y los del servidor y del motor se traducen en el frontend, sin cambiar el backend. Desde 28d no quedan textos fijos (detector `lib/i18n/coverage.mjs` en 0). Los documentos del backend (PDF y CSV) traducen sus textos con `backend/doc_i18n.py`, igual que el frontend.
- Aptitud para fabricar y órdenes (DEV-028d): `backend/fabrication.py` lee el resultado del motor (sin cambiarlo) y da los motivos concretos y la huella técnica del diseño; la orden guarda una copia inmutable del diseño y de su despiece.
- Archivos (fotos, logo) en base64 dentro de MongoDB, no en almacenamiento privado con URLs firmadas.
- MongoDB no tiene migraciones versionadas. Todo cambio de forma de los documentos debe ser compatible con los datos existentes o llevar un script de migración aprobado.

## Restricciones

- No duplicar en el frontend fórmulas del motor.
- No acoplar módulos directamente; usar la API y los contratos existentes (`compute`, `snapshot`).
- No depender solo del frontend para proteger datos privados.
- No introducir infraestructura nueva antes de que sea necesaria.
- Ningún cambio de arquitectura, tecnología, modelo de datos, controles de acceso o versionado sin autorización explícita del fundador que dirige el desarrollo.
