# Fase previa a los concursos — resultados (2026-11-19)

Entorno: local (MongoDB `modelcut_testing`, backend :8001, frontend :3000). Nada publicado en producción.

## Cambios
| Bloque | Archivos |
|--------|----------|
| Portal sin datos internos | `backend/routes/quotes.py` (`_public_countertop`, `_public_response`) |
| Subtotal en 0 | `backend/engine/pricing.py` |
| Error claro de IA + Gemini directo + respaldo | `backend/ai/service.py`, `backend/routes/ai.py` (`/ai/status`, `tpl_text`) |
| Tipo de espacio cocina/cocinas | `backend/routes/projects.py` (`space_type_for`), `frontend/src/lib/spaceTypes.js`, `SpacePanel.jsx` |
| Precios por proyecto y ceros justificados | `backend/engine/pricing.py`, `project_calc.py` (1 línea), `quote_checks.py`, `frontend/src/lib/costLines.js`, `CostsPanel.jsx`, `priceCheck.js` |
| Visor compartido | `backend/engine/share_geometry.py`, `quotes.py` (`_geometry`), `frontend/src/components/SharedViewer.jsx`, `lib/portalViewer.js`, `Viewer3D.jsx` (prop `modulesSelectable`), `Portal.jsx` |
| Navegación entre etapas | `frontend/src/components/StageNav.jsx`, `Editor.jsx` (`goStage`, guardados en serie) |
| Módulos por espacio | `AddModule.jsx`, `NewQuote.jsx`, `routes/ai.py` |
| Alinear con vecinos | `frontend/src/lib/alignModules.js`, `ModulePanel.jsx` |
| Pruebas nuevas | `backend/tests/test_project_prices.py`, `test_portal_public.py`, `test_ai_service.py`; `frontend/src/lib/{costLines,portalViewer,alignModules}.test.mjs`; ajustes en `test_quote_commercial.py` y `priceCheck.test.mjs` |

Cambio de comportamiento deliberado (decisión 2): un servicio en 0 sin justificar pide confirmación. Afecta también
a las cotizaciones existentes al exportar o compartir (sin modificar sus datos).

## Pruebas
- Backend sin servidor: 586 pasan, 169 xfail (diferencias Kiro conocidas, sin cambios).
- Frontend `node --test`: 90/90.
- Verificación en vivo (`<herramientas-locales>\verify_preconcurso.py`): 39/39, incluida la regresión de lo ya aprobado.
- Compilación de producción única: «Compiled successfully», EXIT=0, sin avisos de ESLint.
- No ejecutadas: `test_modelcut_api.py` y `test_hybrid_ai.py` (la terminal dejó de ejecutar comandos); pruebas en
  navegador (no hay navegador automatizado); IA real (faltan credenciales).

## Pendiente
Ver el informe en el chat y `firebase-ai-logic.md`, `limitaciones-alineacion.md`, `backlog.md`.
