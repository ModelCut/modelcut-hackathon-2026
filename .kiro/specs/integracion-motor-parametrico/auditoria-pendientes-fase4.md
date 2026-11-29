# Auditoría de las 58 diferencias pendientes en v2 (fase 4)

Fecha: 2026-11-19. **Solo lectura: no se modificó código** (ni v1, ni v2, ni pruebas, ni Kiro). Las cifras salen de ejecutar la paridad y el motor en memoria.

## Clasificación

- **A:** error técnico comprobable, corregible sin validación externa.
- **B:** decisión constructiva pendiente del carpintero de referencia.
- **C:** diferencia válida entre Kiro y Emergent que no necesita corrección.
- **D:** requiere investigación adicional.

## Criterio de evidencia

**Coincidir con Kiro no prueba nada.** Kiro declara todas sus reglas provisionales, "de demostración", con `aptoFabricacion: false` y ninguna validada por un carpintero (`Kiro/docs/reglas-provisionales.md`, cabecera y §4). Además, muchas son supuestos sin fuente:
- R-02, R-04, R-06, R-09 (cuerpo);
- RC-01, RC-02, RC-05, RC-06, RC-07, RC-09 y el umbral de RC-08 (cocina);
- RB-01, RB-03, RB-06 (baño);
- RE-01 y la cantidad de RE-04 (estante).

Solo algunas tienen fuente externa:
- F3, AWI/AWMAC: distancias máximas de 37 y 128 mm entre tornillos; la fórmula de cantidad es interpretación de Kiro.
- F7, Blum: bisagras por ancho de puerta.
- F13: sistema 32.
- F15: anclaje por encima de 762 mm.

Por eso:
- Solo es **A** lo que se demuestra con la geometría o con las reglas propias de Emergent (incoherencias internas).
- Toda regla de fabricación nueva, aunque Kiro la tenga, es **B**.

## Resumen

| Clase | Comprob. | Códigos |
|-------|---------:|---------|
| A | 3 | D13 (**corregido en v2, fase 5**) |
| B | 43 | D07 (10), D08 (16), D15 (5), P01 (2), D09 (3), D10 (2), D12-luz (2), D14 (2), D17 (1) |
| C | 12 | C01 (5), D07-clóset (4), D16 (1), D18 (1), D12-puerta (1) |
| D | 0 | — |
| **Total** | **58** | |

Además, la auditoría encontró **6 problemas fuera de la paridad** (ver §3): H1–H4 de clase A y H5–H6 de clase D. Son los que más rápido se pueden corregir sin el carpintero de referencia.

> **Estado tras la fase 5** (`resultados-fase5.md`):
> - **Corregidos en v2:** D13, H1 y H2.
> - **Aviso añadido:** `hardware_pending` (paso 3), sin cantidades; D08 sigue pendiente de V10.
> - **H3 y H4 cerrados en la fase 6** (`resultados-fase6.md`), en la cotización de producción.
> - **H5 diagnosticado en la fase 7** (`diagnostico-fase7.md`). **S1–S3 implementados en la fase 7B** (`resultados-fase7b.md`). Pendientes: S4 (datos de catálogo) y S5–S6 (el carpintero de referencia).
> - **Sigue abierto:** H6 (dentro de V9).
> - Paridad v2: 245/300, 55 pendientes (B 43, C 12).

---

## 1. Tabla de diferencias

