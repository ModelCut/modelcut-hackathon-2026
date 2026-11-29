# Diseño: vista explotada 3D

## Qué se reutiliza de Kiro y cómo

Kiro es TypeScript con cajas centradas (`CajaPieza.centroMm`, `tamanoMm`). Emergent es JavaScript con cajas `b = [x, y, z, dx, dy, dz]`
(esquina mínima). Se portó la lógica, no el código: ningún archivo de Kiro se copia ni se modifica.

| Kiro (`vista.ts`) | Emergent (`frontend/src/lib/explodedView.js`) | Cambio |
|---|---|---|
| `FACTOR_EXPLOSION = 0.5` | `EXPLOSION_FACTOR` | igual |
| `ANGULO_APERTURA_GRADOS = 100` | `DOOR_OPEN_DEGREES` | igual |
| `colocarCaja` | `placeBox` | recibe `b` y `outer` del módulo; calcula el centro de la caja |
| `tipoVisual` (rol `frente`, `zocalo`) | `visualType` | en Emergent el rol `front` incluye puertas y frentes de cajón; se distingue con `door` |
| `desplazamientosExplosion` | `explosionOffsets` | se agrupa por pared (A, B, C) porque Emergent coloca módulos en tres paredes |
| `pasoAnimacion` | `stepToward` | igual |
| Duración 0,45 s y «reducir movimiento» | `ANIMATION_SECONDS`, `prefers-reduced-motion` | igual |

No se portaron: encuadre de cámara (`encuadre`, `limitesParaEncuadre`), selección de pieza con nombre y medidas, ni `formatoDecimal`.

## Archivos

- `frontend/src/lib/explodedView.js` (nuevo): funciones puras, sin Three.js.
- `frontend/src/lib/explodedView.test.mjs` (nuevo): pruebas con `node:test`, sin dependencias. La extensión `.mjs` evita que Jest de react-scripts las ejecute.
- `frontend/src/lib/geometry.js`: `toGeometry` añade `door: true` a las cajas de las piezas `-door` y `-door2`.
- `frontend/src/components/Viewer3D.jsx`: acepta `explosion`, `interior` y `doorsOpen`; la escena pasa a un componente interno para poder animar con `useFrame`.
- `frontend/src/pages/Editor.jsx`: estado y controles de la vista 3D.

## Decisiones

- **Una sola fuente de verdad.** El visor sigue usando las cajas del motor. La explosión se aplica al dibujar; el backend no se toca.
- **Desplazamiento entre módulos a lo largo de la pared.** Se suma a la posición del módulo (eje x en pared A, eje z en B y C) y no a sus coordenadas locales, porque en la pared B el eje local x apunta hacia −z.
- **Puertas.** La bisagra queda en el canto exterior y en la cara trasera de la hoja; un módulo de una hoja abre desde la izquierda. Es una convención de dibujo: el motor no define el lado de las bisagras.
- **Vista interior.** Oculta todo rol `front` (puertas y cajón), el zócalo y la encimera. El botón «Frentes» existente sigue funcionando por separado.
- **Piezas ocultas.** Las cajas de cajón y el tubo colgador no existen en 3D porque el motor no les asigna cajas (`visible=False`). No se explotan.
- **Portal del cliente.** No recibe controles. Las cotizaciones ya emitidas guardan geometría sin la marca `door`, y los snapshots son inmutables; con los valores por defecto el portal se ve igual.

## Riesgos conocidos

- Sin pruebas visuales en navegador en esta entrega (ver `tasks.md`).
- Con explosión alta, las piezas pueden salir del encuadre de cámara; el usuario puede acercar o alejar con la rueda.
- En la pared B, la encimera y los módulos se desplazan hacia +z; módulos de distintas paredes pueden cruzarse en la esquina mientras está explotada.

## Cambio posterior (2026-11-20)

La separación en alto y fondo ya no se mide desde el centro del módulo, sino desde su base y la pared, y la apertura de
puertas se limita según el espacio libre. Ver `.kiro/specs/cotas-y-colisiones-3d/design.md`.
