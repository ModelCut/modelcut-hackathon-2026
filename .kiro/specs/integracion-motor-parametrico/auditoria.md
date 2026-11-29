# Auditoría: motor paramétrico de Kiro frente al motor de Emergent

> Solo lectura. No se modificó Kiro ni Emergent. Las cifras de Emergent salen de ejecutar `build_module` en una copia del motor (`%TEMP%\mc_verify\engine`, script `%TEMP%\mc_verify\compare_kiro.py`, salida `%TEMP%\mc_compare_kiro.txt`). Las cifras de Kiro salen de `Kiro/docs/architecture/motor-despiece.md` §5, que son los valores exactos que comprueban sus pruebas `packages/despiece/src/motor*.test.ts`. No se ejecutó vitest en Kiro para no escribir cachés en su carpeta.

---

## Fase 1. Motor de Kiro

### Archivos

| Archivo | Función |
|---------|---------|
| `packages/despiece/src/motor.ts` | `calcularDespieceModulo({ moduloInstanciaId, definicion, parametros, materiales })` → resultado o lista de errores |
| `packages/despiece/src/evaluador.ts` | Intérprete de expresiones JSON (árbol de nodos) |
| `packages/despiece/src/fraccion.ts` | Aritmética racional exacta |
| `packages/modulos/src/decimal.ts` | Decimales exactos de 3 cifras; rechaza más con `precision_excedida` |
| `packages/modulos/src/catalogo/*.v2.json` | Definiciones de módulo: parámetros, reglas, plantillas de piezas, cantos, posiciones, herrajes |
| `packages/modulos/src/{definicion,resultado,validacion-*}.ts` | Contratos (esquemas) de definición, parámetros y resultado |

Pruebas existentes (conteo de `it`/`test` por archivo): despiece 108 (motor 27, cocina 30, baño 21, estante 23, fracción 7); módulos 144.

### Módulos con despiece (4, todos `aptoFabricacion: false`)

| Módulo | Parámetros | Piezas | Herrajes |
|--------|-----------|--------|----------|
| `closet-cuerpo` v2 | ancho, alto, profundidad, num_entrepanos | lateral, techo, piso, entrepaño (fijo), fondo | tornillos_union |
| `cocina-bajo-puerta` v2 | + alto_zocalo, num_puertas | lateral, piso, travesaño delantero y trasero, entrepaño móvil, fondo, puerta, zócalo | tornillos, bisagras, manillas, patas, clips de zócalo, soportes |
| `bano-bajo-puerta` v2 | + alto_patas (0 = suspendido), num_puertas | lateral, piso, travesaños, entrepaño (detrás de tuberías), fondo, puerta | tornillos, bisagras, manillas, patas, colgadores, soportes |
| `estante-simple` v2 | num_entrepanos_fijos, num_entrepanos_regulables | lateral, techo, piso, entrepaño fijo, entrepaño regulable, fondo | tornillos, soportes, anclajes antivuelco |

### Cómo calcula

- **Dimensiones:** el alto es el del cuerpo; el zócalo o las patas son un parámetro aparte (cocina C1: cuerpo 720 + zócalo 100).
- **Espesores:** vienen del material asignado a cada rol (estructura, fondo, puertas, zócalo), con decimales exactos.
- **Montaje:** laterales de alto completo, techo/piso/entrepaños entre laterales. Fondo **clavado detrás** de todo el ancho y alto; los laterales tienen profundidad − espesor del fondo.
- **Entrepaños:** fijos de ancho interior completo (atornillados), regulables con 1 mm de holgura por lado. Reparto en huecos enteros iguales que descuentan el espesor de los entrepaños; el sobrante queda arriba.
- **Puertas:** holgura de 2 mm perimetral y entre puertas. Bisagras por ancho: 2 hasta 600 mm, 3 por encima. Advertencia de ancho por encima de 650 mm.
- **Gavetas/cajones:** **no existen** (ninguna coincidencia de `cajon`, `gaveta` ni `corredera` en `packages/` ni en el catálogo).
- **Cantos:** por borde (`largo_1`, `largo_2`, `ancho_1`, `ancho_2`), cada uno con su material de canto y su grosor. `descuentaEnCorte` configurable. Tres medidas: solicitada, de corte y terminada real prevista. Metros de canto sobre la medida de corte.
- **Veta:** por pieza, `largo` o `indiferente`. No hay continuidad de veta entre frentes.
- **Posición:** una posición (x, y, z) por copia, origen abajo-izquierda-atrás.
- **Reglas de ensamblaje:** tornillos por unión con 37 mm al borde y 128 mm de paso máximo (AWI/AWMAC): ⌈(prof − 74)/128⌉ + 1. Patas 4, o 6 por encima de 1000 mm. Clips de zócalo, soportes 4 por entrepaño regulable, 2 anclajes antivuelco en el estante cuando el alto supera el largo del entrepaño (E1: 1800 > 762).
- **Validaciones:** estructura de la definición, parámetros, materiales, precisión; `error_geometria_*` detiene el cálculo; `advertencia_*` (luz de entrepaño > 800, estabilidad, ambiente húmedo…); `herraje_pendiente_*` (fijación del fondo, tapas de tornillo…).
- **Exportación y optimización:** **no existen.** No hay CSV, DXF ni optimizador de cortes (grep vacío). Tampoco hay cotización ni mecanizados ni recortes de piezas (motor-despiece.md §6).

