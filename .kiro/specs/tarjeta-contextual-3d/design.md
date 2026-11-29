# Diseño: visibilidad de cotas y tarjeta contextual

## Cotas: una sola regla

`pieceInfo.js` → `visibleDimensions(modo, { selectedId, pickedKey })` devuelve `{ total, moduleId, pieceKey }`. `Viewer3D`
la calcula una vez por fotograma de escena y cada cota se dibuja solo si esa salida lo indica. La selección y los cajones
no intervienen en la decisión.

**Sobre la causa del problema 1.** En el código vigente las cotas ya dependían del modo. Lo más probable es que el navegador
mostrara una versión anterior: el servidor de desarrollo estaba atascado con el error de caché de ESLint
(`cotas-y-cajones-3d/tasks.md`) y seguía sirviendo el último paquete que compiló, en el que las cotas de la pieza se activaban
al seleccionarla. No se pudo confirmar en el navegador; la regla única y sus pruebas evitan que vuelva a pasar.

## Tarjeta

`ContextCard` (en `Viewer3D.jsx`) sustituye a `PiecePanel`:

| Selección | Título | Resumen | Detalles (desplegables) | Acción |
|---|---|---|---|---|
| Pieza | `pieceTitle` | `pieceSummary` (largo × ancho) | `pieceDetailRows` + módulo | — |
| Gaveta (frente o caja) | `pieceTitle` | `pieceSummary` | `pieceDetailRows` + nota ilustrativa | «Abrir/Cerrar cajón» |
| Módulo sin pieza | nombre | `moduleSummary` (ancho × alto × fondo) | `moduleDetailRows` | — |

La tarjeta de módulo aparece cuando hay un módulo seleccionado desde el editor y ninguna pieza; se cierra con su botón o
tocando fuera, y vuelve a aparecer al seleccionar otro módulo.

## Posición

1. `SelectionTracker` (dentro del lienzo) busca el objeto por nombre (la pieza: `idMódulo#índice`; el módulo:
   `module:id`), une las cajas de sus mallas marcadas `userData.mcPiece` (así no cuenta las cotas), proyecta las 8 esquinas
   con la cámara y obtiene el rectángulo en píxeles. Solo avisa si se mueve más de 3 px (`sameRect`).
2. `ContextCard` mide su propio tamaño y los controles marcados con `data-viewer-overlay` en `Editor.jsx`, y llama a
   `placeCard` (`lib/cardPlacement.js`, puro):
   - parte visible de la pieza (`visibleRect`);
   - candidatos derecha, izquierda, abajo y arriba a 12 px, ajustados al visor; válidos si caben, no tapan la pieza ni los
     controles;
   - se conserva el lado anterior si sigue siendo válido; si no, el lado con más espacio libre;
   - sin candidato: la esquina sin controles que menos tape la pieza.
3. La tarjeta espera oculta hasta la primera medida (sin salto desde la esquina) y después se desliza 180 ms al
   recolocarse.

## Archivos

- `frontend/src/lib/cardPlacement.js` (nuevo): `placeCard`, `rectFromPoints`, `sameRect`, `overlapArea`, `visibleRect`.
- `frontend/src/lib/pieceInfo.js`: `visibleDimensions`, `pieceSummary`, `pieceDetailRows`, `moduleSummary`, `moduleDetailRows`.
- `frontend/src/components/Viewer3D.jsx`: `SelectionTracker`, `ContextCard`, cotas por `visibleDimensions`.
- `frontend/src/pages/Editor.jsx`: `data-viewer-overlay` en los controles del visor.
- `frontend/src/lib/contextCard.test.mjs` (nuevo).

## Límites

- La caja envolvente de una pieza girada (puerta abierta) es algo mayor que la pieza: la tarjeta queda un poco más lejos.
- Con los controles del editor que cambian de tamaño (la barra de montaje se parte en dos filas en pantallas estrechas), la
  zona reservada se mide en cada recolocación, no en cada cambio de tamaño de la ventana.
- Las pruebas de posición usan una vista frontal calculada; la proyección real con cámara en perspectiva solo se comprueba
  en el navegador.
