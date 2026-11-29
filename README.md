# ModelCut

**From design to cut.** ModelCut is a web platform for independent carpenters: parametric furniture design by modules,
2D/3D views, cut list, edge banding, hardware, cutting optimization, costs, quotes with a private client portal, a small
CRM and manufacturing orders, assisted by **hybrid AI** (Gemini Nano in the browser, Firebase AI Logic in the cloud and a
server fallback).

- Live app: <https://app.modelcut.app> (accounts are by invitation; public sign-up is closed)
- Interface: Spanish (default) and English. Units: millimetres.
- Pilot market: Medellín, Colombia (COP, 19 % VAT).

> ModelCut is a working product under active development. Renders and 3D views are illustrative, not manufacturing drawings.

## The problem

Independent carpenters in Latin America usually design on paper, calculate cut lists by hand and quote in a spreadsheet or a
chat message. Mistakes in a measurement or a cut list cost material and time, and CAD tools are too complex and expensive for
a one-person workshop. ModelCut keeps the carpenter's real workflow (visit the client, measure, design, quote, manufacture)
and turns it into a guided, visual flow.

## What it does

Client → space (measurements, obstacles, photo, dictation) → 2D/3D design by modules → cut list and cutting plan → costs →
quote (PDF, private link, WhatsApp) → client portal (approve / request changes) → manufacturing order.

- **Deterministic engine** (`backend/engine/`): parts, edge banding, hardware, interference checks and a guillotine cutting
  optimizer. Same inputs, same outputs; covered by exact-value tests and a golden snapshot.
- **Cut-centre oriented MVP**: final part sizes in whole millimetres; decimal sizes are flagged and block the manufacturing
  order until the carpenter fixes them. ModelCut never changes a measurement on its own.
- **Never invents prices**: a missing or zero price is shown as a warning and the quote requires explicit confirmation.

## Hybrid AI: Gemini Nano + Firebase AI Logic

**AI suggests, the engine calculates.** AI never computes parts, thicknesses, clearances, hardware or prices, and nothing an
AI proposes is applied until the carpenter presses **Apply**.

| Task | Where it runs |
|---|---|
| Space dictation → structured measurements (`space`) | Hybrid: Gemini Nano → Firebase AI Logic (cloud) → server |
| Client needs → recommended modules (`interpret`) | Hybrid |
| Basic photo analysis, JPEG/PNG, no numeric measurements (`photo`) | Hybrid |
| Design proposals, refinement, design review, quote text | Server (Gemini via `google-genai`) |

How the hybrid path works (`frontend/src/lib/hybridAI.js`):

1. Firebase AI Logic with `InferenceMode.PREFER_ON_DEVICE`: Chrome's built-in **Gemini Nano** when available, with a JSON
   Schema `responseConstraint` so the on-device model returns structured output.
2. If Gemini Nano is available but fails or exceeds the time limit, the request is retried **once in the Firebase cloud**
   (`ONLY_IN_CLOUD`, same model and schema). The SDK does not do this by itself with `PREFER_ON_DEVICE`.
3. If Firebase fails, the ModelCut backend answers.
4. Every response is validated (`validate()`, schemas in `aiSchemas.js`) and dictated measurements are reconciled against the
   units written in the text without AI (`measureParse.js`).
5. The header badge (`components/AiSourceBadge.jsx`) shows the **real** source of the last answer (`inferenceSource`):
   *Local AI* (Gemini Nano), *Cloud AI · Firebase* or *Cloud AI · server*.
6. Firebase is protected by **App Check with reCAPTCHA Enterprise**; debug mode is only honoured on `localhost`.

Verification status in production: the Gemini Nano path (green *Local AI* badge) and the server fallback have been checked
manually. The Firebase cloud path is implemented and was exercised in development, but **has not been verified in
production yet**. Details: [docs/HYBRID_AI.md](docs/HYBRID_AI.md).

## Built with Kiro

ModelCut was developed with [Kiro](https://kiro.dev): specs for each feature, steering files with the product,
architecture, security and AI rules, and agent hooks (a `PreToolUse` security guard and test runners on save).
See [docs/KIRO.md](docs/KIRO.md) and the [`.kiro/`](.kiro) folder.

## Architecture

| Layer | Technology |
|---|---|
| Frontend | React (Create React App + CRACO), Tailwind, shadcn/ui, three.js / react-three-fiber |
| Backend | FastAPI, Motor (MongoDB async) |
| Database | MongoDB; per-company isolation with `company_id` |
| Browser AI | Firebase AI Logic (Gemini Nano on-device, Gemini in the cloud), App Check + reCAPTCHA Enterprise |
| Server AI | Gemini via `google-genai` |
| PDF | reportlab |
| Hosting | Firebase Hosting (web), Cloud Run (API), MongoDB Atlas |

## Security

HTTP-only session cookies, CSRF origin checks, per-IP rate limiting, security headers, strict input types, upload type
sniffing, revocable sessions, no secrets in the repository. See [SECURITY.md](SECURITY.md).

## Getting started

Requirements: Python 3.12+ (3.14 used in development), Node 20 + Yarn 1, MongoDB 6+.

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env          # fill in MONGO_URL, DB_NAME, JWT_SECRET (>= 32 chars), ADMIN_EMAIL, ADMIN_PASSWORD
uvicorn server:app --host 127.0.0.1 --port 8001 --reload

# Frontend
cd frontend
yarn install
cp .env.example .env          # leave REACT_APP_BACKEND_URL empty to use /api on the same origin
yarn start
```

Firebase AI Logic is optional: without the `REACT_APP_FIREBASE_*` variables the app uses the server for AI. To try Gemini
Nano, use desktop Chrome 139+ with `chrome://flags/#prompt-api-for-gemini-nano-multimodal-input` enabled; in the console,
`await LanguageModel.availability()` should return `available` or `downloadable`.

## Tests

```bash
cd backend && python -m pytest -q -n 0 tests --ignore=tests/test_ai_endpoints.py --ignore=tests/test_hybrid_ai.py --ignore=tests/test_modelcut_api.py
cd frontend && node --test src/lib/*.test.mjs
```

The three ignored backend files need a running server. `test_kiro_parity.py` compares the engine with reference cases from
an earlier prototype; known differences are marked `xfail` (strict).

## Deployment

Overview: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Known limitations

- E-mail delivery is not configured: e-mail verification and password recovery are disabled.
- Files are stored in MongoDB (base64, 4 MB max); object storage is planned.
- The rate limiter is in memory (one instance).
- Workshop mode (the carpenter applies edge banding) exists but is not validated yet.
- Legacy connectors for the Emergent platform remain in the backend (Google sign-in and an optional LLM connector); both are
  disabled by default and not installed in production.

## License and trademark

The source code is licensed under the **GNU Affero General Public License v3.0** ([LICENSE](LICENSE)).
The name **ModelCut** and its logos are not licensed under the AGPL; see [TRADEMARKS.md](TRADEMARKS.md).

Copyright (C) 2026 The ModelCut authors.