| Código | Comprob. | Problema | Clase | Evidencia | Solución propuesta | Prioridad |
|--------|---------:|----------|:-----:|-----------|--------------------|:---------:|
| D13 | 3 | El travesaño delantero no lleva canto | **A** | Emergent pone canto delantero (`L1`) en todas las piezas del cuerpo con borde frontal: lateral, base, techo y estante (`parametric.py`). El travesaño delantero es la única excepción (`edges (0,0,0,0)`). El trasero no lo necesita. C1: corte 564 × 100 (debería ser 99,55), canto 0 (debería ser 564) | v2: canto `L1` en la copia delantera del travesaño. Hoy las dos copias son una sola pieza con `qty 2`, así que hay que separarlas en delantera y trasera | 1 |
| D07 | 10 | Emergent no tiene entrepaños fijos | **B** (V7) | Todos los estantes de Emergent son regulables: holgura 1 mm por lado, sin tornillos. En Kiro, el entrepaño fijo (RE-01) es un "supuesto" de orden y reparto. E1: falta la pieza (6 comprobaciones). Las otras 4 (cantidad, canto, x e y de los regulables) existen porque la prueba representa "1 fijo + 3 regulables" con 4 estantes regulables | Si se aprueba V7: tipo "fijo" con ancho interior completo, parámetro nuevo y uniones atornilladas. Después, revisar el reparto conjunto con V1 | 3 |
| D07 | 4 | Clóset K1: entrepaño de 864 (fijo) frente a 862 (regulable) | **C** | Es otra elección de construcción, no un error. Emergent hace regulables los estantes del clóset; Kiro los hace fijos (R-06, supuesto). Para un regulable, 862 es coherente con la holgura de Emergent | Ninguna. Se resolverá solo si V7 añade la opción fija y la prueba la usa | — |
| D08 | 16 | Faltan herrajes: tornillos de unión (8), clips de zócalo (3), soportes de entrepaño (3), colgadores (1), anclajes antivuelco (1) | **B** (V10) | Emergent solo cuenta bisagras, correderas, manillas y patas. Kiro: los tornillos usan distancias de F3, pero la fórmula es interpretación suya; los soportes (4 por entrepaño, RC-06) y los clips (RC-09) son supuestos; los colgadores (F11, se usan por pares) y el anclaje (F15) tienen fuente, pero la cantidad es un supuesto. **Hecho comprobable:** un entrepaño regulable necesita soportes y un mueble suspendido necesita colgarse; lo no comprobable es la cantidad | **Ya, sin el carpintero de referencia:** aviso `herraje_pendiente` en v2 (soportes en regulables, colgadores en suspendidos, fijación de uniones), sin inventar cantidades. **Con V10:** cantidades, catálogo de herrajes y cotización | 2 (aviso) / 4 (cantidades) |
| D15 | 5 | Baño: sin zona para el sifón ni hueco para tuberías detrás de los entrepaños | **B** (V9) | Kiro RB-03 reserva 250 mm arriba y 100 mm detrás: "las medidas reservadas son un supuesto" (F10 solo da la altura habitual del desagüe). B1: entrepaño 562 × 427 en y = 241 frente a 562 × 327 en y = 116. B-L-13: Kiro da error porque los entrepaños no caben bajo el sifón. B-L-fondo-120 pasa en v2 por otra regla (travesaños solapados) y sigue abierto | Con V9: zona reservada configurable. Después, reparto por zonas junto con V1 y V3 | 4 |
| P01 | 2 | Altura de entrepaños: hueco exacto frente a hueco entero hacia abajo | **B** (V1) | Kiro R-06: "supuesto sin fuente; solo afecta la posición en el 3D, no el corte". K1: 520,5 frente a 520; E3: 660,667 frente a 660. (Una tercera comprobación, E1 regulables y, tiene D07 + P01 y está contada en D07.) | Según V1. No cambia despiece ni precio | 5 |
| D09 | 3 | Siempre 4 patas; Kiro pone 6 por encima de 1000 mm | **B** (V11) | Kiro RC-08: 4 patas con fuente (F9), pero el umbral de 1000 mm es un **supuesto** | Según V11 | 4 |
| D17 | 1 | Un mueble sobre patas genera un zócalo de tablero | **B** (V11) | En Emergent, `plinth` es siempre zócalo + 4 patas. Kiro RB-01 pone el baño sobre patas vistas, sin zócalo ("supuesto"). Emergent no tiene forma de expresar "patas vistas" | Según V11: opción "patas vistas" (sin pieza de zócalo) | 4 |
| D10 | 2 | Bisagras por alto (Emergent) frente a por ancho (Kiro) | **B** (V12) | `hinges_per_door` de Emergent depende del alto ("guía orientativa; verificar con el fabricante"). Kiro RC-04 depende del ancho (F7, Blum: 2 hasta 600 mm). Las dos dimensiones influyen; ninguna regla está validada. C3: 4 frente a 6; puerta de 601: 2 frente a 3 | Según V12 (por ejemplo, el máximo de las dos reglas) | 4 |
| D12-luz | 2 | Aviso de luz de entrepaño: Emergent > 1000 mm (o > 900 con 15 mm); Kiro > 800 | **B** (V13) | Kiro R-08 usa F4 (19 mm con carga alta), "no comprobado para 15 o 18 mm". K1 y E3: 864 mm sin aviso en Emergent | Según V13. Solo es un aviso, no bloquea | 6 |
| D12-puerta | 1 | Aviso de puerta ancha: Emergent > 600; Kiro > 650 | **C** | Las dos cifras son coherentes con F7: con 2 bisagras hasta 600, con 3 hasta 650. El aviso de Emergent ("considera dividir") es una recomendación de diseño más prudente, no un error | Ninguna | — |
| D14 | 2 | Lateral de mueble suspendido sin canto en el borde inferior | **B** (V8) | Kiro RB-06: "la elección del borde es un supuesto". Emergent solo pone canto en el borde delantero (`L1`), también en el mueble superior (`wall`, a 1450 mm) y en el suspendido (`floating`, a 400 mm), cuyos bordes inferiores se ven desde abajo | Según V8 (afecta también a `wall`) | 5 |
| C01 | 5 | Zócalo: 98 frente a 100 mm de alto, canto frontal frente a sin canto, frente a 32 frente a 50 mm del cuerpo | **C** | Son convenciones de Emergent coherentes: 2 mm de holgura al suelo (`plinth − 2`), canto en la cara vista, y la cara del zócalo queda 50 mm detrás de la cara de las puertas (z = D − 32 frente a D + 18). Kiro RC-07 es un supuesto que mide los 50 mm desde el cuerpo | Ninguna. Conviene registrarlo como convención (código C) en la paridad cuando se vuelva a tocar el arnés | — |
| D16 | 1 | Metros de canto sobre la medida nominal (Emergent) o de corte (Kiro) | **C** | La longitud real depende del orden de aplicación en la enchapadora: si los bordes cortos se cantean primero, el canto largo cubre la nominal. Kiro tampoco modela el sobrante ("limitación", §3). La diferencia (16 mm por puerta, 0,6 %) queda dentro del 10 % de desperdicio de Emergent (`project_calc.py`) | Ninguna. Opcional: preguntarlo junto con V10 si se quiere afinar | — |
| D18 | 1 | Emergent rechaza un clóset de 55 mm de alto que Kiro calcula | **C** | El mínimo de Emergent (2 × espesor + 50 mm) es una protección de sentido común. Kiro reconoce que "no se valida que las medidas exteriores sean fabricables". Un cuerpo de 55 mm no es un mueble | Ninguna | — |

