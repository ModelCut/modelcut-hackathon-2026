# Decisiones pendientes de validación (el carpintero de referencia)

Decisiones de fabricación que el motor v2 no toma por su cuenta. Mientras no haya respuesta, v2 aplica la opción marcada como **actual** y la deja documentada. Ninguna afecta a v1 ni a producción.

Cada respuesta se anota en la sección **Decisión**, con fecha.

---

## V1. ¿Se redondea a milímetros la altura de los entrepaños?

**Contexto.** En v2 los huecos entre entrepaños son exactamente iguales (corrección D05). Si el alto libre no se divide en milímetros enteros, las alturas tienen decimales. Kiro redondea el hueco hacia abajo y deja el sobrante en el hueco de arriba.

**Ejemplo:** clóset de 900 × 2100 × 560, tablero de 18, 3 entrepaños; alto libre 2010 mm, 4 huecos.

| Opción | Huecos (abajo → arriba) | Altura de los entrepaños |
|--------|-------------------------|--------------------------|
| A. Exacto (**actual en v2**) | 502,5 · 502,5 · 502,5 · 502,5 | 520,5 · 1041 · 1561,5 |
| B. Como Kiro: hueco entero hacia abajo, sobrante arriba | 502 · 502 · 502 · 504 | 520 · 1040 · 1560 |
| C. Redondear cada altura al milímetro más cercano | 503 · 502 · 503 · 502 | 521 · 1041 · 1562 |
| D. Entrepaños regulables en la retícula de perforación (sistema 32) | Desiguales, según la retícula | El agujero más cercano a la opción A; depende de dónde empiece la retícula (no calculado) |

**Consecuencia técnica.**
- No cambia el despiece, el corte, el optimizador ni la cotización. Solo cambia la posición (`y`) de los entrepaños, es decir, el 3D y en el futuro el plano de perforación.
- A y B difieren como máximo 1,5 mm por entrepaño en este ejemplo. Con B, el hueco superior es 2 mm más alto que los demás; en general, el sobrante es menor que 1 mm por cada hueco.
- D solo tiene sentido para entrepaños regulables, y anticipa los mecanizados (fase futura).
- En la paridad con Kiro, 3 comprobaciones (código P01) dependen de esta decisión: K1, E1 y E3.

**Pregunta concreta:** ¿cómo se calculan las alturas de los entrepaños fijos y de los regulables: A, B, C o D? ¿Es igual para los dos tipos?

**Decisión:** _pendiente_

---

## V2. Profundidad útil para correderas con fondo clavado detrás

**Contexto.** Con fondo clavado, v1 restaba el fondo dos veces también al comprobar si cabe la corredera. v2 usa la profundidad interior real: fondo del mueble − espesor del fondo (corrección D04, misma fórmula que los entrepaños).

**Ejemplo:** cajonera de 460 de fondo, fondo clavado de 3 mm, corredera de 457 mm.

| Opción | Profundidad útil | Resultado |
|--------|------------------|-----------|
| v1 (error) | 454 | "No cabe" (error, el proyecto deja de ser fabricable) |
| A. Interior completo (**actual en v2**) | 457 | Cabe justa, sin holgura detrás |
| B. Interior − holgura fija detrás (p. ej. 10 mm) | 447 | No cabe; se elige una corredera más corta |
| C. Según la ficha del fabricante (profundidad mínima de montaje de cada corredera) | Depende del modelo | Requiere el dato en el catálogo de herrajes |

**Consecuencia técnica.**
- Cambia solo el aviso de error `slide_depth`, y con él si el proyecto es fabricable.
- No cambia piezas ni medidas.
- Aparte de esto, `project_calc.py` ya elige la longitud de corredera con "fondo − 30 mm", sin mirar el tipo de fondo. Esa regla no se tocó.

**Pregunta concreta:** ¿cuánta holgura detrás de la corredera hay que dejar con fondo clavado: ninguna (A), una fija (B, ¿cuántos mm?) o la del fabricante (C)?

**Decisión:** _pendiente_

---

## V3. Entrepaños de la torre con nicho de electrodoméstico

