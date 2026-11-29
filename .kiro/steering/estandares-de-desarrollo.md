---
inclusion: always
---

# ModelCut — Estándares de desarrollo

> Adaptado de `Kiro/.kiro/steering/estandares-de-desarrollo.md` a ModelCut Emergent, 2026-11-19.

## Responsabilidad y autorización

- No publicar código ni repositorios, no desplegar, no crear recursos en la nube ni contratar servicios sin autorización explícita.
- No instalar dependencias sin autorización y sin justificación documentada.
- Cada autorización cubre solo lo que dice. Lo que no está autorizado se propone y se espera.

## Forma de trabajar

- Tareas pequeñas, descritas y verificables. Confirmar objetivo y criterios de aceptación antes de implementar.
- No avanzar a la siguiente tarea sin verificar la anterior.
- Antes de un cambio de riesgo, crear un punto de restauración Git local (solo archivos concretos, nunca `.env`).
- Explicar las decisiones técnicas en español, de forma comprensible.
- Distinguir hechos confirmados, hipótesis y lo no verificado.

## Pruebas

- **Backend sin servidor** (desde `backend/`):
  `.venv\Scripts\python.exe -m pytest -q -n 0 -p no:cacheprovider tests/test_engine.py tests/test_engine_v2.py tests/test_corrections_v2.py tests/test_interference_v2.py tests/test_kiro_parity.py tests/test_slide_selection.py tests/test_hardware_catalog_integrity.py tests/test_quote_integrity.py tests/test_quote_commercial.py tests/test_project_prices.py tests/test_portal_public.py tests/test_ai_service.py tests/test_golden_engine.py tests/test_calc_profile.py tests/test_front_gaps.py tests/test_rule_values.py tests/test_effective_rules.py tests/test_cnc_layout.py tests/test_part_measures.py tests/test_module_dims.py tests/test_save_conflict.py`
  (o, desde la raíz, `backend\.venv\Scripts\python.exe .kiro\hooks-propuestos\scripts\run_backend_tests.py`).
  Referencia (2026-11-24, DEV-025): 967 pasan, 169 xfail; DEV-028a/b/c/d añaden `test_quote_pdf_lang.py`, `test_server_messages_i18n.py`, `test_engine_texts_i18n.py`, `test_ai_lang.py`, `test_documents_i18n.py` y `test_fabrication_flow.py` (pasan todas en sus ejecuciones afectadas; en DEV-028d, 483/483 en 13 archivos). **Referencia definitiva (2026-11-27, cierre de DEV-028e, 29 archivos): 1310 pasan, 169 xfail.** El script `run_backend_tests.py` ya lista los 29 (se añadieron `test_documents_i18n.py`, `test_fabrication_flow.py` y `test_drawer_position.py`); para el comando de arriba, añadir esos tres. Excluidos a propósito: `test_ai_endpoints.py`, `test_hybrid_ai.py` y `test_modelcut_api.py` (ver el punto siguiente). Los xfail son las diferencias conocidas con el motor de referencia de Kiro (`test_kiro_parity.py`, `strict=True`); un XPASS significa que algo cambió y hay que revisar `KNOWN`.
- **Compatibilidad del motor:** `test_golden_engine.py` compara el motor con la foto `tests/fixtures/golden_engine.json`. Si falla, un cambio alteraría proyectos existentes. La foto solo se regenera (`tests/generate_golden.py --overwrite`) con un cambio autorizado y sus diferencias revisadas una por una.
- **Frontend** (desde `frontend/`): `node --test` sobre `src/**/*.test.mjs`. Referencia: 227/227 (2026-11-26, DEV-028d); **247/247 en 25 archivos (2026-11-27, cierre de DEV-028e)**, compilación de producción 514.63 kB; el detector está en 0 y su referencia vacía, con `i18nCoverage.test.mjs` (textos sin traducir por archivo, solo puede bajar).
- `test_ai_endpoints.py`, `test_hybrid_ai.py` y `test_modelcut_api.py` necesitan un servidor en marcha y `REACT_APP_BACKEND_URL`.
- El motor de despiece tiene pruebas con valores numéricos exactos por regla. Son obligatorias.
- No declarar una funcionalidad completa sin verificarla contra sus criterios.

## Calidad

- La lógica de negocio vive en `backend/engine/` y `frontend/src/lib/`, separada de la interfaz.
- Mensajes de error comprensibles, sin detalles internos. Idioma base: español; inglés obligatorio en toda la interfaz (DEV-028).
- **Textos de interfaz (DEV-028):** ningún texto visible fijo en el JSX ni en `lib/`: usar `t("texto en español")` (`lib/i18n.js`) y añadir su traducción en `lib/i18n/en.js`. Mensajes nuevos del servidor: su traducción en `lib/i18n/server.en.js` (lo exige `test_server_messages_i18n.py`). Datos predeterminados de ModelCut: `sysText()` y `lib/i18n/system.js`. No traducir datos del usuario, identificadores ni valores de cálculo. El detector (`i18nCoverage.test.mjs`) falla si un archivo supera su referencia; una excepción necesita `// i18n-ignore: motivo`. Revisión visual en desarrollo: `__mcI18nPseudo(true)` en la consola del navegador.
- Versiones de dependencias fijas o con rangos controlados.
- El terminal del agente en esta máquina es inestable: escribir scripts, ejecutarlos y leer su registro en `<herramientas-locales>\logs`.