---

## Fase 2. Motor de Emergent

| Aspecto | Implementación |
|---------|----------------|
| Módulos | 11 plantillas en `parametric.py` (`base`, `base_drawers`, `sink`, `corner`, `wall`, `tall`, `open`, `closet`, `shoe`, `floating`, `custom`). Todas usan el mismo código; solo cambian los valores por defecto |
| Piezas | Lateral, base, techo o 2 travesaños, fondo, estantes, puertas, frentes de cajón, caja de cajón (laterales, frente/trasera, fondo), repisas de nicho, zócalo, barra de colgar (accesorio) |
| Dimensiones | `height` incluye el zócalo (`Hc = height − plinth`) |
| Montaje | `assembly` between/over; `back_mount` groove (por defecto)/overlay/none |
| Cantos | Banderas 0/1 por borde `L1 L2 W1 W2`; un solo material de canto por pieza (`edge_front` en frentes, `edge` en el resto); descuento con un grosor global 0,45 y desactivado por defecto. Los cantos del catálogo sí tienen `thickness` (`seed.py`: frentes con "Canto PVC Blanco 2 mm"), pero el motor no lo lee, así que una puerta con canto de 2 mm descontaría 0,45 |
| Medidas | `length`/`width` y `cut_length`/`cut_width`, floats redondeados a 0,1 |
| 3D | `boxes` `[x, y, z, w, h, d]` por pieza, sin redondear; el visor las dibuja directamente |
| Herrajes | `hardware` = puertas, alturas de puerta, cajones, frentes, patas; bisagras por **alto** de puerta (`hinges_per_door`). Sin tornillos, clips ni soportes |
| Optimización | Guillotina (`optimizer.py`, `best_of`), corte de sierra 4 mm, refilado 10 mm, respeta veta |
| Cotización | `pricing.py` sobre tableros, canto con 10 % de desperdicio, herrajes y mano de obra |
| Exportación | CSV de despiece (`/projects/{pid}/export/parts.csv`), etiquetas y PDF de cotización |

---

## Comparación numérica con módulos idénticos

Mismos materiales que Kiro: estructura 18, fondo 3, frentes 18. Emergent se ejecutó con sus reglas por defecto y con `back_mount=overlay` + `edge_deduct_cut=True` (el montaje más parecido a Kiro).

### Clóset 900 × 2100 × 560, 3 entrepaños (Kiro caso 1)

| Pieza | Kiro (sol. / corte) | Emergent por defecto | Emergent overlay + descuento |
|-------|---------------------|----------------------|------------------------------|
| Lateral ×2 | 2100 × 557 / 2100 × 556,55 | 2100 × 560 / igual | 2100 × 557 / 2100 × **556,5** |
| Techo, piso | 864 × 557 / 864 × 556,55 | 864 × 560 | 864 × 557 / 864 × 556,5 |
| Entrepaño ×3 | **864** × 557 (fijo) | 862 × 527 | 862 × **534** |
| Altura entrepaños (y) | 520, 1040, 1560 | 534, 1050, 1566 | 534, 1050, 1566 |
| Fondo | 2100 × 900 | 2078 × 878 (ranurado) | 2100 × 900 |
| Tornillos | 50 | — | — |
| Advertencias | luz 864 > 800, 2 herrajes pendientes | ninguna | ninguna |

### Cocina 600 × 720 (+ zócalo 100) × 560, 1 puerta, 1 entrepaño (Kiro C1; Emergent `height=820`)