---

## 2. Puntos solicitados

### D07, entrepaños fijos

No es un error de Emergent: es una capacidad que no tiene. Hay que separar dos casos:
- **Clóset (4 comprobaciones), clase C:** Emergent eligió estantes regulables y su medida es coherente.
- **Estante E1 (10 comprobaciones), clase B:** Kiro combina fijos y regulables. Si Emergent quiere ofrecerlo, falta decidir si se ofrece, en qué plantillas, dónde va el fijo y cómo se une (V7).
  - Implementarlo después es mecánico: un tipo de pieza más, con ancho interior completo.
  - Afecta a D08 (los fijos llevan tornillos, no soportes) y a P01 (reparto conjunto).

### D08, herrajes faltantes

Es el grupo más grande (16) y el que más toca la cotización.
- **Comprobable:** las piezas que existen en Emergent necesitan esos herrajes. Un entrepaño regulable descansa en soportes, un mueble suspendido se cuelga y las uniones se fijan.
- **No comprobable:** ninguna cantidad. Las de Kiro son supuestos o interpretaciones.
- **Propuesta en dos pasos:**
  1. Sin el carpintero de referencia: un aviso `herraje_pendiente` en v2 que diga qué falta, sin cantidades, como hace Kiro con la fijación del fondo.
  2. Con V10: cantidades, tipos en el catálogo y cotización.

### D15, tuberías en baño

Las medidas reservadas (250 mm de sifón, 100 mm de tuberías) son supuestos de Kiro (RB-03). Hay que decidirlas con el carpintero de referencia (V9).

**Encontrado en esta auditoría (§3, H6):** la plantilla `floating` de Emergent trae por defecto 2 cajones, y Kiro no tiene cajones en baño. Cajones y sifón compiten por el mismo espacio. La pregunta V9 lo incluye.

### C01, zócalo

