# Requisitos: cotas por niveles y cajones interactivos en el visor 3D

Continúa `.kiro/specs/cotas-y-colisiones-3d`. Sustituye el botón «Cotas» de esa entrega.

## Alcance

Dentro: visor 3D del editor (`Viewer3D.jsx`, `Editor.jsx`) y sus funciones puras (`geometry.js`, `explodedView.js`,
`pieceInfo.js`).
Fuera: backend, motor de despiece, optimizador, cotizaciones, portal del cliente.

## Fase 1 — Cotas por niveles

1. Un menú «Cotas» con cuatro modos excluyentes: **Ocultar cotas** (inicial), **Medidas totales**, **Por módulo**,
   **Por pieza**.
2. **Medidas totales**: ancho, alto y fondo del CONJUNTO de muebles, calculados con los límites reales de cada módulo
   montado en su pared y posición. No son las medidas de la habitación.
3. **Por módulo**: solo el módulo seleccionado, con su ancho, alto y fondo total (con frentes).
4. **Por pieza**: solo la pieza seleccionada, con su largo y su ancho. El espesor no se acota; sigue en el panel y en el
   despiece. Las demás piezas no muestran cotas.
5. Las cotas se colocan fuera de la geometría (encima y delante) y no se superponen.
6. Con la vista explotada, las cotas de conjunto y de módulo se dibujan sobre el mueble montado, con línea discontinua y la
   nota «montado»: la separación visual nunca se presenta como medida.
7. Los valores son los del motor: dimensiones de cada módulo (`outer`) y largo y ancho de cada pieza.

## Fase 2 — Cajones

1. Botón **Cajones** junto a «Puertas»: abre todos los cajones; al pulsarlo otra vez, los cierra. Animación de 0,45 s.
2. Recorrido de cada cajón proporcional al largo de su caja: 85 % del largo de la corredera.
3. **Apertura individual** con doble clic sobre el frente o la caja del cajón. Un clic solo selecciona la pieza (no abre
   nada). El panel de una pieza de cajón tiene además un botón «Abrir cajón» / «Cerrar cajón». Al pulsar el botón general
   se descartan los cambios individuales.
4. Al abrir se ven el frente, los dos laterales, el frente y la trasera interiores y el fondo de la caja.
5. Las medidas de esas piezas son las del despiece. El motor no calcula su posición: se colocan con una convención de
   dibujo, marcada como ilustrativa en el panel. El motor no se modifica.
6. Compatible con selección de piezas, cotas, vista interior (los frentes se ocultan y las cajas se ven), vista explotada
   y apertura de puertas. Los cajones no atraviesan el mueble ni las puertas cerradas.

## Criterios de aceptación (proyectos de referencia: clóset, cocina, baño)

- Medidas totales: clóset 1600 × 2200 × 598; cocina 2800 × 2150 × 578; baño 1500 × 1800 × 478 mm.
- Un cajón por frente de cajón (clóset 2, cajonera 3, baño 2), cada uno con sus 5 piezas interiores y las medidas del motor.
- Cerrados, ninguna caja de cajón se cruza con otra pieza del mueble; abiertos, solo avanzan en z y no atraviesan el mueble
  ni las puertas cerradas.
- Pruebas `explodedView.test.mjs`, `pieceInfo.test.mjs` y `drawers.test.mjs` aprobadas; `craco build` compila.
