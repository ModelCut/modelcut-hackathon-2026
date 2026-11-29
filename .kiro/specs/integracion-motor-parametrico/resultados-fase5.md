# Resultados de la fase 5 — correcciones técnicas seguras (motor v2)

Fecha: 2026-11-19. Estado: **implementadas en v2, v2 desactivada, sin desplegar.** v1 sin cambios.

Solo se implementaron las 4 correcciones autorizadas: D13, H1, H2 y los avisos de herrajes pendientes. Las 3 primeras son de clase A en `auditoria-pendientes-fase4.md`: errores comprobables con las reglas propias de Emergent.

## Correcciones

| Id | Antes (v1) | Ahora (v2) | Regla de Emergent que se aplica | Ejemplo |
|----|-----------|-----------|---------------------------------|---------|
| D13 | Una pieza "Travesaño superior" con `qty 2` y sin canto | Dos piezas: **delantero** (`-rail`) con canto en el borde frontal (`L1`) y **trasero** (`-railb`) sin canto | Toda pieza del cuerpo que llega al frente lleva canto `L1` (lateral, base, techo, estante, repisa de nicho). El borde trasero nunca se cantea | Base de 600 con descuento: delantero 564 × **99,55** de corte y **0,564 m** de canto; trasero 564 × 100, sin canto |
| H1 | Puerta superior de la torre hasta el borde del módulo (holgura 0) | Termina `edge_gap` (1,5 mm) por debajo del borde | La puerta inferior deja `edge_gap` sobre el zócalo; todos los frentes dejan `edge_gap` al borde del módulo | Torre 2100: la puerta superior acaba en **2098,5** (v1: 2100); 1,5 mm más corta; su base y la puerta inferior no cambian |
| H2 | 6 mm entre puerta y frente de cajón (1,5 + 3 + 1,5) | `door_gap` = 3 mm | Entre dos frentes contiguos, `door_gap`, como entre puertas | Base 600 con 1 puerta y 1 cajón: la puerta acaba en **688,5** (v1: 685,5) y el cajón empieza en 691,5. La puerta crece 3 mm; los cajones no cambian |
| Herrajes pendientes | Sin aviso | Aviso `hardware_pending` (`level: "warning"`), sin cantidades ni precios | Solo hechos que el motor ya conoce (ver abajo) | "Herraje pendiente: soportes para 1 estante(s) regulable(s). Cantidad y tipo sin regla verificada (validaciones-carpintero.md V10); no se incluye en la cotización." |

### Cuándo se avisa de herrajes pendientes

| `hardware` | Cuándo | Hecho en que se basa |
|------------|--------|----------------------|
| `soportes_entrepano` | Hay estantes | Los estantes de Emergent son regulables ("Estante regulable") y descansan sobre soportes |
| `fijacion_uniones` | El cuerpo tiene más de una pieza | Las piezas del cuerpo están unidas entre sí |
| `fijacion_fondo` | Fondo clavado (`overlay`) | La pieza se llama "Fondo clavado/atornillado". No se avisa con fondo ranurado: Emergent no dice que necesite fijación |
| `suspension` | Elevación > 0 y sin zócalo (`wall`, `floating`) | El mueble está en el aire: va colgado |

No se avisa de anclajes antivuelco: decidir cuándo son obligatorios es una regla de seguridad pendiente (V10).

Los avisos no bloquean la fabricación y no se añaden a la cotización. La prueba lo comprueba con `compute_project`: proyecto fabricable, avisos con `module_id`, solo los herrajes del catálogo y ninguna línea de precio nueva.

## Coincidencias con Kiro frente a correcciones verificadas

| Corrección | ¿Se verificó con reglas de Emergent? | ¿Coincide con Kiro? |
|------------|:------------------------------------:|:-------------------:|
| D13 | Sí: prueba "toda pieza del cuerpo enrasada al frente lleva canto `L1`" en 11 plantillas × 3 montajes | Sí (3 comprobaciones de paridad pasan). La coincidencia es una consecuencia, no la prueba |
| H1 | Sí: "todos los frentes dejan `edge_gap` arriba y abajo" en las 11 plantillas, con 1,5 y con 2 mm | No aplica: Kiro no tiene torre ni puertas superiores |
| H2 | Sí: "todo frente y el de encima quedan a `door_gap`" en 10 plantillas × 4 combinaciones de frentes × 3 reglas, con 3 y con 4 mm | No aplica: Kiro no tiene cajones |
| Herrajes pendientes | Sí: cada aviso sale de un hecho del motor, no de una regla nueva | No es una corrección de paridad. Los herrajes de Kiro (D08) **siguen pendientes**: el aviso no los da por resueltos |

## Pruebas

```
test_kiro_parity.py      v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0   (sin cambios)
                         v2: 300  PASS=245  XFAIL=55   FAIL=0  XPASS=0   (fase 3: 242 / 58)
test_corrections_v2.py   19/19   (nuevo)
test_interference_v2.py  21/21
test_engine_v2.py        17/17
test_engine.py           12/12
v1 frente al respaldo: 924 build_module + 2 compute_project, JSON idéntico byte a byte (3 696 736 bytes)
```