Es una diferencia válida (C). Las tres diferencias tienen explicación coherente en Emergent:
- **Alto:** 2 mm de holgura al suelo.
- **Canto:** en la cara vista.
- **Retranqueo:** 50 mm medidos desde la cara de las puertas.

Kiro mide el retranqueo desde el cuerpo y es un supuesto. No hay nada que corregir.

---

## 3. Problemas encontrados fuera de la paridad

Comprobados ejecutando el motor (v1 y v2 dan lo mismo en todos):

| Id | Problema | Clase | Evidencia | Solución propuesta | Toca | Prioridad |
|----|----------|:-----:|-----------|--------------------|------|:---------:|
| H1 | La puerta superior de la torre no tiene holgura arriba | **A** | La puerta superior llega a y = 2100 = alto del módulo (holgura 0). La puerta inferior sí deja `edge_gap` = 1,5 mm abajo. Incoherente con la regla propia | v2: restar `edge_gap` al alto de la puerta superior | `parametric.py` (v2) | 1 |
| H2 | Entre puerta y frente de cajón quedan 6 mm en vez de `door_gap` = 3 | **A** | Base 600 con 1 puerta y 1 cajón: la puerta acaba en 685,5 y el cajón empieza en 691,5. Se suman `edge_gap` del cajón (1,5), `door_gap` (3) y `edge_gap` de la puerta (1,5) | v2: que la separación entre frentes contiguos sea `door_gap`. Los 3 mm sobrantes los absorbe la puerta, que ya hoy toma el alto que deja la zona de cajones; los frentes de cajón no cambian | `parametric.py` (v2) | 1 |
| H3 | El número de bisagras depende de `params.doors` del módulo guardado | **A** | `project_calc.py`: `range(int(mod.get("params", {}).get("doors") or 0))`. Si el módulo guardado no trae `doors` (el motor usa el valor de la plantilla), salen 0 bisagras aunque haya puertas | Contar las copias reales de las piezas de puerta (`qty`) | `project_calc.py` (**cotización**) | 2 |
| H4 | Las patas se cuentan pero no se cotizan, y no se avisa | **A** | `seed.py`: existe el herraje "Pata niveladora plástica" (`leg`), pero `default_hardware` solo trae `hinge`, `slide` y `handle`. `project_calc.py` solo avisa si falta bisagra o corredera | Avisar también cuando falta la pata. Decidir con el fundador si se añade la pata a los herrajes por defecto (dato de catálogo, no regla constructiva) | `project_calc.py` (**cotización**), `seed.py` | 2 |
| H5 | El mueble suspendido por defecto no es fabricable | **D** | `floating` por defecto: "Corredera de 450 mm no cabe en profundidad útil 447 mm" (v1 y v2). `project_calc.py` elige una corredera más corta (fondo − 30 mm) solo si el herraje tiene fichas técnicas; la corredera del catálogo inicial no las tiene | Investigar las longitudes reales de corredera del catálogo y la holgura de V2 antes de cambiar nada | Catálogo, `project_calc.py` | 3 |
| H6 | Cajones del mueble de baño frente a sifón y tuberías | **D** (en V9) | `floating` trae 2 cajones por defecto; Kiro no tiene cajones en baño y reserva la zona del sifón. No se comprueba ningún conflicto | Incluido en V9 | — | 4 |

Errores ya registrados fuera del motor y del alcance de estas fases: la continuidad de veta horizontal (optimizador), `cuts_estimate` ficticio (optimizador) y los obstáculos tratados solo como aviso (`project_calc.py`).

---

## 4. Dependencias

| Corrección | Depende de | Motivo |
|------------|-----------|--------|
| Cantidades de D08 (tornillos) | V7 (D07) | Cada entrepaño fijo añade 2 uniones atornilladas; los regulables no |
| Cantidades de D08 (soportes) | V7 | Solo los regulables llevan soportes |
| Cantidades de D08 (clips de zócalo) | V11 (D09, D17) | Kiro pone un clip por pata delantera; depende de cuántas patas haya y de si hay zócalo |
| Cualquier herraje nuevo de D08 en el precio | Catálogo de herrajes + `project_calc.py` + `pricing.py` | Cambia la cotización (fase 6, compatibilidad) |
| D10 (regla de bisagras) | H3 | Si el conteo base está mal, cambiar la regla no basta |
| Reparto de entrepaños | V1 + V3 + V9 (+ V7) | Las cuatro cosas mueven entrepaños: redondeo, nicho de la torre, zona del sifón y fijos/regulables. **Conviene un único mecanismo de "zonas" de reparto**, implementado una vez y después de las cuatro decisiones, para no rehacerlo |
| H5 (corredera del suspendido) | V2 + datos del catálogo | La holgura detrás de la corredera decide qué longitud cabe |
| D14 (canto inferior) | V8 | También afecta al mueble superior `wall` |
| Activación de v2 | Columnas de medida terminada en CSV e interfaz (tarea 1.4), V3 (la torre está bloqueada) | — |