| Pieza | Kiro | Emergent overlay + descuento |
|-------|------|------------------------------|
| Lateral ×2 | 720 × 557 / 720 × 556,55, y=100 | 720 × 557 / 720 × 556,5, y=100 |
| Piso | 564 × 557 | 564 × 557 |
| Travesaño delantero | 564 × 100, canto delantero, corte 99,55 | 564 × 100, sin canto |
| Entrepaño | 562 × **537**, y=451 | 562 × **534**, y=460 |
| Puerta | **716 × 596**, corte 712 × 592 (canto 2 mm) | **717 × 597**, corte 716,1 × 596,1 (canto 0,45) |
| Zócalo | 600 × 100, z = 492 | 600 × **98**, z = 510 |
| Fondo | 720 × 600 | 720 × 600 |
| Herrajes | 18 tornillos, 2 bisagras, 1 manilla, 4 patas, 2 clips, 4 soportes | 2 bisagras (por alto), 1 manilla, 4 patas |

### Baño 600 × 500 × 450 suspendido, 1 puerta, 1 entrepaño (Kiro B1; Emergent `floating`)

| Pieza | Kiro | Emergent overlay + descuento |
|-------|------|------------------------------|
| Lateral | 500 × 447, canto delantero **e inferior** | 500 × 447, canto delantero |
| Cierre superior | 2 travesaños de 100 (lavamanos) | techo completo 564 × 447 |
| Entrepaño | 562 × **327** (deja 100 mm para tuberías), y=116 | 562 × 424, y=250 |
| Puerta | 496 × 596 | 497 × 597 |
| Herrajes | 16 tornillos, 2 bisagras, 2 colgadores, 4 soportes | 2 bisagras |

### Estante 800 × 1800 × 300 (Kiro E1: 1 fijo + 3 regulables; Emergent: 4 estantes)

| Pieza | Kiro | Emergent overlay + descuento |
|-------|------|------------------------------|
| Lateral, techo, piso | 1800 × 297 / 764 × 297 | iguales (corte 296,6 en vez de 296,55) |
| Entrepaño fijo | 764 × 297, y=356 | no existe el tipo |
| Regulables | 762 × 297, y=712, 1068, 1424 | 762 × **274**, y=370,8, 723,6, 1076,4, 1429,2 |
| Herrajes | 18 tornillos, 12 soportes, 2 anclajes | ninguno |
| Advertencias | estabilidad (1800 > 750) | ninguna |

### Lo que coincide

Ancho interior, laterales, techo, piso y fondo clavado coinciden al milímetro cuando Emergent usa `overlay`. Los dos motores usan milímetros y el mismo origen (abajo, izquierda, atrás).

### Errores de Emergent confirmados en esta comparación (nuevos)

1. **Fondo descontado dos veces en los entrepaños con `overlay`:** `sd = side_depth − back_space − setback`, y `side_depth` ya restó el fondo. 534 en vez de 537 (`parametric.py`, bloque *Shelves*).
2. **Reparto de entrepaños desigual:** `step = (Hc − 2t)/(n+1)` no descuenta el espesor de los entrepaños. En el clóset el primer hueco mide 516 y los siguientes 498. Además da alturas no enteras (370,8).
3. **Pérdida de precisión:** `round(556.55, 1)` en float da 556,5. Kiro conserva 556,55.

Se mantienen los errores de auditorías anteriores: grosor de canto global 0,45; descuento desactivado por defecto; segundo estante de la torre dentro del nicho; hueco de 6 mm entre puerta y cajón; puerta superior de la torre sin holgura; fondo `overlay` desplazado en 3D (laterales en z=0 en vez de z=3, deja 3 mm entre cuerpo y puerta); corredera de `floating` que no cabe (450 > 447); bisagras que dependen de `params.doors`; patas sin cotizar; continuidad de veta horizontal; `cuts_estimate` ficticio; sin tornillos ni mecanizados; obstáculos solo como aviso; cajas 3D sin redondear.

---

## Fase 3. Tabla comparativa

