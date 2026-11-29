# Requisitos: visibilidad de cotas y tarjeta contextual del visor 3D

Corrige tres problemas de las pruebas reales del visor (`.kiro/specs/cotas-y-cajones-3d`). No añade funcionalidades.

## Problemas

1. Aparecían cotas al seleccionar una pieza o gaveta aunque «Cotas» estuviera en «Ocultar cotas».
2. La tarjeta de la pieza ocupaba demasiado (tarjeta fija de 20 rem con todos los datos visibles).
3. La tarjeta, fija abajo a la izquierda, tapaba la pieza seleccionada.

## Requisitos

**Cotas**
1. Las cotas visuales dependen solo del modo del menú: «Ocultar cotas» no dibuja ninguna; «Medidas totales», solo las del
   conjunto; «Por módulo», solo las del módulo seleccionado; «Por pieza», solo largo y ancho de la pieza seleccionada.
2. Seleccionar piezas, módulos o gavetas, o abrir gavetas, nunca activa cotas.
3. La tarjeta es información técnica: se consulta en cualquier modo y no dibuja cotas.

**Tarjeta compacta**
4. Pieza: nombre y largo × ancho; detalles desplegables (espesor, medida de corte, material, cantos, veta, cantidad, módulo).
5. Módulo (seleccionado sin pieza): nombre y ancho × alto × fondo; detalles desplegables (pared, posición, altura desde el
   suelo, fondo del cuerpo, piezas, cajones) solo si existen.
6. Gaveta: nombre, medidas, botón «Abrir/Cerrar cajón» y detalles desplegables (con la nota de posición ilustrativa).
7. Estilo de ModelCut (tarjeta blanca translúcida, tipografía de la app), anchura entre 10 y 15 rem.

**Posición contextual**
8. Se mide el rectángulo que ocupa la selección en pantalla (proyección de su caja envolvente, no su centro).
9. La tarjeta se coloca a 12 px del lado con espacio libre (derecha, izquierda, abajo o arriba), sin tapar la pieza ni los
   controles del visor y sin salirse de él (margen de 8 px). Si no cabe junto a la pieza, va a la esquina libre que menos la
   tape.
10. Se recoloca cuando la cámara o la pieza se mueven más de 3 px (girar, acercar, desplazar, abrir puertas o gavetas,
    separar piezas); se queda quieta si no cambian y conserva el lado anterior mientras siga valiendo. No sigue al cursor.

**Compatibilidad**
11. Se mantienen: un clic selecciona, doble clic abre o cierra la gaveta, botón general de cajones, puertas, vista interior,
    vista explotada y los cuatro modos de cotas.

## Criterios de aceptación

- `visibleDimensions("off", …)` no devuelve ninguna cota con cualquier selección; los modos son excluyentes.
- En los proyectos de referencia (clóset, cocina, baño), en vista frontal con 5 vistas (normal, puertas, gavetas, explotada,
  todo combinado), la tarjeta de cada pieza queda dentro del visor, no tapa los controles y, cuando va junto a la pieza, no la
  tapa; más del 90 % de las tarjetas van junto a su pieza.
- Pruebas `contextCard.test.mjs` y las anteriores aprobadas; ESLint de react-scripts sin avisos; `craco build` compila.
