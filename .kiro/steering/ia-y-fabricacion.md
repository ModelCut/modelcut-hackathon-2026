---
inclusion: always
---

# ModelCut — IA y fabricación

> Adaptado de `Kiro/.kiro/steering/ia-y-fabricacion.md` a ModelCut Emergent, 2026-11-19.

## Principio

La IA asiste y sugiere. El motor calcula y verifica. Nunca se mezclan en el mismo código.

## Medidas

- Las medidas del espacio las mide el carpintero en obra. La IA puede estructurar lo que el carpintero dicta o escribe, pero no inventa medidas. El espacio tiene `measurements_confirmed`. Desde DEV-028d (decisión del 2026-11-25) las medidas sin confirmar **no** bloquean despiece, cotización ni fabricación; después del concurso serán solo un recordatorio informativo. La aptitud para fabricar la da `backend/fabrication.py` (`compute.fabrication`): errores del motor y cortes con decimales. El campo `fabricable` del motor no cambia.
- Las medidas que propone la IA nunca se confirman solas: el carpintero las aplica y las revisa.
- Una medida propuesta por la IA se muestra para revisión y solo se aplica con la acción explícita del carpintero («Aplicar»). Existe el modo «Sin ayuda» (`ai_mode: "off"`).
- El análisis de fotos no estima medidas numéricas (prompt `photo` en `lib/aiPrompts.js`).
- Dictado del espacio (DEV-028c): la conversión de unidades no depende de la IA. `lib/measureParse.js` convierte las medidas con unidad explícita y `reconcileSpace` comprueba la propuesta: corrige errores de unidad avisando y deja sin aplicar lo que no puede comprobar. Un número sin unidad nunca se aplica automáticamente.

## IA en ModelCut

- **Híbrida (navegador), `frontend/src/lib/hybridAI.js`:** tareas `space`, `interpret` y `photo`. Gemini Nano en Chrome cuando está disponible (confirmado funcionando dentro de ModelCut), y si no, Gemini en la nube de Firebase. Si Firebase falla, se usa el backend. Toda respuesta pasa por un JSON Schema (`aiSchemas.js`) y por `validate()` antes de llegar al diseño. El indicador `AiSourceBadge` muestra el origen real (`inferenceSource`).
- **Servidor, `backend/ai/service.py` y `routes/ai.py`:** asistente, revisión, propuestas, refinado y texto de cotización. Modelos en `.env` (`AI_MODEL_FAST`, `AI_MODEL_VISION`, `AI_MODEL_DESIGN`, `AI_MODEL_FALLBACK`).
- La cuota del plan aplica también a la vía híbrida (`/ai/hybrid-quota`). Las métricas (`/ai/hybrid-log`) no guardan contenido.
- La IA no accede a datos comerciales privados ni a la base de datos directamente.
- Los diagnósticos de consola (`aiDiagnostics.js`) solo se activan en desarrollo (`NODE_ENV === "development"`).

- Inicio «Desde cero con IA» (DEV-028e, 2026-11-27, validado): las medidas con unidad de la descripción del espacio se extraen sin IA (`spaceFieldsFromText`), solo rellenan campos vacíos y una contradicción bloquea la generación. La posición de las gavetas pedida explícitamente (`drawerIntent`, `enforce_drawers`) prevalece sobre la IA y las plantillas; la IA solo puede elegir `top` o `bottom` del parámetro `drawer_position`, nunca medidas de gavetas.

## Lo que la IA nunca hace

- Calcular piezas, espesores, holguras, cantos, herrajes ni listas de corte.
- Decidir si un diseño es fabricable.
- Inventar precios ni referencias de producto.

## Motor de despiece

- No modificar `backend/engine/` sin autorización explícita y sin pasar las pruebas del motor y de paridad.
- Determinista: mismas entradas, mismas salidas.
- `v1` es el predeterminado; `v2` corrige D01–D06, D11 y D13, pero está desactivado (ver `.kiro/specs/integracion-motor-parametrico/tasks.md`).
- Diferencias abiertas con la referencia (D07–D18): entrepaño fijo, tornillos y herrajes menores, patas, bisagras por ancho, baño. Las reglas pendientes dependen de la validación del carpintero de referencia. No inventarlas.
- Precio ausente o 0: el coste queda en 0, se avisa (`price_status`) y la cotización exige confirmación (`commercial_gate`). Nunca se inventa un precio.

## Aptitud para fabricación

Ningún módulo se declara apto para fabricación sin: (1) verificación numérica contra casos de referencia, (2) revisión de un carpintero real, (3) pruebas automatizadas de sus reglas. Los renders y la vista 3D son ilustrativos, no planos de fabricación.
