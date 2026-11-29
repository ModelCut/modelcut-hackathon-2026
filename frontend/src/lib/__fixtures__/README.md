# Datos de referencia del visor 3D

`reference-projects.json` es la salida del motor de despiece de Emergent (`backend/engine`, sin cambios) para tres
proyectos de ejemplo: clóset (2 módulos), cocina (bajo, cajonera, fregadero, superior y torre) y baño (suspendido y
estante). Solo contiene los campos que usa el visor 3D (`compute.modules[]` con sus piezas y cajas), sin precios.

Lo usan `explodedView.test.mjs` y `pieceInfo.test.mjs` para comprobar el visor con geometría real.
No lo importa la aplicación, así que no entra en la compilación.

Se generó el 2026-11-20 con el servidor simulado de pruebas (`%TEMP%\mc_mock\make_fixtures.py`), que llama a
`compute_project` sobre una copia del motor. Si el motor cambia, hay que regenerarlo. Los identificadores
de módulo y espacio son aleatorios y no significan nada.