**Pruebas nuevas** (`test_corrections_v2.py`):
- **H2:**
  - El hueco es `door_gap` con 3 y con 4 mm, y con fondo clavado.
  - v1 sigue con 6 mm.
  - Los frentes de cajón no cambian y la puerta absorbe la diferencia.
  - Los muebles solo con puertas o solo con cajones no cambian.
  - Todos los frentes contiguos quedan a `door_gap`.
- **H1:**
  - La puerta superior deja 1,5 y 2 mm.
  - v1 sigue sin holgura.
  - La base de la puerta superior y la puerta inferior no cambian.
  - En todas las plantillas, los frentes dejan `edge_gap` arriba y abajo.
- **D13:**
  - Canto y medida de corte de los dos travesaños.
  - v1 sin cambios.
  - Regla general del canto frontal en todas las plantillas.
  - Las dos piezas suman lo mismo que la pieza de v1, en cajas y cantidad.
- **Herrajes pendientes:**
  - Cada aviso aparece solo cuando corresponde.
  - Sin cantidades ni precios.
  - v1 sin avisos.
  - No bloquea ni cambia la cotización.
- **Sin interferencias nuevas:**
  - Ningún error geométrico en 11 plantillas × 6 juegos de frentes y techo × 4 juegos de reglas.
  - La torre con nicho solo da el error conocido `shelf_in_niche` (V3).

**Ajustes en pruebas existentes** (por la separación de los travesaños):
- `test_engine_v2.py`: la comparación de geometría con v1 junta `-rail` y `-railb`.
- `test_interference_v2.py`: el mensaje del solape nombra el travesaño delantero y el trasero.
- `test_kiro_parity.py` y `fixtures/kiro_reference_cases.json`: claves `emergent_v2` y `boxes_v2` para mapear el travesaño trasero a `-railb` en v2. `FIXED_IN["v2"]` añade D13.

### Tolerancias justificadas

- **0,002 mm en los huecos entre frentes.** v2 redondea a 0,001 la posición y el alto de cada frente por separado. Con 3 cajones en 770 mm, el frente mide 253,666… (avisado con `precision_rounded`) y un hueco queda en 3,001.
- **0,05 mm al comparar frentes con v1.** v1 redondea a 0,1 mm (D01): 253,7 en v1 frente a 253,667 en v2. La posición se compara con 0,001 mm.

## Hallazgo durante las pruebas

**H3 reproducido.** Con un módulo guardado sin `doors` en sus parámetros, `compute_project` cuenta **0 bisagras** aunque el motor genere 2 puertas (plantilla `sink`). Es el error H3 de la auditoría. No se corrigió porque toca la cotización (`project_calc.py`), fuera de esta fase. La prueba de la cotización pone `doors` explícito y lo documenta.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/engine/parametric.py` | Solo en v2: travesaños separados con canto delantero (D13), alto de puerta con cajones (H2), alto de la puerta superior (H1), `_pending_hardware_v2`. Las ramas v1 conservan las expresiones originales |
| `backend/tests/test_corrections_v2.py` | Nuevo, 19 pruebas |
| `backend/tests/test_kiro_parity.py`, `fixtures/kiro_reference_cases.json` | Mapeo por versión de los travesaños; D13 corregido en v2 |
| `backend/tests/test_engine_v2.py`, `backend/tests/test_interference_v2.py` | Ajustes por la separación de los travesaños |

Sin cambios: v1, `project_calc.py`, `pricing.py`, `optimizer.py`, `quote_pdf.py`, rutas, frontend, visor 3D, Kiro. Los cinco archivos protegidos del backend son idénticos al respaldo (SHA-256).

## Riesgos

1. **Cambia el número de piezas en v2:** los travesaños pasan de 1 pieza × 2 a 2 piezas × 1. El optimizador recibe las mismas copias con las mismas medidas, salvo que el delantero se corta 0,45 mm más estrecho si el descuento de canto está activo. El total de piezas no cambia.
2. **La puerta con cajones crece 3 mm y la puerta superior de la torre mide 1,5 mm menos en v2.** El precio solo cambia por el área de tablero (despreciable).
3. **Más avisos en el editor con v2:** 2 a 4 avisos `hardware_pending` por módulo. No bloquean, pero pueden saturar la lista en proyectos grandes. Si molesta, se pueden agrupar por proyecto (decisión de interfaz, no de fabricación).
4. **H3 sigue abierto en la cotización** (afecta a v1 y v2).
5. pytest sigue sin estar instalado aquí; todo se ejecutó con `python`.

## Pendiente en v2 (55 comprobaciones)

| Clase | Comprob. | Detalle |
|-------|---------:|---------|
| A | 0 | D13 corregido |
| B | 43 | D07 (10), D08 (16), D15 (5), P01 (2), D09 (3), D10 (2), D12-luz (2), D14 (2), D17 (1) |
| C | 12 | C01 (5), D07-clóset (4), D16, D18, D12-puerta |

Siguiente paso posible sin el carpintero de referencia: **H3 y H4** (conteo de bisagras por piezas y aviso de patas sin herraje). Necesita tu autorización explícita porque toca `project_calc.py`.