**Contexto.** Error conocido de antes (no forma parte de D04–D06, no se corrigió). Los entrepaños de la torre se reparten en todo el alto del cuerpo e ignoran el nicho. En v2 los huecos ya son iguales, pero el segundo entrepaño sigue cayendo dentro del nicho.

**Ejemplo:** torre de 600 × 2100 con zócalo de 100, nicho de 600 mm desde 800 mm del cuerpo y 2 entrepaños. Las repisas del nicho quedan a y = 900 y 1500.

| Opción | Entrepaños (y) | Observación |
|--------|----------------|-------------|
| Hoy, v1 | 772,7 · 1427,3 | El segundo queda dentro del nicho |
| Hoy, v2 | 760,7 · 1421,3 | Igual, con huecos iguales |
| A. Solo debajo del nicho | Entre 118 y 900 | El hueco superior queda sin entrepaños |
| B. Solo encima del nicho | Entre 1518 y 2082 | El hueco inferior queda sin entrepaños |
| C. Repartidos por zona (parámetros "entrepaños abajo" y "entrepaños arriba") | Según los parámetros | Parámetro nuevo en la plantilla |

**Consecuencia técnica.**
- Cambia la posición de los entrepaños. Con C, cambia también el número de entrepaños por zona y la interfaz del módulo.
- El tamaño de cada entrepaño no cambia, así que el despiece y el precio solo cambian si cambia el número.
- **Desde la fase 3, v2 lo detecta como error** (`shelf_in_niche`): "Entrepaño(s) 2 dentro del nicho del electrodoméstico (de 900 a 1518 mm)". La torre con sus valores por defecto **no es fabricable en v2** hasta que se decida V3. v2 no mueve el entrepaño; solo lo bloquea. v1 no cambia.

**Pregunta concreta:** en una torre con nicho, ¿dónde van los entrepaños: A, B o C?

**Decisión:** _pendiente_

---

## V4. Hueco mínimo entre entrepaños

**Contexto.** v2 da error (`shelves_no_space`) solo cuando los entrepaños no caben físicamente: el hueco libre es 0 mm o menos. Un mueble con huecos de 1 mm se acepta, aunque no sirva para nada. Kiro aplica el mismo límite (0 mm da error, 1 mm se calcula).

**Ejemplo:** estante de 600 × 90 × 300 con 3 entrepaños de 18 mm.

| Opción | Huecos de 0 mm (alto 90) | Huecos de 1 mm (alto 94) | Huecos de 40 mm (alto 250) |
|--------|--------------------------|--------------------------|----------------------------|
| A. Solo error si no caben (**actual en v2**) | Error | Válido | Válido |
| B. Error por debajo de un mínimo (p. ej. 100 mm) | Error | Error | Error |
| C. Aviso (no bloquea) por debajo de un mínimo | Error | Aviso | Aviso |

**Consecuencia técnica.**
- Con B, más módulos pasan a no fabricables; con C, solo aparece un aviso.
- No cambia medidas ni piezas.
- El mínimo podría depender del uso (libros, ropa, cocina) o del sistema de soportes.

**Pregunta concreta:** ¿hay un hueco mínimo útil entre entrepaños? Si lo hay, ¿cuántos mm, y debe bloquear la fabricación (B) o solo avisar (C)?

**Decisión:** _pendiente_

---

## V5. Travesaños superiores en muebles poco profundos

**Contexto.** Los muebles con `top = rails` llevan dos travesaños de 100 mm (`rail_width`), uno delante y otro detrás. Si la profundidad útil es menor que 200 mm, se solapan. v2 lo detecta como interferencia. Por ejemplo, el caso B-L-fondo-120 (fondo de 120 con fondo clavado de 3 mm, 117 útiles) da "«Travesaño superior 1» y «Travesaño superior 2» se superponen (564 × 18 × 83 mm)".

| Opción | Fondo útil 117 mm | Fondo útil 200 mm |
|--------|-------------------|-------------------|
| A. Error (**actual en v2**) | Error, no fabricable | Válido (se tocan) |
| B. Reducir el ancho de los travesaños a la mitad del fondo útil | 2 × 58,5 mm | 2 × 100 mm |
| C. Un solo travesaño o techo completo por debajo de cierto fondo | 1 travesaño de 117 o techo | 2 × 100 mm |

