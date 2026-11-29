# Requisitos: cotas generales y colisiones de la vista 3D

Continúa `.kiro/specs/vista-explotada-3d` y `.kiro/specs/seleccion-piezas-3d`. Corrige el error registrado en
`seleccion-piezas-3d/diagnostico-obstaculos.md` §3.

## Alcance

Dentro: visor 3D del editor (`Viewer3D.jsx`) y sus funciones puras (`explodedView.js`, `pieceInfo.js`).
Fuera: motor de despiece, optimizador, cotizaciones, mecanizado de columnas y exportación CNC.

## Requisitos

1. **Cotas generales.** Con «Cotas» activo, cada mueble visible muestra su ancho, alto y fondo total (con frentes), sin
   seleccionar nada. Las cotas de módulos vecinos no se superponen.
2. **Cotas de pieza.** Con una pieza seleccionada se muestran solo su largo y su ancho, con los valores del despiece. El
   espesor del tablero no se acota en 3D; sigue en el panel y en el despiece. Mientras haya una pieza seleccionada, su
   módulo no muestra cotas generales (para no pisarse); los demás sí.
3. **Botón.** Se mantiene el botón «Cotas». Empieza apagado.
4. **Apertura de puertas.** Ninguna hoja abierta atraviesa la pared lateral, un módulo vecino que sobresalga más que su
   frente ni una columna o viga de su pared. El ángulo máximo se calcula con el espacio libre junto a la bisagra (90° si no
   hay espacio, hasta 100° si lo hay). Se conservan la animación y la selección de piezas.
5. **Vista explotada.** Ninguna pieza baja del suelo ni entra en la pared trasera o la lateral al separar. Se conservan el
   deslizador, las cotas y la selección.
6. **Obstáculos en su pared.** Las columnas y vigas se dibujan en la pared indicada (antes, siempre en la A).

## Criterios de aceptación

- En los proyectos de referencia (clóset, cocina, baño, salida real del motor): ninguna puerta abierta pasa de su espacio
  libre; ninguna pieza separada queda por debajo de y = 0, detrás de z = 0 ni antes de u = 0; las cotas generales de
  módulos vecinos no son colineales superpuestas y sus etiquetas distan más de 100 mm; cada pieza acota exactamente el
  largo y el ancho del despiece.
- Las pruebas de `explodedView.test.mjs` y `pieceInfo.test.mjs` pasan y `craco build` compila.