---

## 5. Orden de implementación propuesto

| Paso | Qué | Clase | Seguridad | Impacto | Dificultad | ¿Necesita el carpintero de referencia? |
|------|-----|:-----:|-----------|---------|-----------|:------------------:|
| 1 | H1 holgura de la puerta superior, H2 separación entre puerta y cajón, D13 canto del travesaño delantero, todo en v2 | A | Alta: solo v2, v1 idéntica, paridad y pruebas existentes | Medio: medidas de frentes y metros de canto | Baja | No |
| 2 | H3 conteo de bisagras por piezas y H4 aviso de patas sin herraje | A | Media: toca `project_calc.py` (cotización); necesita tu autorización explícita | Medio: precio correcto | Baja | No (H4: decidir el herraje por defecto contigo) |
| 3 | Aviso `herraje_pendiente` en v2 para soportes, colgadores y fijación de uniones | A (aviso, sin cantidades) | Alta: solo informa | Bajo: la cotización avisa de que está incompleta | Baja | No |
| 4 | Investigar H5 (correderas del catálogo) | D | Sin cambios de código | — | Baja | Parcial (V2) |
| 5 | Después de V7, V10, V11 y V12: entrepaños fijos, cantidades de herrajes, patas, clips y bisagras | B | Media: cambia piezas y cotización | Alto | Media | **Sí** |
| 6 | Después de V1, V3 y V9: un solo mecanismo de reparto por zonas (redondeo, nicho, sifón) | B | Media | Medio | Media | **Sí** |
| 7 | Después de V8 y V13: canto inferior de los muebles elevados, umbral de luz | B | Alta | Bajo | Baja | **Sí** |
| 8 | Registrar C01, D16, D18 y el umbral de puerta como diferencias válidas (código C) en el arnés de paridad | C | Alta: solo pruebas | Ninguno en el motor | Baja | No |

---

## Anexo: las 58 comprobaciones

| Comprobación | Código | Clase |
|--------------|--------|:-----:|
| K1 entrepaño sol, corte, terminada, canto (4) | D07 | C |
| K1 entrepaño y | P01 | B |
| K1, K2, K3 tornillos (3) | D08 | B |
| K1 aviso de luz | D12 | B |
| K-L-55 error | D18 | C |
| C1 travesaño delantero corte, canto (2) | D13 | A |
| C1 puerta canto | D16 | C |
| C1 zócalo sol, corte, terminada, canto, pos (5) | C01 | C |
| C1 tornillos, clips, soportes (3) | D08 | B |
| C2 clips | D08 | B |
| C3 bisagras | D10 | B |
| C3 patas | D09 | B |
| C3 clips | D08 | B |
| C3 aviso de ancho de puerta | D12 | C |
| C-L-puerta-601 bisagras | D10 | B |
| C-L-patas-1001 patas | D09 | B |
| B1 lateral corte, canto (2) | D14 | B |
| B1 travesaño delantero corte | D13 | A |
| B1 entrepaño sol, corte, terminada, pos (4) | D15 | B |
| B1 tornillos, colgadores, soportes (3) | D08 | B |
| B2 piezas sobrantes | D17 | B |
| B3 patas | D09 | B |
| B-L-13 error | D15 | B |
| E1 entrepaño fijo: existe, cantidad, sol, corte, canto, pos (6) | D07 | B |
| E1 regulables cantidad, canto, x (3) | D07 | B |
| E1 regulables y | D07 + P01 | B |
| E1 tornillos, soportes, anclajes (3) | D08 | B |
| E2 tornillos | D08 | B |
| E3 entrepaño fijo y | P01 | B |
| E3 tornillos | D08 | B |
| E3 aviso de luz | D12 | B |

Total: A 3 · B 43 · C 12 · D 0 = 58.
