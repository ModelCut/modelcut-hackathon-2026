# Resultados de la fase 7B — selección de correderas (S1, S2, S3)

Fecha: 2026-11-21. Estado: **implementado; afecta a la cotización de producción (v1) y a v2.** v2 sigue desactivada. Sin desplegar.

Solo se implementaron S1, S2 y S3 de `diagnostico-fase7.md`. No se tocaron:
- las plantillas, sus medidas ni `DEFAULT_RULES` (idénticas al respaldo);
- el catálogo (`seed.py`) ni los precios (`pricing.py`);
- el optimizador, el PDF, las rutas, el frontend, el visor 3D ni Kiro.

## Cambios

| Id | Antes | Ahora |
|----|-------|-------|
| S1 | La selección leía `params.depth` del módulo guardado y, si faltaba, suponía **560 mm** | Fondo efectivo: valores de la plantilla sobrescritos por los guardados (`effective_params`). Mismo criterio que el motor. Se conserva el margen de **30 mm** (`SLIDE_MARGIN`) |
| S2 | Selección con `fondo − 30` y validación con el fondo útil del motor: dos límites distintos | Un solo cálculo de profundidad útil: `usable_depth()` en `parametric.py`, que usan el motor y la selección, según el montaje del fondo y la versión. La selección elige la mayor longitud de `specs.lengths` que cumpla `≤ min(fondo − 30, útil)` |
| S2 | Sin longitud compatible, se quedaba en silencio el valor por defecto (450), aunque no estuviera en el catálogo | Error nuevo `slide_no_fit` (nivel error, bloquea la fabricación) con las longitudes del catálogo y el límite. El despiece usa la longitud más corta del catálogo, nunca una inventada, y no se repite el `slide_depth` del motor |
| S2 | `specs.lengths` solo se leía si la corredera tenía además `clearance_total` | Se usa siempre que la corredera tenga longitudes. Sin `clearance_total` sigue el aviso `slide_unverified` y la holgura de 26 mm. Ver "Efecto no literal" |
| S3 | «Corredera de 450 mm no cabe en profundidad útil 447 mm.» | Mismo texto + origen de la longitud: «Los 450 mm de corredera son el valor predeterminado del motor, no un dato verificado del fabricante: la corredera asignada no tiene longitudes en sus especificaciones.» Variantes: "no hay corredera asignada", "la corredera asignada no existe en el catálogo" y "vienen de la configuración (slide_length)" si la empresa la fijó. La misma nota se añade a `slide_unverified` |

`slide_depth` sigue siendo un error que bloquea la fabricación. S3 solo amplía el mensaje.

### Efecto no literal (para tu revisión)

El texto de S2 pide usar solo longitudes que existan en el catálogo. Para cumplirlo, una corredera con `specs.lengths` pero sin `clearance_total` ahora usa sus longitudes. Antes usaba 450, que podía no estar en su lista. En la comparación, este caso (catálogo de ensayo `lenonly`) explica 78 de los 132 cambios de longitud por versión. Si prefieres conservar la condición anterior, es revertir una línea.

### `usable_depth` y v1

El motor ahora llama a `usable_depth()` en lugar de calcular la expresión en línea. La función repite las mismas operaciones en el mismo orden. Las 924 salidas de `build_module` siguen siendo **idénticas byte a byte** al respaldo.

## Comparación antes y después

Línea de base: el backend al final de la fase 6, reconstruido en `%TEMP%\mc_p7b_prev` restaurando los bloques anteriores. El script se detiene si una sustitución no encaja exactamente.

**Escenarios** (`mc_p7b_run.py`): 2 versiones × 8 catálogos × 3 montajes de fondo × 6 juegos de parámetros = **288 proyectos**, cada uno con las 11 plantillas.
- **Catálogos:**
  - `seed`: sin especificaciones, como el catálogo inicial;
  - `spec`: holgura y longitudes 250–550 de ensayo;
  - `long`: solo 500 y 550;
  - `lenonly`: longitudes sin holgura;
  - `clronly`: holgura sin longitudes;
  - `noslide`: sin corredera;
  - `ghost`: corredera inexistente;
  - `cfg`: `slide_length` configurado.
- **Montajes:** ranurado, clavado, sin fondo.
- **Parámetros:** completos, `{}`, solo `width`, con 2 cajones, `null`, sin clave.

**Reglas** (`mc_p7b_cmp.py`; cualquier otra diferencia es un problema):
1. La longitud de corredera de cada módulo coincide con un cálculo independiente: fondo efectivo y fórmula propia del fondo útil. Si viene del catálogo, está en `specs.lengths` y no supera el fondo útil.
2. Las piezas solo cambian si cambia la corredera, y solo en laterales y fondo de cajón (`-dbs`, `-dbb`), y solo en el largo.
3. Los avisos solo cambian así:
   - `slide_depth` y `slide_unverified` amplían el mensaje original, nunca con longitud de catálogo;
   - `slide_no_fit` aparece solo cuando ninguna longitud cabe, y sin `slide_depth` duplicado;
   - `slide_depth` desaparece solo si la nueva longitud cabe o lo sustituye `slide_no_fit`;
   - ningún `slide_depth` nuevo.