| Funcionalidad | Kiro | Emergent | Más completa | Riesgo de integrar | Recomendación |
|---------------|------|----------|--------------|--------------------|---------------|
| Aritmética exacta | Racionales + decimal 3 cifras | float, redondeo 0,1 | Kiro | Bajo (interno) | Portar: `Decimal` en Python |
| Tres medidas (sol./corte/terminada) | Sí | Dos (sin terminada) | Kiro | Bajo: se añade un campo | Portar, añadiendo `finished_length/width` |
| Grosor de canto por borde y material | Sí | Global 0,45, un material por pieza | Kiro | Medio: toca catálogo de cantos y CSV | Portar; leer grosor del canto asignado |
| Descuento de canto en corte | Configurable, activo | Configurable, inactivo | Kiro | Medio: cambia cortes de proyectos guardados | Portar con `engine_version` |
| Reparto de entrepaños | Huecos iguales enteros | Desigual | Kiro | Bajo | Portar la fórmula |
| Entrepaño fijo vs regulable | Sí | Solo regulable | Kiro | Medio: nuevo parámetro | Portar como parámetro opcional |
| Montaje del fondo | Clavado detrás | Ranurado (defecto), clavado, sin fondo | Emergent | — | Conservar Emergent; corregir `overlay` con los valores de Kiro |
| Holguras de puerta | 2 mm | 1,5 borde / 3 entre puertas | Equivalentes (convención) | Bajo | Mantener la regla configurable de Emergent; usar 2/2 solo en pruebas de paridad |
| Bisagras | Por ancho (≤600: 2) | Por alto (≤900: 2…) | Ninguna sola | Bajo | Combinar: máximo de ambas reglas |
| Tornillos de unión | Regla AWI 37/128 | No | Kiro | Bajo: herraje nuevo | Portar |
| Patas, clips, soportes, colgadores, anclajes | Sí | Solo patas (sin cotizar) | Kiro | Bajo | Portar y cotizar |
| Advertencias / errores / pendientes con código | Sí, configurables | Pocos avisos fijos | Kiro | Bajo | Portar los prefijos |
| Cajones | No | Sí (frentes y caja) | Emergent | — | Conservar Emergent; corregir hueco de 6 mm y corredera |
| Nicho de electrodoméstico, barra de colgar | No | Sí | Emergent | — | Conservar; corregir el estante dentro del nicho |
| Continuidad de veta en frentes | No | Sí (con error horizontal) | Emergent | — | Conservar y corregir |
| Travesaños, cantos de travesaño | Sí, con canto | Sí, sin canto | Kiro | Bajo | Portar canto delantero |
| Baño: entrepaño tras tuberías, canto inferior | Sí | No | Kiro | Bajo | Portar como regla del módulo `floating` |
| Reglas como datos (JSON) | Sí, versionadas | Código Python | Kiro | **Alto**: reescribir el motor | No portar ahora (ver diseño) |
| Optimizador | No | Sí | Emergent | — | Conservar sin cambios |
| Cotización | No | Sí | Emergent | — | Conservar; añadir herrajes nuevos |
| Exportación | No | CSV, etiquetas, PDF | Emergent | — | Conservar; añadir columnas de medida terminada |
| Mecanizados, recortes | No | No | — | — | Fuera de alcance |

### Incompatibilidades

**Estructuras de datos**
- Kiro: resultado con piezas en español (`largo`, `ancho`, `corte`, `terminada`, `cantos[]` con material y longitud, `posiciones[]`). Emergent: `length`, `width`, `cut_*`, `edges{L1..W2}` como 0/1, `boxes[]` con tamaño incluido.
- Kiro identifica módulos por código y versión de definición; Emergent por `template` sin versión.
- Kiro no tiene `role` ni `grain_group`; Emergent los usa en el optimizador y el visor.

**Unidades y convenciones**
- Ambos en milímetros, mismo origen. Kiro usa decimales exactos de 3 cifras; Emergent float a 0,1.
- **Alto:** Kiro excluye el zócalo (cuerpo 720 + 100); Emergent lo incluye (820). Un adaptador debe convertir.
- Veta: Kiro `largo`/`indiferente`; Emergent `length`/`width`/`none`.
- Profundidad: Kiro siempre resta el fondo de los laterales; Emergent solo con `overlay`.

**Reglas de fabricación**
- Fondo ranurado (Emergent) frente a clavado (Kiro): piezas y medidas distintas, ambas válidas.
- Holguras de puerta 1,5/3 frente a 2/2.
- Zócalo: Kiro 100 de alto retranqueado 50 desde la cara del cuerpo; Emergent 98 (2 mm de holgura al piso) con el frente a 32 mm.
- Bisagras por alto frente a por ancho.
- Entrepaño de clóset: Kiro lo hace fijo (864, con tornillos); Emergent regulable (862).

---

## Riesgos principales

1. **Cambiar medidas de proyectos ya cotizados.** Activar el descuento de canto o el nuevo reparto cambia cortes y precios. Mitigación: `engine_version` guardada por proyecto y recálculo solo cuando el usuario lo pida.
2. **Romper el optimizador o la cotización** si cambian nombres de campos. Mitigación: añadir campos, no renombrar.
3. **Desalinear 3D y despiece** si las `boxes` no se derivan de las mismas medidas. Mitigación: las cajas salen de las medidas terminadas exactas, y una prueba comprueba la coincidencia.
4. **Reglas de Kiro provisionales** (`aptoFabricacion: false`, sin validación de carpinteros). Mitigación: tratarlas como referencia de cálculo, no como verdad de fabricación; mantener las reglas configurables.
5. **Pérdida de funciones de Emergent** (cajones, nicho, barra, veta continua) si se sustituye el motor entero. Mitigación: evolucionar el motor de Emergent en lugar de sustituirlo.
