# How ModelCut was built with Kiro

The [`.kiro/`](../.kiro) folder contains the material Kiro used to build ModelCut. Specs, steering and hooks are written in
Spanish, the team's working language.

## Specs (`.kiro/specs/`)

Each feature was developed from a spec (requirements → design → tasks), with results recorded per phase:

| Spec | Topic |
|---|---|
| `integracion-motor-parametrico` | Audit and integration of the deterministic parametric engine: calculation profiles, back panels, edge banding, whole-millimetre layout, front gaps, hardware, parity tests against a reference engine |
| `preconcurso` | Pre-contest backlog and results (alignment, prices, quote integrity, portal) |
| `cotas-y-cajones-3d`, `cotas-y-colisiones-3d` | 3D dimensions, drawers and collision zones |
| `seleccion-piezas-3d`, `tarjeta-contextual-3d`, `vista-explotada-3d` | 3D part selection, contextual card and exploded view |

## Steering (`.kiro/steering/`)

Rules Kiro applied in every interaction:

- `producto.md`: what ModelCut is, users, MVP scope (cut centres), main flow.
- `arquitectura.md`: real stack, principles (deterministic engine as the single source of measurements, immutable quotes,
  private vs public data) and known deviations.
- `ia-y-fabricacion.md`: "AI suggests, the engine calculates"; what AI must never do.
- `estandares-de-desarrollo.md`: small verifiable tasks, tests, i18n rules.
- `seguridad-y-privacidad.md`: secrets, authentication, data isolation, files.

The internal decision log is not published.

## Hooks (`.kiro/hooks-propuestos/`)

Proposed agent hooks and their scripts (with tests):

- `guardia-seguridad.json` → `scripts/guard.py`: a `PreToolUse` guard that blocks the agent from reading credential files,
  broad searches, publishing, installing packages and destructive Git commands, and protects itself from being disabled.
- `pruebas-backend.json` / `pruebas-frontend.json`: run the backend (no server) and frontend tests when engine or library
  files are saved.
- `recordatorio-motor.json`: reminder of the engine rules before editing it.
- `observador-temporal.json`: temporary observer that records only tool names and field types (never values).

## Workflow highlights

- Every change was authorised explicitly, with a restore point and tests before each commit.
- The engine is protected by exact-value tests and a golden snapshot (`backend/tests/fixtures/golden_engine.json`);
  the snapshot is only regenerated with an authorised change and a reviewed diff.
- A detector (`frontend/src/lib/i18nCoverage.test.mjs`) fails if any untranslated UI text appears.