4. Sin cambios en las piezas, el corte, los cantos, los herrajes y el precio son idénticos. Con cambios, los herrajes son idénticos y solo cambian las líneas de tablero, canto o corte.
5. `fabricable` es coherente con los errores.
6. Los módulos con `params: null` o sin clave cotizan igual que con `params: {}`.

**Resultado: 0 problemas.**

| Métrica (por versión, v1 y v2 iguales) | Valor |
|----------------------------------------|------:|
| Proyectos comparados | 144 |
| Módulos con cajones | 624 |
| Módulos con corredera distinta | 132 (78 `lenonly`, 30 `long`, 24 `spec`) |
| Mensajes ampliados (S3) | 84 `slide_depth`, 234 `slide_unverified` |
| `slide_depth` resueltos o sustituidos | 56 |
| `slide_no_fit` nuevos | 33 |
| Proyectos con despiece distinto | 48 |
| Proyectos con coste distinto | 1 (+30, un tablero de fondo más, por cajones más largos) |
| `null`/sin clave idénticos a `{}` | 48 |

**Cambios de fabricabilidad (v1):**
- **De no fabricable a fabricable, 17:**
  - 12 con `spec` y parámetros incompletos: es S1. Por ejemplo, `floating` sin `depth` pasa de 500 mm y error a 400 mm.
  - 5 con `lenonly` y fondo ranurado: `floating` pasa de 450, que no cabe en 447, a 400 del catálogo.
- **De fabricable a no fabricable, 2:** con `long`, clavado o sin fondo y parámetros completos. Antes se usaba en silencio 450, que no está en su catálogo. Ahora, `slide_no_fit` dice que ninguna de sus longitudes (500, 550) cabe en 430 mm.

**En v2 no cambia la fabricabilidad** de ningún proyecto. Todos los proyectos v2 llevan la torre, que sigue bloqueada por el entrepaño dentro del nicho (V3). Las longitudes y los avisos cambian igual que en v1.

**Con el catálogo inicial (`seed`) no cambia ninguna longitud.** Solo se amplían los mensajes. El mueble de baño por defecto **sigue sin ser fabricable**, como debe: la corredera no tiene longitudes y 450 no cabe. Lo resuelve S4, con datos reales del fabricante.

## Pruebas

```
test_slide_selection.py  16/16   (nuevo)
test_quote_integrity.py  13/13
test_kiro_parity.py      v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0
                         v2: 300  PASS=245  XFAIL=55   FAIL=0  XPASS=0
test_corrections_v2.py   19/19
test_interference_v2.py  21/21
test_engine_v2.py        17/17
test_engine.py           12/12
build_module v1 frente al respaldo: 924 resultados idénticos
```

`test_slide_selection.py` comprueba:
- **S1:**
  - fondo de la plantilla con `{}`, `null`, sin clave y parcial;
  - el clóset sin `depth` elige 550;
  - el fondo guardado manda;
  - margen de 30 mm en el límite.
- **S2:**
  - `usable_depth` en los tres montajes y las dos versiones;
  - el fondo útil manda cuando es más restrictivo (retranqueo de 40 mm: 420 no cabe en 417);
  - en todas las plantillas, montajes, versiones y catálogos, la longitud está en el catálogo y dentro de los dos límites;
  - `slide_no_fit` sin longitud inventada ni error duplicado;
  - sin cajones, no hay error;
  - longitudes sin holgura;
  - v2 igual.
- **S3:**
  - nota de valor predeterminado;
  - motivo sin corredera o con corredera inexistente;
  - longitud configurada;
  - sin nota con longitud de catálogo;
  - el bloqueo se mantiene.

No se ejecutaron las pruebas de API (necesitan MongoDB). pytest sigue sin estar instalado; todo se ejecutó con `python`.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/engine/parametric.py` | Nueva función pública `usable_depth()`; `build_module` la usa (mismo resultado) |
| `backend/engine/project_calc.py` | `SLIDE_MARGIN`, `effective_params`, `select_slide_length`, `slide_length_note`; la selección y los avisos de corredera las usan |
| `backend/tests/test_slide_selection.py` | Nuevo, 16 pruebas |

## Riesgos

1. **Cambian cotizaciones de producción al recalcular**, en tres casos:
   - módulos guardados sin `depth` (corredera mejor ajustada);
   - correderas con longitudes pero sin holgura;
   - correderas cuyas longitudes no caben (nuevo error).

   Las cotizaciones ya emitidas no cambian solas (guardan su `snapshot`).
2. **El error `slide_no_fit` es nuevo** para el frontend. Se muestra en la lista genérica de avisos, pero no tiene tratamiento propio.
3. **Los 30 mm siguen solo en la selección.** La validación del motor sigue comparando con el fondo útil. Si una empresa fija `slide_length` a mano, puede quedar a menos de 30 mm del fondo sin error. El significado de esos 30 mm es la pregunta V2.
4. **El despiece de un módulo con `slide_no_fit` incluye cajones con la corredera más corta del catálogo**, que no cabe. Es coherente porque el módulo queda bloqueado, pero no es fabricable tal cual.

## Estado

- H5: **S1–S3 implementados**.
- Pendientes: S4 (especificaciones reales de la corredera del catálogo, decisión tuya), y S5–S6 (V9 y V2, el carpintero de referencia).
- El mueble de baño por defecto seguirá sin ser fabricable con el catálogo inicial hasta S4.