**Consecuencia técnica.**
- B y C cambian piezas del despiece, el corte y el precio; A no cambia nada, solo bloquea.
- Solo afecta a muebles de menos de 200 mm útiles con travesaños, poco habituales en cocina.

**Pregunta concreta:** en un mueble con travesaños y menos de 200 mm de fondo útil, ¿qué se hace: A, B o C?

**Decisión:** _pendiente_

---

## V6. Uniones que pueden solaparse legítimamente

**Contexto.** La validación de interferencias de v2 solo acepta un solape: el fondo ranurado dentro de su ranura, hasta `groove_depth` (8 mm) y con el espesor del fondo. Dos caras que se tocan no cuentan como solape (tolerancia de 0,01 mm). Cualquier otro solape con volumen es un error.

Emergent no modela hoy otras uniones con penetración. Si en el futuro se añaden, cada una necesitará su regla, o v2 las marcará como error. Ejemplos:
- Entrepaños fijos en ranura o rebaje en el lateral.
- Fondo clavado en un rebaje del lateral en vez de por detrás.
- Travesaños encastrados.

| Opción | Consecuencia |
|--------|--------------|
| A. Solo la ranura del fondo (**actual en v2**) | Ningún falso positivo con las plantillas actuales (comprobado en 11 plantillas × 5 montajes × 5 juegos de medidas). Una unión nueva se marcará como error hasta definirla |
| B. Lista de uniones legítimas con su profundidad máxima (ranura, rebaje, encastre…) | Cada tipo de unión necesita un dato de profundidad aprobado |

**Pregunta concreta:** además de la ranura del fondo, ¿qué uniones con penetración usáis en taller, y con qué profundidad máxima?

**Decisión:** _pendiente_

---

> **V7 a V13 se añadieron en la auditoría de la fase 4** (`auditoria-pendientes-fase4.md`). Las reglas de Kiro que se citan son **provisionales y no validadas**: sirven como alternativa, no como referencia correcta.

## V7. Entrepaños fijos

**Contexto.** Todos los estantes de Emergent son regulables: 1 mm de holgura por lado, sobre soportes. Kiro tiene también entrepaños fijos: ancho interior completo, atornillados a los laterales. En su estante combina fijos abajo y regulables encima (RE-01, "supuesto"). Afecta a 10 comprobaciones de paridad (D07).

| Opción | Pieza | Herrajes | Ejemplo E1 (800 × 1800 × 300) |
|--------|-------|----------|-------------------------------|
| A. Solo regulables (**actual**) | 762 × largo útil | Soportes | 4 regulables de 762 |
| B. Fijos opcionales, el carpintero elige cuántos | Fijo: 764 (ancho interior) | Fijo: 2 uniones atornilladas; regulable: soportes | 1 fijo de 764 + 3 regulables de 762 |
| C. Fijos obligatorios en algunas plantillas (p. ej. biblioteca alta, para rigidez) | Igual que B | Igual que B | Según la regla que se fije |

**Consecuencia técnica.**
- B y C añaden un tipo de pieza y un parámetro.
- Cambian el despiece (2 mm por entrepaño), los herrajes (tornillos en vez de soportes) y el precio.
- También cambia el reparto: falta decidir dónde va el fijo (abajo, centro…).
- Hay que decidirlo antes de calcular los tornillos (V10).

**Pregunta concreta:** ¿Emergent debe ofrecer entrepaños fijos? Si es así, ¿en qué plantillas, en qué posición y unidos cómo?

**Decisión:** _pendiente_

---

## V8. Canto en el borde inferior visible de muebles elevados

**Contexto.** Emergent pone canto solo en el borde delantero de los laterales. En el mueble superior (`wall`, a 1450 mm del suelo) y en el suspendido de baño (`floating`, a 400 mm), el borde inferior del lateral se ve desde abajo. Kiro lo cantea en el baño suspendido (RB-06, "la elección del borde es un supuesto"). Afecta a 2 comprobaciones (D14).

