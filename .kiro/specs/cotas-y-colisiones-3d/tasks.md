# Tareas: cotas generales y colisiones de la vista 3D

Estado al 2026-11-20.

- [x] 1. Cotas generales por módulo y cotas de pieza sin espesor (`pieceInfo.js`).
- [x] 2. Ángulo máximo de puertas según el espacio libre (`moduleClearances`, `doorMaxAngle`).
- [x] 3. Vista explotada sin atravesar suelo ni paredes (`placeBox`, `explosionOffsets`).
- [x] 4. Obstáculos dibujados en su pared (`Viewer3D.jsx`).
- [x] 5. Datos de referencia del motor (`__fixtures__/reference-projects.json`) y pruebas.
- [x] 6. Compilación de producción.
- [ ] 7. Verificación visual en Edge (la hace el usuario).
- [ ] 8. Esquinas entre paredes y límite derecho de la vista explotada (ver «Límites conocidos» en `design.md`).

## Resultados

| Prueba | Resultado |
|---|---|
| `node --test src/lib/explodedView.test.mjs src/lib/pieceInfo.test.mjs` (desde `frontend`) | 36 de 36 aprobadas |
| `craco build` (producción) | «Compiled successfully», sin advertencias |
| Motor, optimizador, cotizaciones | sin cambios |
