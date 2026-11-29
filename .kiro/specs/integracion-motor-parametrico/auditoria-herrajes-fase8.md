# Auditoría integral de herrajes (fase 8)

Fecha: 2026-11-21. **Solo lectura: no se modificó código, catálogos ni precios.** Las cifras salen de `%TEMP%\mc_p8_probe.py` (salida `mc_p8_probe.txt`). Los catálogos de ensayo usan precios y longitudes inventados para la prueba; no son datos de producto y no se proponen como tales.

> El mensaje de la fase llegó cortado en «Restricciones: No…». Se aplicaron las restricciones explícitas y las de fases anteriores: sin cambios en Kiro y sin despliegue.

## Clasificación

- **A:** error técnico corregible sin el carpintero de referencia.
- **B:** requiere validación de fabricación del carpintero de referencia.
- **C:** requiere datos reales del proveedor o fabricante.
- **D:** comportamiento correcto, sin cambios.

## Alcance de las pruebas

**462 cotizaciones**, cada una con un solo módulo para poder atribuir cada línea:
- 11 plantillas × 3 juegos de parámetros (completos, parciales `{"width": 700}`, `null`) × 7 catálogos × v1 y v2;
- más 6 variantes de la torre con nichos de 600, 1150 y 1180 mm.

| Catálogo de ensayo | Qué representa |
|--------------------|----------------|
| `completo` | Bisagra, corredera con fichas, manija y pata, todas con precio y asignadas por defecto |
| `seed` | Como `seed.py`: precio 0, `specs: {}`, sin pata por defecto |
| `vacio` | Sin herrajes en el catálogo ni por defecto |
| `fantasma` | Los ids por defecto no existen en el catálogo |
| `tipo_erroneo` | Bisagra y manija cruzadas en la asignación |
| `push` | "Sistema push" asignado en el lugar de la manija |
| `mismo_id` | El mismo herraje asignado como bisagra y como manija |

Para cada cotización se compara lo cotizado con lo que dicen las piezas del despiece:
- bisagras: regla por alto × copias de cada puerta;
- manijas: copias de los frentes;
- correderas: frentes de cajón;
- patas: 4 si hay zócalo.

> **Estado:** H8-01 y H8-02 corregidos en la fase 8B (`resultados-fase8b.md`). El resto sigue abierto.

## Resumen

| Clase | Hallazgos |
|-------|-----------|
| A | 6: H8-01 a H8-06 |
| B | 5: H8-07 a H8-11 (H8-07, H8-09 y H8-10 también necesitan datos C; H8-08 tiene además una parte A) |
| C | 3: H8-12 a H8-14 |
| D | 8 comportamientos correctos (§3) |

**Lo más grave: la cotización puede quedar incompleta sin ningún aviso.** Pasa en tres casos:
- un herraje asignado no existe en el catálogo (H8-01);
- un herraje tiene precio 0, que es el caso de **todos** los herrajes de `seed.py` (H8-02);
- las piezas necesitan herrajes que el motor no cuenta: soportes, fijaciones, suspensión. En v1 no se avisa de nada (H8-08).

**Fuera de esos casos, las cantidades cuadran.** En las 462 cotizaciones, bisagras, correderas y patas coinciden con el despiece. Las manijas también, salvo un caso de la torre (H8-04). No hay componentes contados dos veces, salvo configuración errónea (H8-06).

---

## 1. Hallazgos

