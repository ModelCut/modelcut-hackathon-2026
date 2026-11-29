# Requisitos: vista explotada 3D en ModelCut Emergent

Origen: integración para Kiroween de la vista explotada desarrollada en el proyecto Kiro original
(`Kiro/apps/web/src/features/diseno-3d/vista.ts`, decisión del 2026-11-18 en `Kiro/docs/pendientes-validacion.md`).
Nota: el repositorio Kiro no contiene `.kiro/specs`; solo `.kiro/steering`. Esta especificación se crea en Emergent.

## Alcance

Dentro: vista explotada, vista interior y apertura visual de puertas en el visor 3D del editor.
Fuera: motor de despiece, optimizador, cotizaciones, IA, backend, portal del cliente, selección de piezas con medidas,
reencuadre automático de cámara, piezas de cajón y tubo colgador en 3D (hoy no tienen cajas en el motor).

## Requisitos

1. **Separar y ensamblar.** Cuando el usuario está en la vista 3D del editor, el sistema debe ofrecer un control para separar
   las piezas de cada módulo (deslizador de 0 a 1 y botón «Separar piezas / Ensamblar»). Con 0 el resultado debe ser idéntico
   a la vista actual.
2. **Medidas intactas.** La vista explotada no debe cambiar el tamaño ni la cantidad de piezas, ni los datos del despiece,
   los costes, las cotizaciones o el plan de corte. Solo cambia dónde se dibuja cada pieza.
3. **Módulos vecinos.** En la vista explotada, los módulos contiguos de una misma pared deben separarse entre sí para que
   sus piezas no se mezclen.
4. **Vista interior.** El usuario debe poder ocultar puertas, frentes de cajón, zócalo y encimera para ver la estructura.
5. **Apertura de puertas.** El usuario debe poder abrir visualmente las puertas abatibles (100°) con la bisagra en el
   canto exterior. Los frentes de cajón no giran.
6. **Animación.** Los cambios se animan en 0,45 s y se aplican de inmediato si el sistema pide «reducir movimiento».
7. **Diseño de Emergent.** Los controles usan el estilo existente (píldoras blancas translúcidas, color `--mc-chestnut`),
   sin librerías nuevas. Los textos están en español.
8. **Compatibilidad.** El visor sigue sirviendo al portal del cliente sin cambios: las propiedades nuevas son opcionales y
   su valor por defecto reproduce el comportamiento anterior.
9. **Accesibilidad.** Los controles tienen nombre accesible y los botones de alternancia exponen `aria-pressed`.

## Criterios de aceptación

- Con explosión 0, interior apagado y puertas cerradas, cada caja se dibuja en la misma posición que antes.
- Para cualquier valor de explosión, apertura o vista interior, el tamaño de cada caja es el calculado por el motor.
- Con explosión 1, cada centro se aleja la mitad de su distancia al centro del módulo (factor 0,5).
- Con puertas abiertas, el borde libre de cada hoja sale hacia el frente (+Z) y las hojas de un módulo de dos puertas abren hacia afuera.
- Las pruebas de `frontend/src/lib/explodedView.test.mjs` y las 12 pruebas de `backend/tests/test_engine.py` pasan.
