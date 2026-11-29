# Diseño: selección de piezas y cotas 3D

## Flujo de datos

`compute.modules[].parts` (motor) → `toGeometry(modules, mats, edgebands)` → cada caja `{ role, b, door, part, copy }`
→ `Viewer3D` → `Piece` (malla + cotas) y `PiecePanel` (datos).

`part` es una copia de lectura de los campos de la pieza: `id, name, function, role, qty, length, width, thickness,
cut_length, cut_width, edges, edge_m, grain`, más `material_name` y `edgeband_name` resueltos con el catálogo.

## Archivos

| Archivo | Cambio |
|---|---|
| `frontend/src/lib/pieceInfo.js` (nuevo) | Funciones puras: `pieceKey`, `findPiece`, `isSelectable`, `formatMm`, `edgeSummary`, `pieceRows`, `pieceTitle`, `dimensionOffset`, `dimensionLines` |
| `frontend/src/lib/pieceInfo.test.mjs` (nuevo) | 11 pruebas con `node:test` |
| `frontend/src/lib/geometry.js` | `toGeometry` acepta `edgebands` (opcional) y añade `part` y `copy` a cada caja |
| `frontend/src/components/Viewer3D.jsx` | Selección (`onClick`, `onPointerMissed`), resaltado, cotas (`Line` y `Html` de drei, ya instalados) y panel |
| `frontend/src/pages/Editor.jsx` | Mapa de cantos, `piecesSelectable`, `showDimensions` y botón «Cotas» |

## Decisiones

- **Clave de pieza** = `idMódulo#índice en g.boxes`. El índice se toma de la lista completa, así no cambia al ocultar
  frentes. Si un recálculo cambia la lista, `findPiece` deja de encontrarla y el panel se cierra solo.
- **Estado local del visor.** La pieza seleccionada vive en `Viewer3D`, no en el proyecto: no se guarda ni pasa al historial
  de deshacer.
- **Cotas en coordenadas locales de la caja.** Se dibujan dentro del mismo grupo que la malla, por lo que siguen la
  separación de piezas y el giro de las puertas sin cálculo adicional. Se dibujan sin prueba de profundidad para que no
  las tape la propia pieza.
- **Qué miden las cotas.** El tamaño de la caja dibujada (`b[3..5]`), que es la medida final del motor en cada eje. El panel
  muestra además largo, ancho y espesor con la nomenclatura del despiece.
- **Portal.** `piecesSelectable` es falso por defecto: el portal y cualquier otro uso del visor no cambian.

## Riesgos

- Las etiquetas `Html` de las cotas son nodos DOM; con una sola pieza seleccionada son tres, sin impacto medible.
- En pantallas pequeñas el panel tapa parte del lienzo; se puede cerrar.
