# Tareas: selección de piezas y cotas 3D

Estado al 2026-11-20.

- [x] 1. Datos de pieza en la geometría (`toGeometry` con `part` y `copy`).
- [x] 2. Funciones puras de selección, panel y cotas (`pieceInfo.js`).
- [x] 3. Selección, resaltado, cotas y panel en `Viewer3D.jsx`.
- [x] 4. Botón «Cotas» y mapa de cantos en `Editor.jsx`.
- [x] 5. Pruebas unitarias.
- [x] 6. Diagnóstico de obstáculos y del error de puertas (`diagnostico-obstaculos.md`).
- [ ] 7. Verificación visual en Edge (la hace el usuario; pasos en el informe).
- [ ] 8. Corrección del giro de puertas contra paredes y de la explosión hacia la pared y el suelo (propuesta en el diagnóstico).
- [ ] 9. Obstáculos: fondo, pared y muescas en el motor (requiere aprobación; propuesta en el diagnóstico).

## Resultados de las pruebas

| Prueba | Resultado |
|---|---|
| `node --test src/lib/explodedView.test.mjs src/lib/pieceInfo.test.mjs` (desde `frontend`) | 23 de 23 aprobadas (12 + 11) |
| `craco build` (producción, Node 26) | «Compiled successfully», sin advertencias de ESLint |
| Motor de despiece | sin cambios |