| Opción | Lateral de B1 (500 × 447) | Canto por lateral |
|--------|---------------------------|-------------------|
| A. Solo borde delantero (**actual**) | Corte 500 × 446,55 | 500 mm |
| B. Delantero e inferior en muebles elevados (`wall`, `floating`) | Corte 499,55 × 446,55 | 500 + 447 mm (sobre la medida nominal, como hoy) |
| C. Delantero e inferior solo en baño (humedad) | Igual que B, solo en `floating` | Igual que B |

**Consecuencia técnica.**
- Con B o C cambia la medida de corte del lateral (−0,45 mm de largo con canto fino), los metros de canto y el precio del canto.
- No cambia el 3D.

**Pregunta concreta:** ¿se cantea el borde inferior de los laterales en muebles elevados? ¿En todos (B) o solo en baño (C)?

**Decisión:** _pendiente_

---

## V9. Espacio para sifón y tuberías en muebles de baño

**Contexto.** El mueble de baño de Emergent (`floating`) no reserva espacio para el desagüe. Kiro reserva los 250 mm superiores del interior sin entrepaños y 100 mm detrás de los entrepaños (RB-03). Kiro dice que "las medidas reservadas son un supuesto"; su fuente (F10) solo indica que el desagüe suele quedar a unos 500-600 mm del suelo. Además, `floating` trae **2 cajones por defecto**, y los cajones ocupan la misma zona que el sifón (Kiro no tiene cajones en baño). Afecta a 5 comprobaciones (D15).

| Opción | Entrepaño de B1 (600 × 500 × 450, suspendido) | Cajones |
|--------|----------------------------------------------|---------|
| A. Sin reserva (**actual**) | 562 × 427, y = 241 | Sin comprobar |
| B. Reserva fija configurable (Kiro: 250 mm arriba, 100 mm detrás) | 562 × 327, y = 116 | Sin cajones en la zona reservada, o error |
| C. Reserva según la posición real del desagüe (dato de obra) | Según el dato | Cajones recortados o en U alrededor del sifón |
| D. Sin reserva, con un aviso "verificar tuberías en obra" | 562 × 427 | Aviso |

**Consecuencia técnica.**
- B y C cambian la profundidad y la posición de los entrepaños, y pueden dar error si no caben.
- Los cajones en la zona del sifón necesitan una regla propia: prohibidos, más cortos o en U.
- El recorte del fondo para el desagüe no se puede calcular, porque el motor solo hace rectángulos.
- El reparto de entrepaños debe hacerse junto con V1 y V3 (un único mecanismo de zonas).

**Pregunta concreta:** en un mueble de baño, ¿qué espacio se reserva para el sifón y las tuberías (B, con qué medidas; C; o D)? ¿Se permiten cajones bajo el lavamanos, y de qué tipo?

**Decisión:** _pendiente_

---

## V10. Herrajes que Emergent no calcula

**Contexto.** Emergent solo cuenta bisagras, correderas, manillas y patas. Las piezas que ya genera necesitan más herrajes, pero las cantidades de Kiro son supuestos o interpretaciones. Afecta a 16 comprobaciones (D08).
- **Tornillos de unión.** Kiro aplica ⌈(fondo útil − 74) / 128⌉ + 1 por unión (distancias máximas de AWI/AWMAC, F3; "la fórmula es una interpretación"). Ejemplo: clóset K1, 50 tornillos.
- **Soportes de entrepaño regulable.** Kiro pone 4 por entrepaño (RC-06, supuesto).
- **Colgadores de mueble suspendido.** Kiro pone 1 par (F11: se venden por pares).
- **Anclajes antivuelco.** Kiro pone 2 por encima de 762 mm de alto (F15 da la altura; la cantidad es un supuesto). Kiro avisa de que no garantiza la seguridad.
- **Clips de zócalo.** Kiro pone 1 por pata delantera (RC-09, supuesto). Depende de V11.

**Mientras tanto (sin el carpintero de referencia):** se puede avisar en v2 con `herraje_pendiente` de que faltan, sin cantidades.

