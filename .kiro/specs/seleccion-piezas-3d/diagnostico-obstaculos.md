# Diagnóstico: obstáculos (columnas) y puertas que atraviesan paredes

Fecha: 2026-11-20. Solo diagnóstico y propuesta: no se cambió el motor.

## 1. Cómo se manejan hoy los obstáculos

**Datos** (`SpacePanel.jsx`): tipo, pared (A, B, C), «desde izquierda» (`x`), ancho, «desde suelo» (`y`) y alto
(vacío = altura total). No hay campo de **fondo** (profundidad) del obstáculo.

**Motor** (`backend/engine/project_calc.py`, líneas 77-81): para cada módulo y cada obstáculo comprueba si se cruzan sus
rangos en `x` y, si el obstáculo tiene alto, en altura. Si se cruzan, añade un aviso `obstacle` de nivel *warning*
(«coincide con … Verifica en obra»). Nada más.

Comprobado ejecutando la copia del motor con una columna de 200 mm en x = 700-900 sobre dos bajos de 800 contiguos
y un tercer bajo en la pared C:

| Pregunta | Resultado ejecutado |
|---|---|
| ¿Modifica la geometría de las piezas? | **No.** Medidas, cajas 3D y lista de piezas idénticas con y sin columna. |
| ¿Aparecen recortes en el despiece? | **No.** Las piezas no tienen ningún campo de recorte o muesca. |
| ¿Los considera el optimizador? | **No.** Mismo número de tableros (3); el optimizador solo trabaja con rectángulos. |
| ¿Bloquea la fabricación? | **No.** `fabricable` sigue en verdadero: el aviso es de nivel *warning*. |
| ¿Respeta la pared? | **No.** El módulo de la pared C también recibe el aviso (falso positivo): el motor no compara `wall`. |

**Visor 3D** (`Viewer3D.jsx`): dibuja solo `columna` y `viga` como cajas grises translúcidas, siempre sobre la pared A
(ignora `wall`) y con 250 mm de fondo fijos. La columna atraviesa visualmente las piezas sin cortarlas.

**2D** (`Elevation2D.jsx`): dibuja los obstáculos de la pared seleccionada como rectángulos superpuestos.

## 2. Qué haría falta para representar y fabricar muescas

Propuesta por capas, de menor a mayor esfuerzo.

1. **Datos del obstáculo.** Añadir `depth` (fondo desde la pared) y usar `wall` en todos los cálculos. Sin el fondo no se
   puede saber si una columna toca solo la parte trasera de un lateral o atraviesa todo el mueble.
2. **Intersección en el motor.** Para cada pieza, transformar el obstáculo a coordenadas del módulo (pared, `x`, elevación)
   y calcular la intersección caja-caja con cada caja de la pieza. Resultado por copia de pieza:
   `cutouts: [{ shape: "rect", u, v, w, h, through: true, corner: "trasera-inferior" }]`, en coordenadas de la cara de la
   pieza (`u` a lo largo de `length`, `v` a lo largo de `width`). Una columna que cruza dos o más piezas genera un recorte
   en cada una.
3. **Reglas y avisos.** Distinguir muesca de esquina (fabricable con sierra), muesca interior (requiere caladora o CNC)
   y pieza partida en dos (cuando el recorte la atraviesa). Avisos de error si la muesca deja una pieza sin apoyo o si el
   ancho restante es menor que un mínimo configurable. Valores pendientes de validar con un carpintero (el carpintero de referencia).
4. **Despiece.** Mostrar el recorte en `PartsPanel`, el CSV y las etiquetas: «Muesca 250 × 300 mm, esquina trasera
   inferior». Sumar el canto de los bordes nuevos expuestos a `edge_m` y añadir la operación a «Mecanizado».
5. **Optimizador.** Sin cambio en el área: el tablero se sigue cortando por el rectángulo envolvente (las muescas pequeñas
   no permiten aprovechar material en corte guillotina). Añadir la muesca como operación posterior en el plan de corte.
   Solo si la muesca es grande valdría la pena tratarla como pieza en L.
6. **3D.** Dibujar la pieza con muesca con `THREE.Shape` + `ExtrudeGeometry` (incluidos en three, sin dependencias nuevas)
   a partir de `cutouts`, en lugar de `boxGeometry`. Corregir de paso la pared y el fondo de los obstáculos.
7. **Fabricación.** Exportar el contorno de cada pieza con muescas a DXF (pendiente en el backlog) para CNC.
8. **Alternativas que no requieren muescas**, a ofrecer en el aviso: partir el módulo en dos a cada lado de la columna, o
   reducir el fondo del módulo delante de la columna (forro o tapa de ajuste).

Recomendación de orden: 1 y la corrección de la pared (pequeño y elimina falsos positivos), luego 2-4 con un tipo de
muesca rectangular de esquina, y después 5-7. Requiere decidir con el fundador si una pieza con muesca sin validar
debe bloquear `fabricable`.

## 3. Error: puertas que atraviesan paredes al abrirse

**Causa** (`frontend/src/lib/explodedView.js`, `placeBox`): la apertura es una convención visual de **100°** alrededor del
canto exterior, sin comprobar qué hay al lado. Pasados 90°, el borde libre de la hoja sale por detrás del plano de la
bisagra. Ejemplo con el clóset de referencia en x = 0 (pared lateral en x = 0): la puerta izquierda de 497 mm gira sobre
x = 1,5 mm, y a 100° su borde libre queda en x = 1,5 + 497 × cos 100° ≈ −84,8 mm, es decir, 85 mm dentro de la pared.
Pasa igual contra un módulo vecino (por ejemplo, una torre) o una columna, y en las paredes B y C.

**Relacionado:** la vista explotada aleja las piezas del centro del módulo en los tres ejes, así que el fondo se desplaza
hacia la pared trasera (z negativo) y el zócalo por debajo del suelo (y negativo). Con explosión 1, el fondo del clóset
queda unos 132 mm detrás de la pared.

**Propuesta (no implementada):** limitar el ángulo de cada hoja a 90° cuando el espacio libre al lado de la bisagra
(hasta la pared o el módulo vecino de la misma pared) sea menor que `ancho de hoja × sen 10°` (86 mm para una hoja de 497 mm); y en la vista
explotada no desplazar hacia −z ni −y (o desplazar todo el módulo hacia delante y arriba lo necesario).
