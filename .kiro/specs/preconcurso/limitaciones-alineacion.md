# «Alinear con módulos vecinos»: alcance y limitaciones (para revisar con el carpintero de referencia)

## Qué hace (implementado)
Botón en el panel del módulo (Diseño). Iguala medidas **reales de fabricación** del mueble seleccionado con el vecino
más cercano del **mismo tipo** en la **misma pared** (se ignoran los muebles «solo visualización»):

| Tipo | Criterio | Parámetros que cambian |
|------|----------|------------------------|
| Bajo | en el suelo (elevación 0) y alto ≤ 1000 mm | `height` (alto total, incluye zócalo) y `plinth` (zócalo) → misma línea de encimera y de zócalo |
| Superior | elevado del suelo (elevación > 0) | `elevation` y `height` → misma línea inferior y superior |

Después del cambio se guarda el proyecto y el motor recalcula geometría, despiece y costes; los avisos del motor
(colisión, supera la altura, obstáculos) aparecen como siempre. Los ajustes manuales siguen disponibles.

Avisos propios del botón: cambio de alto mayor del 25 %, y muebles con cajones que pierden altura.

Código: `frontend/src/lib/alignModules.js` (función pura, pruebas en `alignModules.test.mjs`) y `ModulePanel.jsx`.

## Qué no hace (pospuesto)
1. **Torres** (plantilla `tall`, o muebles de suelo con alto ≥ 1500 mm, incluido el módulo de clóset): no se alinean.
   Coordinar sus secciones inferior y superior con los módulos vecinos exige reglas que hoy no existen en el motor:
   - el hueco (`niche_bottom`, `niche_height`) está fijo respecto a la base y no se reparte con la encimera vecina;
   - no hay división en secciones de la torre que corresponda a la línea de los bajos y de los superiores;
   - no hay regla de qué hacer con travesaños, estantes y puertas si cambia la altura de cada sección.
2. **Fondo** y **posición X**: no se tocan (no se pidió y afectan a encimera e instalación).
3. No se valida la coherencia constructiva más allá de los avisos del motor (p. ej. altura mínima por número de
   cajones, holgura de corredera con un alto menor).

## Preguntas para el carpintero de referencia
- A1. ¿La línea de referencia de los bajos debe ser el alto total o la altura de encimera (alto + espesor de encimera)?
- A2. Si el vecino tiene otro zócalo, ¿se iguala el zócalo o solo la altura superior?
- A3. Torres: ¿qué secciones deben coincidir con los bajos y superiores y cómo se reparte la diferencia?
- A4. ¿Alto mínimo por cajón y por número de cajones para avisar antes de alinear?
