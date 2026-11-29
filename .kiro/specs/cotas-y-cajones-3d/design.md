# Diseño: cotas por niveles y cajones interactivos

## Cotas (`pieceInfo.js`)

| Modo | Función | Sistema de coordenadas | Qué se ve |
|---|---|---|---|
| `off` | — | — | nada |
| `total` | `assemblyBounds` + `totalDimensionLines` | espacio (mm) | 3 cotas del conjunto |
| `module` | `moduleDimensionLines(outer)` | módulo | 3 cotas del módulo seleccionado |
| `piece` | `pieceDimensionLines(size, espesor, part)` | caja de la pieza | 2 cotas de la pieza seleccionada |

- `assemblyBounds` pasa cada módulo a coordenadas del espacio según su pared: A → x = u, z = 0…fondo; B → x = 0…fondo,
  z = u; C → x = ancho − fondo…ancho, z = u. El ancho del espacio solo sitúa la pared C.
- Las tres cotas de conjunto y de módulo comparten una disposición (`boxDimensionLines`): ancho encima de la arista
  superior delantera, alto delante de la arista izquierda y fondo encima de la arista superior izquierda, a 120 mm (conjunto)
  o 70 mm (módulo).
- En la vista explotada, las de conjunto y módulo siguen sobre el mueble montado (línea discontinua de drei `Line` y
  «· montado»). Las de pieza siguen a la pieza, porque su tamaño no cambia.
- El menú usa `DropdownMenuRadioGroup` (componentes ui existentes, Radix ya instalado).

## Cajones

**Datos del motor.** Por módulo con cajones: frentes `-df1…n` (con caja 3D) y las piezas `-dbs` (laterales, 2n),
`-dbf` (frente/trasera interiores, 2n) y `-dbb` (fondo, n), con largo, ancho y espesor pero `visible: false` y sin caja.

**Lo que falta en el motor y se suple con una convención de dibujo** (`geometry.js`, `drawerBoxes`):

| Dato | Convención |
|---|---|
| Posición horizontal | centrada en el ancho del módulo, ancho exterior = ancho del fondo (`-dbb.width`) |
| Posición vertical | centrada en el alto de su frente |
| Posición en fondo | pegada a la cara trasera del frente, hacia atrás tanto como su largo |
| Fondo de la caja | 10 mm por encima de la base de los laterales (ranura) |
| Recorrido | 85 % del largo de la caja |

Las cinco cajas llevan `illustrative: true` y el panel lo indica. Si falta alguna pieza, el frente se mueve solo.
`fitsDepth` es falso si la caja llegaría detrás del fondo del mueble (el motor ya da el error `slide_depth`).

**Estado** (`explodedView.js`): `drawerIsOpen(clave, todos, cambios)`, `drawerTargets` (0/1 por cajón) y
`drawerOffsets` (mm). El botón general vive en `Editor.jsx` y, al cambiar, el visor borra los cambios individuales.
`placeBox` suma el recorrido en z después de la separación.

**Animación**: `useAnimatedMap` en cada módulo, con la misma duración y el mismo «reducir movimiento» que las puertas.

**Interacción**: clic = seleccionar (como en el resto de piezas); doble clic sobre frente o caja = abrir o cerrar ese
cajón; botón en el panel para hacerlo sin doble clic (pantallas táctiles).

**Claves de selección**: las cajas de cajón se añaden al final de `g.boxes`, así las demás piezas mantienen su índice.

## Archivos

- `frontend/src/lib/pieceInfo.js`: `DIM_MODES`, `assemblyBounds`, `totalDimensionLines`, `moduleDimensionLines` (sin
  explosión).
- `frontend/src/lib/geometry.js`: `drawerBoxes`, `g.drawers`, `drawerIndex` en los frentes.
- `frontend/src/lib/explodedView.js`: recorrido de cajones en `placeBox`; `drawerIsOpen`, `drawerTargets`, `drawerOffsets`.
- `frontend/src/components/Viewer3D.jsx`: modos de cotas, cajones animados, doble clic y botón en el panel.
- `frontend/src/pages/Editor.jsx`: menú «Cotas» y botón «Cajones».
- Pruebas: `drawers.test.mjs` (nuevo), `pieceInfo.test.mjs` y `explodedView.test.mjs`.

## Límites conocidos

- La posición de las cajas de cajón no es de fabricación (el motor no la calcula).
- El motor reparte los estantes sin tener en cuenta la zona de cajones (error ya registrado). En los proyectos de
  referencia no se cruzan, pero en un módulo con estantes y cajones una caja podría dibujarse sobre un estante.
- En el suspendido de baño por defecto, la corredera de 450 mm no cabe (error del motor) y la caja toca el fondo.
- Abrir un cajón no comprueba otras puertas abiertas del mismo módulo ni muebles de enfrente.
