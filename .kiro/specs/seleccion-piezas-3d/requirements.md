# Requisitos: selección de piezas y cotas en el visor 3D

Continúa `.kiro/specs/vista-explotada-3d`. Se basa en la selección de piezas del proyecto Kiro original
(`Kiro/apps/web/src/features/diseno-3d/vista.ts`: `idPieza`, `formatoDecimal`; decisión del 2026-11-18,
«selección de piezas con nombre y medidas»). Las cotas 3D son nuevas: Kiro no las tiene.

## Alcance

Dentro: visor 3D del editor (`Editor.jsx` → `Viewer3D.jsx`).
Fuera: motor de despiece, cotizaciones, optimizador, IA, portal del cliente, obstáculos (ver `diagnostico-obstaculos.md`).

## Requisitos

1. **Selección.** Al tocar o hacer clic en una pieza del 3D, el sistema la selecciona. Tocar fuera de los muebles o el botón
   de cerrar la deselecciona. Seleccionar una pieza también selecciona su módulo, como antes.
2. **Resaltado.** La pieza seleccionada se resalta en naranja (`#FF7300`, el color de selección existente) sin ocultar el
   resto. Sobre una pieza seleccionable el cursor cambia a mano.
3. **Datos.** Un panel muestra nombre (y «n de m» si hay copias iguales), módulo, función, largo, ancho, espesor, medida
   de corte si difiere, material, cantos (lados, tipo de canto, metros), veta y cantidad. Todos los valores vienen del
   resultado del motor (`compute.modules[].parts`); el visor no recalcula medidas. Lo que falta se muestra como «—» o
   «Sin asignar».
4. **Cotas 3D.** La pieza seleccionada muestra tres líneas de cota (ancho, alto y fondo de la caja dibujada) con su valor
   en milímetros, con coma decimal.
5. **Control de cotas.** Un botón «Cotas» en los controles del 3D las activa o desactiva. El panel de datos sigue visible.
6. **Compatibilidad.** La selección y las cotas siguen a la pieza en la vista explotada y al abrir puertas. En la vista
   interior, una puerta seleccionada deja de dibujarse (y sus cotas también), pero el panel se mantiene.
7. **Cotizaciones antiguas.** La geometría guardada en cotizaciones no trae datos de pieza: esas piezas no son
   seleccionables y el portal del cliente no cambia.
8. **Diseño.** Panel y botón con el estilo existente (tarjeta blanca translúcida, `--mc-chestnut`, iconos lucide),
   textos en español, nombre accesible en el panel y `aria-pressed` en el botón.

## Criterios de aceptación

- `toGeometry` adjunta a cada caja los datos de su pieza sin modificarlos y el número de copia.
- Las cotas valen exactamente el tamaño de la caja y no cambian con la vista explotada, interior o la apertura de puertas.
- El panel no muestra «Medida de corte» cuando coincide con la medida final.
- Las pruebas de `frontend/src/lib/pieceInfo.test.mjs` y `explodedView.test.mjs` pasan.