| Id | Componente | Problema | Clase | Gravedad | Módulos afectados | Evidencia | Solución propuesta |
|----|-----------|----------|:-----:|:--------:|-------------------|-----------|--------------------|
| H8-01 | Bisagras, correderas, manijas | Un herraje asignado que no existe en el catálogo **desaparece sin aviso**. `project_calc.py` lo cuenta y luego lo salta al montar el resumen (`if not h: continue`). Las patas ya avisan desde la fase 6 | A | **Alta** | Todos los que tienen puertas o cajones (10 de 11 plantillas) | `fantasma`: 60 cotizaciones sin manijas, 48 sin bisagras y 18 sin correderas, sin ningún aviso | Aviso `hardware_not_in_catalog` (nivel warning) con el herraje, la cantidad y el módulo, como `legs_not_quoted`. Sin asignar sustituto |
| H8-02 | Todos | **Herraje con precio 0 sin aviso.** Los materiales sí avisan (`no_price`); los herrajes no. `seed.py` crea todos los herrajes con precio 0 | A | **Alta** | Todos, con el catálogo inicial | `seed`: 60 cotizaciones con manijas a 0, 48 con bisagras a 0 y 18 con correderas a 0, sin aviso. Afecta igual a las patas cuando se asignan | Aviso `no_price` para herrajes, igual que para materiales. No se asignan precios |
| H8-03 | Manijas | **Manija sin asignar, sin aviso.** Bisagras y correderas avisan (`no_hinge`, `no_slide`) y patas también (`legs_not_quoted`); las manijas no | A | Media | Todos los que tienen frentes | `vacio`: 60 cotizaciones sin manijas y sin aviso | Aviso `no_handle` como `no_hinge`. Ojo: un mueble con push o con tiradores mecanizados no lleva manija (ver H8-07) |
| H8-04 | Manijas | **Manijas contadas por parámetros, no por piezas.** `hardware.fronts` cuenta 2 puertas por columna en la torre con nicho, aunque la puerta superior no se genere (alto ≤ 50 mm). Las bisagras ya se cuentan por piezas desde la fase 6 | A | Baja | `tall` con nicho alto | Nicho de 1150 o 1180 mm: sin puerta superior, 2 frentes y **4 manijas** cotizadas. Con nicho de 600: 4 y 4 (correcto). v1 y v2 | Contar las manijas por las copias de las piezas de frente (`role == "front"`), como en H3 |
| H8-05 | Todos | **No se valida el tipo del herraje asignado.** Se puede asignar una manija como bisagra y se cotiza sin aviso | A | Baja | Todos | `tipo_erroneo`: 48 cotizaciones con manijas en lugar de bisagras y 60 al revés | Aviso cuando el tipo no corresponde a la clave. El push necesita una excepción o su propia clave (H8-07) |
| H8-06 | Todos | **El mismo herraje en dos claves** se suma en una sola línea sin aviso | A | Baja | Todos | `mismo_id`: 48 cotizaciones con bisagras + manijas sumadas en `hw:hg` | Lo cubre H8-05: el tipo no puede coincidir con dos claves distintas |
| H8-07 | Push | **El sistema push del catálogo no tiene sitio en el cálculo.** `seed.py` crea "Sistema push" (tipo `push`), pero no existe la clave `push`. Solo se cotiza si se asigna en el lugar de la manija, y entonces cuenta 1 por frente | B + C | Media | Todos los que tienen frentes | `push`: 60 cotizaciones con el push contado como manija (1 por frente) | Decidir si el push sustituye a la manija y cuántos lleva cada puerta o cajón: **regla de fabricación (B) y ficha del fabricante (C)**. Sin eso, no se puede calcular |
| H8-08 | Soportes, fijaciones, suspensión, fijación del fondo | **No se cuentan ni cotizan.** v2 avisa con `hardware_pending`, sin cantidades: 168 soportes, 231 fijaciones y 42 suspensiones en esta prueba. **v1 (producción) no avisa de nada** | B (cantidades) + A (aviso en v1) | **Alta** (v1) | Todas las plantillas con estantes, cuerpo y montaje elevado | v1: 0 avisos en 231 cotizaciones; v2: los avisos de arriba | Cantidades: V10 (el carpintero de referencia). **Sin el carpintero de referencia:** llevar el aviso `hardware_pending` de v2 a v1. Cambia los avisos de producción, así que necesita tu autorización |
| H8-09 | Tornillos y uniones | No hay tornillos, excéntricas, tarugos ni ningún elemento de unión | B + C | Media | Todas | Ningún herraje de unión en catálogo ni motor | Depende del sistema de unión (V10) y de las fichas del producto |
| H8-10 | Bisagras | La cantidad depende solo del alto de la puerta (`hinges_per_door`). No usa el ancho, el peso ni las fichas de la bisagra (la apertura, el tipo de puerta superpuesta y el espesor tampoco se comprueban) | B + C | Media | Todos con puertas | Regla "orientativa" en el código. Kiro usa el ancho (diferencia D10) | V12 (el carpintero de referencia) y fichas técnicas (C) |
| H8-11 | Patas | Siempre 4 por módulo con zócalo, sin importar el ancho ni el peso | B | Media | Muebles con zócalo | Kiro pone 6 por encima de 1000 mm (D09, supuesto) | V11 (el carpintero de referencia) |
| H8-12 | Correderas | **Unidad de venta sin dato.** Se cuenta 1 por cajón. El nombre del catálogo dice "(par)", pero nada lo comprueba. Si el producto se vende por unidad, la cotización queda a la mitad | C | Media | Todos con cajones | `seed.py`: "Corredera telescópica 450 mm (par)", `specs: {}` | Confirmar con el proveedor la unidad de venta; añadirla como dato del producto |
| H8-13 | Correderas | La corredera del catálogo inicial no tiene longitudes ni holgura: se usan los 450 mm y los 26 mm por defecto del motor. El mueble de baño por defecto no es fabricable | C | Alta (baño) | `floating` y cualquier mueble con menos de 463 mm de fondo y cajones | Fases 7 y 7B: `slide_depth` en `seed`, `vacio` y `fantasma` | S4: fichas reales de la corredera |
| H8-14 | Correderas | Las fichas solo admiten longitudes y holgura total. No hay carga máxima, tipo (parcial o total), cierre suave ni montaje (lateral o bajo cajón) | C | Baja | Todos con cajones | Esquema de `specs` en `project_calc.py` | Definir qué datos del fabricante se necesitan antes de validar la carga |

### Correderas incompatibles

