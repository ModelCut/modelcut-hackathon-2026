# Integración del motor paramétrico — Diseño y plan por fases

> Basado en `auditoria.md`. Nada de esto está implementado. Cada fase necesita autorización.

## Decisión de enfoque

| Opción | Ventaja | Inconveniente | Decisión |
|--------|---------|---------------|----------|
| A. Ejecutar el motor TypeScript de Kiro como servicio | Reutiliza código probado | Dos lenguajes en el backend, Node en producción, sin cajones ni nicho | Rechazada |
| B. Sustituir `parametric.py` por un intérprete de definiciones JSON al estilo Kiro | Reglas como datos, versionadas | Reescritura completa; reconstruir 11 plantillas, cajones, nicho y veta | Rechazada por ahora |
| C. **Evolucionar `parametric.py`** portando a Python las reglas y el modelo de medidas de Kiro, con Kiro como referencia de pruebas | Cambios pequeños y reversibles; conserva optimizador, cotización y 3D | Las reglas siguen en código | **Elegida** |

La opción B queda como posible fase futura, cuando las reglas estén validadas por carpinteros.

## Principios

1. **Añadir, no renombrar.** Los campos actuales (`length`, `width`, `cut_length`, `cut_width`, `edges`, `edge_m`, `boxes`…) siguen igual. Se añaden `finished_length`, `finished_width`, `edge_detail` (material y grosor por borde) y `fasteners`.
2. **Versión del motor.** `build_module` recibe `engine_version` (`"v1"` actual, `"v2"` nuevo). Un proyecto sin versión se calcula con `v1`. El proyecto guarda la versión con que se cotizó.
3. **Paridad antes de activar.** `v2` solo se activa cuando pasa: (a) los casos de referencia de Kiro adaptados, (b) las pruebas actuales de `test_engine.py`, y (c) la comparación pieza a pieza con `v1`, donde cada diferencia está listada y justificada.
4. **3D desde las mismas medidas.** En `v2` las `boxes` se calculan a partir de las medidas terminadas exactas.

## Fases

### Fase 0. Arnés comparativo (sin cambiar el motor)
- Fixture `backend/tests/fixtures/kiro_reference_cases.json` con los casos K1–K3, C1–C3, B1–B3, E1–E3 y sus límites, traducidos a parámetros de Emergent (alto + zócalo, montaje `overlay`, holguras 2/2, canto 0,45 en cuerpo y 2 mm en puertas).
- Prueba `backend/tests/test_kiro_parity.py`: calcula cada caso con el motor y compara con los valores esperados de Kiro. Las diferencias conocidas se marcan como `xfail` con el número de error de `auditoria.md`.
- Resultado: una lista ejecutable de lo que falta. No cambia ningún resultado de producción.

### Fase 1. Medidas exactas (prioridad 1)
- Cálculo interno con `decimal.Decimal`; salida redondeada a 0,01 mm en la API (conserva 556,55).
- Grosor de canto leído del canto asignado (`edgebands[id].thickness`), por borde: `edge` para el cuerpo, `edge_front` para frentes.
- Tres medidas: solicitada, corte, terminada.
- `boxes` redondeadas igual que el despiece.
- Solo en `v2`.

### Fase 2. Piezas estructurales (prioridad 2)
- Reparto de entrepaños en huecos iguales con su espesor (fórmula de Kiro §5.1).
- Corregir la profundidad del entrepaño con `overlay` (no restar el fondo dos veces).
- Corregir la posición 3D del fondo `overlay` (laterales en z = espesor del fondo).
- Parámetro `fixed_shelves` (entrepaños fijos de ancho interior completo).
- Corregir el estante dentro del nicho y la puerta superior de la torre.
- Canto delantero en el travesaño delantero; canto inferior del lateral en módulos suspendidos.

### Fase 3. Cantos (prioridad 3)
- `edge_deduct_cut` activo por defecto en `v2`.
- Metros de canto por material de canto, sobre la medida de corte.
- CSV: columnas nuevas de medida terminada y grosor de canto (al final, para no romper hojas de cálculo existentes).

### Fase 4. Herrajes y reglas (prioridad 4)
- Tornillos de unión (regla 37/128).
- Soportes de entrepaño, clips de zócalo, colgadores, anclajes.
- Patas: 4, o 6 por encima de 1000 mm, y cotizadas.
- Bisagras: el máximo entre la regla por alto (actual) y la regla por ancho (Kiro); sin depender de `params.doors`.
- Avisos con código `advertencia_*`, `error_geometria_*`, `herraje_pendiente_*`, traducidos en el frontend.

### Fase 5. Compatibilidad con optimizador y cotización (prioridad 5)
- El optimizador recibe `cut_length`/`cut_width` como hoy. Prueba: mismo proyecto en `v1` y `v2`, mismas piezas salvo las diferencias justificadas, aprovechamiento comparable.
- La cotización suma los herrajes nuevos. Prueba: precio `v2` = precio `v1` + herrajes nuevos ± diferencias de tablero justificadas.

### Fase 6. Activación
- `v2` por defecto solo para proyectos nuevos.
- Proyectos existentes: botón "Recalcular con el motor nuevo" que muestra las diferencias antes de guardar.
- `v1` se mantiene hasta que no quede ningún proyecto activo en esa versión.

## Pruebas comparativas con módulos idénticos

| Grupo | Qué compara | Criterio |
|-------|-------------|----------|
| Paridad Kiro | Casos §5 de Kiro traducidos a Emergent `v2` | Medidas de sol./corte/terminada, cantidades, posiciones y herrajes iguales a Kiro con tolerancia 0 (decimal) |
| Límites Kiro | 600/601 mm de puerta, 1000/1001 mm de ancho, 202/203 mm de profundidad, entrepaños que no caben | Mismo cambio de resultado en el mismo límite |
| No regresión | `test_engine.py` actual y los 6 casos de la auditoría del motor | `v1` idéntico al actual byte a byte |
| v1 frente a v2 | Las 11 plantillas con valores por defecto | Cada diferencia de pieza aparece en una lista aprobada |
| 3D ↔ despiece | Todas las plantillas | Cada `box` mide lo mismo que la pieza terminada (en el eje correspondiente) |
| Optimizador | Proyectos de referencia `prj_closet`, `prj_cocina`, `prj_bano` | Sin solapes, veta respetada, número de tableros ≤ v1 + 1 |

## Diferencias que no se corrigen (convenciones)

Fondo ranurado, holguras 1,5/3, zócalo de 98 mm y alto con zócalo son decisiones válidas de Emergent. En las pruebas de paridad se configuran como en Kiro; en producción siguen como están salvo que el fundador decida otra cosa.