**Consecuencia técnica.**
- Cada herraje nuevo necesita un tipo en el catálogo, un conteo en el motor y una línea en la cotización: cambia el precio.
- Los tornillos dependen de V7, porque los fijos añaden uniones.

**Preguntas concretas:**
1. ¿Qué sistema de unión usáis (confirmat, minifix, tarugo, otro), y cuántos por unión o con qué separación?
2. ¿Cuántos soportes por entrepaño regulable? ¿Más en entrepaños largos?
3. ¿Qué colgadores y cuántos para un mueble suspendido?
4. ¿Cuándo es obligatorio anclar a la pared, y con cuántos anclajes?

**Decisión:** _pendiente_

---

## V11. Patas: número y patas vistas sin zócalo

**Contexto.** En Emergent, un mueble con `plinth > 0` lleva siempre 4 patas y un zócalo de tablero. Kiro pone 6 patas por encima de 1000 mm de ancho (RC-08: las 4 patas tienen fuente, el umbral es un supuesto). En el baño sobre patas, Kiro deja las patas a la vista, sin zócalo (RB-01, supuesto). Afecta a 4 comprobaciones (D09, D17).

| Opción | Mueble de 1300 mm | Mueble de baño sobre patas |
|--------|-------------------|----------------------------|
| A. Siempre 4 patas y zócalo (**actual**) | 4 patas | Zócalo de tablero |
| B. Patas según el ancho (¿umbral?) | 6 patas (con el umbral de Kiro) | — |
| C. Opción "patas vistas" sin zócalo | — | Sin pieza de zócalo |

**Consecuencia técnica.**
- B cambia el número de patas y de clips (V10) y el precio.
- C quita una pieza del despiece y del corte, y necesita un parámetro nuevo en las plantillas.

**Preguntas concretas:** ¿cuántas patas lleva un mueble según su ancho (o su peso)? ¿Hay muebles sobre patas vistas, sin zócalo?

**Decisión:** _pendiente_

---

## V12. Número de bisagras por puerta

**Contexto.** Emergent decide por el **alto** de la puerta: 2 hasta 900 mm, 3 hasta 1600, 4 hasta 2000, 5 por encima ("guía orientativa; verificar con el fabricante"). Kiro decide por el **ancho**: 2 hasta 600 mm, 3 por encima (RC-04, con fuente Blum F7, para puertas de 4 a 6 kg). Afecta a 2 comprobaciones (D10).

| Opción | Puerta de 716 × 647 (C3) | Puerta de 2000 × 450 |
|--------|--------------------------|----------------------|
| A. Por alto (**actual**) | 2 | 4 |
| B. Por ancho (Kiro) | 3 | 2 |
| C. El mayor de los dos | 3 | 4 |
| D. Según la ficha del fabricante de la bisagra (alto, ancho y peso) | Según la ficha | Según la ficha |

**Consecuencia técnica.**
- Cambia la cantidad de bisagras y el precio.
- Antes conviene corregir H3: el conteo actual depende de `params.doors` y puede dar 0.

**Pregunta concreta:** ¿cómo se decide el número de bisagras: A, B, C o D?

**Decisión:** _pendiente_

---

## V13. Luz máxima de entrepaño (aviso)

**Contexto.** Emergent avisa de que un estante puede flectar por encima de 1000 mm (o de 900 mm con tablero de 15 mm o menos). Kiro avisa por encima de 800 mm (R-08, con F4: dato para 19 mm y carga alta, "no comprobado para 15 o 18 mm"). Es solo un aviso, no bloquea. Afecta a 2 comprobaciones (D12).

| Opción | Entrepaño de 864 mm, 18 mm (K1, E3) |
|--------|-------------------------------------|
| A. 1000 mm (900 con ≤ 15 mm) (**actual**) | Sin aviso |
| B. 800 mm (Kiro) | Aviso |
| C. Según espesor y uso (tabla) | Según la tabla |

**Consecuencia técnica.** Solo cambia los avisos. No cambia piezas, medidas ni precio.

**Pregunta concreta:** ¿a partir de qué luz hay que avisar de que un entrepaño puede flectar, según el espesor?

**Decisión:** _pendiente_
