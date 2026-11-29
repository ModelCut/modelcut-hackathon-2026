# Tareas: visibilidad de cotas y tarjeta contextual

Estado al 2026-11-20.

- [x] 1. Regla única de cotas (`visibleDimensions`) usada por el visor.
- [x] 2. Tarjeta compacta de pieza, gaveta y módulo con detalles desplegables.
- [x] 3. Seguimiento del rectángulo en pantalla y colocación contextual (`SelectionTracker`, `placeCard`).
- [x] 4. Controles del editor marcados como zona reservada.
- [x] 5. Pruebas (`contextCard.test.mjs`).
- [x] 6. ESLint de react-scripts sobre los archivos modificados: 0 errores, 0 avisos.
- [x] 7. Compilación de producción: «Compiled successfully», código de salida 0 (una sola compilación, con la caché de ESLint borrada antes).
- [ ] 8. Verificación visual en Edge (la hace el usuario).

## Resultados

| Prueba | Resultado |
|---|---|
| `node --test src/lib/explodedView.test.mjs src/lib/pieceInfo.test.mjs src/lib/drawers.test.mjs src/lib/contextCard.test.mjs` | 70 de 70 aprobadas |
| ESLint 8.57 de react-scripts (`react-app`) | 0 mensajes en los 6 archivos modificados |
| `craco build` | «Compiled successfully», código de salida 0 |
| Backend, motor, optimizador, cotizaciones, proyecto Kiro | sin cambios |