Desde la fase 7B, la selección y la validación usan el mismo límite, y la corredera elegida siempre es del catálogo. En esta prueba, los únicos errores de profundidad fueron:
- `floating` con la corredera sin fichas: `seed`, `vacio` y `fantasma`, 3 cotizaciones por versión;
- con `completo` no hubo ninguno.

**Correcto (D)**, salvo la falta de datos (H8-13).

---

## 2. Verificación por componente

| Componente | ¿Se genera cuando corresponde? | ¿Cantidad correcta? | ¿En catálogo? | ¿Fichas suficientes? | ¿Compatible con el módulo? | ¿En el costo? | ¿Aviso si falta? | ¿Puede desaparecer sin aviso? |
|-----------|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Correderas | Sí, una por cajón | Sí, si la unidad es "par" (H8-12) | Sí | No (H8-13, H8-14) | Sí, se valida (7B) | Sí; precio 0 sin aviso (H8-02) | Sí, `no_slide` | **Sí**, si el id no existe (H8-01) |
| Bisagras | Sí, por puerta generada | Sí, según la regla actual (H8-10) | Sí | No se usan (H8-10) | No se comprueba | Sí; precio 0 sin aviso | Sí, `no_hinge` | **Sí** (H8-01) |
| Patas | Sí, con zócalo | 4 fijas (H8-11) | Sí, pero no por defecto | No | No se comprueba el alto del zócalo | Solo si se asignan | Sí, `legs_not_quoted` | No (desde la fase 6) |
| Soportes de entrepaño | No se cuentan | — | No | — | — | No | Solo v2 | **Sí, en v1** (H8-08) |
| Tornillos y uniones | No | — | No | — | — | No | Solo v2 (fijaciones) | **Sí, en v1** (H8-08, H8-09) |
| Suspensión | No se cuenta | — | No | — | — | No | Solo v2 | **Sí, en v1** (H8-08) |
| Fijación del fondo | No se cuenta | — | No | — | — | No | Solo v2, con fondo clavado | **Sí, en v1** (H8-08) |
| Manijas y tiradores | Sí, por frente | Sí, salvo la torre (H8-04) | Sí | — | — | Sí; precio 0 sin aviso | **No** (H8-03) | **Sí** (H8-01, H8-03) |
| Push | Solo en el lugar de la manija | 1 por frente, sin regla (H8-07) | Sí | No | — | Solo así | No | — |

---

## 3. Comportamientos correctos (D)

1. **Bisagras por puertas generadas** (fase 6): 0 diferencias con el despiece en 462 cotizaciones, también con parámetros parciales o nulos.
2. **Correderas:** cantidad igual a los frentes de cajón; longitud siempre del catálogo y dentro del fondo útil (7B); error si no cabe.
3. **Patas:** 4 cuando hay zócalo, iguales al despiece; aviso `legs_not_quoted` si no se cotizan.
4. **Avisos `no_hinge` y `no_slide`** cuando hay puertas o cajones y no hay herraje asignado.
5. **Parámetros `null` o parciales:** cotizan igual que con los valores de la plantilla (fases 6 y 7B).
6. **v2 avisa de herrajes pendientes sin inventar cantidades ni precios** (fase 5).
7. **Sin doble conteo** con una configuración correcta: cada clave suma por módulo y cada módulo se cuenta una vez.
8. **Las cotizaciones emitidas no cambian solas:** guardan su `snapshot` (fase 6).

---

## 4. Orden de corrección propuesto

| Paso | Hallazgos | Clase | Toca | Necesita |
|------|-----------|:-----:|------|----------|
| 1 | H8-01 (herraje inexistente) y H8-02 (precio 0), solo avisos | A | `project_calc.py` (cotización) | Tu autorización |
| 2 | H8-03 (aviso de manija), H8-04 (manijas por piezas), H8-05 y H8-06 (tipo del herraje) | A | `project_calc.py` | Tu autorización. Para H8-03 y H8-05, decidir cómo tratar el push (H8-07) |
| 3 | H8-08: aviso `hardware_pending` también en v1 | A | Motor (rama v1) o `project_calc.py`; cambia los avisos de producción | Tu autorización explícita |
| 4 | H8-12, H8-13, H8-14: unidad de venta, longitudes y fichas de correderas | C | Catálogo | Datos del proveedor |
| 5 | H8-07, H8-09, H8-10, H8-11: push, uniones, bisagras y patas | B + C | Motor y cotización | el carpintero de referencia (V10, V11, V12) y fichas |

**Dependencias:**
- H8-03 y H8-05 dependen de la decisión sobre el push (H8-07), para no avisar en falso en muebles sin manija.
- H8-02 solo avisa: los precios los pone la empresa en su catálogo.
- El paso 3 cambia los avisos de producción. Hasta ahora, `hardware_pending` solo existe en v2.

No se añadieron preguntas nuevas a `validaciones-carpintero.md`: V10 (herrajes que no se calculan), V11 (patas) y V12 (bisagras) ya cubren los puntos B. El push (H8-07) depende sobre todo del producto (C); si quieres, lo añado como pregunta al carpintero de referencia.
