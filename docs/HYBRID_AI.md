# Hybrid AI architecture

ModelCut uses three AI providers for the same browser tasks, in this order:

```
user click
   │
   ▼
Firebase AI Logic · InferenceMode.PREFER_ON_DEVICE
   ├── Gemini Nano available ──► Gemini Nano (on device) ──ok──► validate ──► show (badge: Local AI)
   │                                   │ fails / > 45 s
   │                                   ▼
   │                         retry once: ONLY_IN_CLOUD ──ok──► validate ──► show (badge: Cloud AI · Firebase)
   │                                   │ fails / > 25 s
   └── not available ──► Gemini in the Firebase cloud ──ok──► validate ──► show (badge: Cloud AI · Firebase)
                                       │ fails
                                       ▼
                         ModelCut backend (/api/ai/*) ──► validate ──► show (badge: Cloud AI · server)
```

Nothing is applied to the design until the carpenter presses **Apply**.

## Files

| File | Role |
|---|---|
| `frontend/src/lib/hybridAI.js` | Firebase initialisation, App Check, models per task, provider chain, status for the badge |
| `frontend/src/lib/aiSchemas.js` | Response schemas (Firebase `Schema`) and their conversion to standard JSON Schema for Gemini Nano's `responseConstraint` |
| `frontend/src/lib/aiPrompts.js` | Instructions per task, same in Spanish and English except the answer-language sentence |
| `frontend/src/lib/aiRequest.js` | Time limits (45 s first attempt, 25 s cloud retry), retry rule, single-request gate |
| `frontend/src/lib/aiDiagnostics.js` | Minimal console trace in production: task, provider, duration, result, fallback reason (sanitised) |
| `frontend/src/lib/measureParse.js` | Unit conversion without AI and reconciliation of dictated measurements |
| `frontend/src/components/AiSourceBadge.jsx` | Real provider of the last answer (`inferenceSource`), Gemini Nano availability, Firebase configuration |
| `backend/routes/ai.py` | Server AI endpoints, plan quota for the hybrid path (`/ai/hybrid-quota`), metrics without content (`/ai/hybrid-log`) |
| `backend/ai/service.py` | Server Gemini (`google-genai`) with configurable models and fallback |

## Where each feature runs

- Hybrid (browser first): space dictation in the editor's **Space** panel, photo upload in the **Space** panel (JPEG/PNG),
  client needs in **New quote**.
- Server only: "Start from scratch with AI" proposals and refinement, design review, assistant, quote text.

## Guarantees

- Structured output only; every answer goes through `validate()` (numbers 1–19 999 mm, allowed templates, typed obstacles).
- A number without a unit is never applied automatically; unit errors are corrected with a visible notice.
- The photo task never estimates numeric measurements.
- A late answer from a timed-out attempt is discarded; only the latest request can update the panel.
- The plan's monthly AI quota also applies to the hybrid path.
- Diagnostics never include prompts, answers, images, client data, keys or tokens.

## Configuration (frontend build time)

`REACT_APP_FIREBASE_API_KEY`, `REACT_APP_FIREBASE_AUTH_DOMAIN`, `REACT_APP_FIREBASE_PROJECT_ID`,
`REACT_APP_FIREBASE_STORAGE_BUCKET`, `REACT_APP_FIREBASE_MESSAGING_SENDER_ID`, `REACT_APP_FIREBASE_APP_ID`,
`REACT_APP_FIREBASE_CLOUD_MODEL`, `REACT_APP_RECAPTCHA_ENTERPRISE_SITE_KEY`, `REACT_APP_APPCHECK_DEBUG=false`.
Without them, the hybrid path is disabled and the server answers.

## How to check which provider answered

- Header badge and its tooltip.
- Browser console: `[ModelCut IA] respuesta {proveedor, ms, resultado}` and `[ModelCut IA] fallo {resultado, respaldo, motivo}`.
- Network: `POST /api/ai/hybrid-log` with `source` = `on_device`, `in_cloud`, `firebase_error` or `firebase_timeout`.

## Verification status

- Gemini Nano in production: checked manually (green *Local AI* badge).
- Server fallback in production: checked manually.
- Firebase cloud: implemented and exercised in development; **not yet verified in production**.
