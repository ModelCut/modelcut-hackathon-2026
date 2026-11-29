# Diseño: cotas generales y colisiones de la vista 3D

## Cotas

`pieceInfo.js`:

- `pieceDimensionLines(size, thickness, part)`: dos cotas. `thicknessAxis` elige el eje de la caja más parecido al espesor
  del tablero y lo excluye. Las dos cotas se apartan hacia +x, +y o +z (nunca hacia la pared o el suelo) sobre la cara
  exterior. El texto muestra `part.length` y `part.width`, asignados al eje más cercano.
  **Hallazgo:** el motor redondea `length`/`width` a 0,1 mm pero no las cajas 3D (cajonera: 253,666… frente a 253,7). La
  línea mide la caja y el texto muestra el despiece; difieren como mucho 0,05 mm.
- `moduleDimensionLines(outer, f)`: ancho sobre la arista superior delantera, alto delante de la arista vertical izquierda
  y fondo sobre la arista superior izquierda, en coordenadas del módulo. Cada módulo pone sus cotas en su propio lateral
  izquierdo y en su altura, así que dos vecinos solo pueden tocarse en un extremo. Con la vista explotada rodean el mueble
  separado, con el valor real.

## Apertura de puertas

`explodedView.js`:

- `moduleClearances(modules, space)` calcula, para cada módulo, los mm libres más allá de cada lateral, en la coordenada
  «u» de su pared (pared A: x; paredes B y C: distancia a la pared A). Topes: la pared lateral (u = 0; en la pared A
  también el ancho del espacio), los módulos de la misma pared que sobresalen más que el frente del módulo y las columnas
  y vigas de esa pared que sobresalen más (fondo por defecto 250 mm), siempre que coincidan en altura. En la pared B el
  módulo está girado y se intercambian izquierda y derecha.
- Un vecino del mismo fondo no frena la puerta: con la hoja pasada de 90°, el borde libre está unos 490 mm por delante de
  su frente.
- `doorMaxAngle(espacio, ancho)` = 90° + asen((espacio − 2 mm) / ancho), con tope de 100°.
- `placeBox` aplica ese tope con `opts.clearance` (medido con el mueble ensamblado).

## Vista explotada

- A lo ancho, igual que antes: el centro de cada pieza se aleja del centro del módulo `f` veces su distancia.
- En alto y fondo, el centro se escala desde la base y la pared: `y × (1 + f)`, `z × (1 + f)`. Las piezas solo suben y
  salen hacia delante, conservan su orden y nunca bajan de la base ni entran en la pared. (Antes el fondo quedaba 132 mm
  detrás de la pared y el zócalo bajo el suelo.)
- `explosionOffsets`: si la fila de una pared, separada, pasaría de u = 0, se corre entera lo justo.

## Obstáculos en el 3D

`obstacleMesh` coloca columnas y vigas en la pared A, B o C con su fondo (o 250 mm). Es solo dibujo: el motor no cambia.

## Datos de prueba

`frontend/src/lib/__fixtures__/reference-projects.json`: salida real del motor para clóset, cocina y baño.

## Límites conocidos

- No se tienen en cuenta los módulos de la pared perpendicular en las esquinas, ni la pared del fondo para las hojas
  (abren hacia delante).
- El canto delantero de la hoja, junto a la bisagra, retrocede hasta su espesor (18 mm) al pasar de 90°; con vecinos a
  3 mm puede rozarlos en el dibujo. Las bisagras reales tienen esa misma geometría.
- Con la vista explotada, la fila de la pared A puede pasar del ancho del espacio por la derecha si no cabe.
- Las cotas generales del mueble separado rodean el conjunto, por eso la línea es más larga que el valor que muestra.
