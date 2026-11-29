# Tareas: cotas por niveles y cajones interactivos

Estado al 2026-11-20.

## Fase 1 — Cotas
- [x] 1. Modos `off` / `total` / `module` / `piece` (`DIM_MODES`) y menú «Cotas» en `Editor.jsx`.
- [x] 2. Medidas totales con los límites reales del conjunto (`assemblyBounds`, `totalDimensionLines`).
- [x] 3. Cotas del módulo seleccionado y de la pieza seleccionada (sin espesor).
- [x] 4. Vista explotada: cotas de conjunto y módulo sobre el mueble montado, discontinuas y con «montado».
- [x] 5. Pruebas (`pieceInfo.test.mjs`).

## Fase 2 — Cajones
- [x] 6. Cajas de cajón con las piezas del motor y posición ilustrativa (`geometry.js`).
- [x] 7. Recorrido y estado general / individual (`explodedView.js`).
- [x] 8. Botón «Cajones», doble clic y botón en el panel (`Viewer3D.jsx`, `Editor.jsx`).
- [x] 9. Pruebas (`drawers.test.mjs`).

## Verificación
- [x] 10. Pruebas automatizadas.
- [x] 11. Compilación de producción («Compiled successfully», código de salida 0).
- [ ] 12. Verificación visual en Edge (la hace el usuario).

## Resultados

| Prueba | Resultado |
|---|---|
| `node --test src/lib/explodedView.test.mjs src/lib/pieceInfo.test.mjs src/lib/drawers.test.mjs` | 49 de 49 aprobadas |
| Análisis sintáctico de `Editor.jsx` con esbuild | sin errores |
| ESLint 8.57 de react-scripts (configuración `react-app`) sobre los archivos modificados | 0 errores, 0 avisos |
| `craco build` | «Compiled successfully», código de salida 0; el paquete contiene el menú de cotas y el botón de cajones |

### Incidente: «Parsing error: Unexpected token (242:2)» en `Editor.jsx`

- **Causa:** no había ningún error de sintaxis en el archivo. La caché de ESLint (`frontend/node_modules/.cache/.eslintcache`),
  que comparten `craco start` y `craco build`, guardaba ese error con el tamaño (17 224 bytes) y la fecha exactos del
  archivo ya corregido. El servidor de desarrollo que estaba en marcha leyó `Editor.jsx` mientras se guardaba y analizó
  una versión a medias; la caché compara solo tamaño y fecha, así que siguió devolviendo ese resultado viejo.
- **Corrección:** se borró la caché de ESLint (se regenera sola) y se actualizó la fecha de `Editor.jsx` sin cambiar su
  contenido (mismo SHA-256), para que el servidor en marcha lo vuelva a analizar. No se modificó el código.
| Backend, motor, optimizador, cotizaciones | sin cambios |
