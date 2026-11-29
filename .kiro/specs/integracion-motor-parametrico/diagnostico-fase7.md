# Diagnóstico de la fase 7 — correderas frente a profundidad útil (H5)

Fecha: 2026-11-19. **Solo lectura: no se modificó código, catálogo ni precios.** Las cifras salen de ejecutar `compute_project` en memoria (`%TEMP%\mc_p7_probe.py`, salida `mc_p7_probe.txt`), con v1 y con v2 (activada solo dentro del proceso de prueba).

## Resumen

El mueble de baño (`floating`) no es fabricable con sus valores por defecto. La causa es la combinación de tres datos:

1. **El catálogo inicial no tiene especificaciones de corredera.** `seed.py` crea "Corredera telescópica 450 mm (par)" con `specs: {}`. El "450" solo está en el nombre, y nada lee el nombre.
2. **Sin especificaciones, el motor usa una longitud fija.** `DEFAULT_RULES["slide_length"] = 450`, para cualquier fondo de mueble.
3. **El fondo útil del baño es 447 mm.** Fondo por defecto 460 menos fondo ranurado (10 mm de retranqueo + 3 mm de espesor).

La validación funciona: da el error `slide_depth` y el proyecto queda como no fabricable. El fallo está en la selección de la longitud, no en la validación.

Además, el diagnóstico encontró un **segundo error en la selección**. Cuando la corredera sí tiene especificaciones, `project_calc.py` usa 560 mm como fondo si el módulo guardado no trae `depth`, en lugar del fondo de la plantilla. Elige así correderas de 500 mm para muebles de 300 a 460 mm.

---

## 1. Dónde se calcula la profundidad útil

`backend/engine/parametric.py`, `build_module`:

```python
back_space = bt if overlay else (back_inset + bt if groove else 0)
side_depth = D - bt if overlay else D
usable = D - zb if v2 else side_depth - back_space
```

| Montaje del fondo | v1 | v2 | `floating` (fondo 460, fondo de 3 mm) |
|-------------------|----|----|---------------------------------------|
| Ranurado (por defecto) | D − 10 − 3 | igual | **447** |
| Clavado detrás | D − 2 × 3 (D04, doble descuento) | D − 3 | 454 / 457 |
| Sin fondo | D | D | 460 |

La misma variable `usable` sirve para la profundidad de los estantes, las repisas del nicho y la comprobación de la corredera.

## 2. Cómo se elige la longitud de la corredera

Son dos sitios distintos, con dos definiciones distintas de "fondo disponible":

| Paso | Dónde | Regla |
|------|-------|-------|
| a. Valor por defecto | `parametric.py`, `DEFAULT_RULES` | `slide_length = 450`, `slide_clearance = 26` |
| b. Selección por catálogo | `project_calc.py`, antes de llamar al motor | **Solo si** la corredera tiene `specs.clearance_total`: toma la mayor de `specs.lengths` que cumpla `longitud ≤ params.depth − 30` (con `params.depth` por defecto 560) |
| c. Uso | `parametric.py` | Laterales de la caja de cajón de largo `slide_length`; error `slide_depth` si `slide_length > usable` |

Consecuencias:
- **Sin especificaciones** (el catálogo inicial), el paso b no se ejecuta: siempre 450. Solo hay un aviso informativo `slide_unverified` ("corredera sin especificaciones verificadas").
- **El paso b no usa el fondo útil del motor.** Usa `fondo − 30`, sin tener en cuenta el montaje del fondo, y lee el fondo de los parámetros guardados, no de la plantilla.
- **Los 30 mm** son una regla existente de Emergent, sin fuente documentada. No se cambia aquí; su significado (¿holgura detrás de la corredera?) es la pregunta V2 del carpintero de referencia.

## 3. Módulos afectados

### Con el catálogo inicial (corredera sin especificaciones, 450 fijo)

| Plantilla | Cajones por defecto | Fondo | Útil (ranurado) | ¿Cabe 450? |
|-----------|--------------------:|------:|----------------:|:----------:|
| `base_drawers` | 3 | 560 | 547 | Sí |
| `closet` | 2 | 580 | 567 | Sí |
| **`floating`** | **2** | **460** | **447** | **No: error, no fabricable** (v1 y v2) |

Si el usuario **añade cajones** a otras plantillas:
- `wall` (330, útil 317), `open` (300, útil 287), `shoe` (350, útil 337) y `custom` (400, útil 387) dan el mismo error.
- `base`, `sink`, `corner` y `tall` (560) no lo dan.

**Límite:** con fondo ranurado, la corredera de 450 cabe desde 463 mm de fondo (útil 450).

Con fondo clavado o sin fondo, `floating` sí admite 450 (útil 454, 457 o 460).

### Con una corredera con especificaciones (longitudes 250 a 550, holgura 26)

Con parámetros completos, la selección funciona en todas las plantillas:
- `floating` elige 400;
- `wall`, 300;
- `open`, 250;
- `base_drawers`, 500;
- `closet`, 550.

Como `fondo − 30` es siempre menor o igual que el fondo útil con los tres montajes actuales, la selección nunca produce un error de profundidad.

### Error secundario: módulo guardado sin `depth`

Con la corredera con especificaciones, si el módulo guardado no trae `depth`, la selección usa 560 − 30 = 530 y elige **500 mm**:

| Plantilla | Fondo real | Útil | Corredera elegida | Resultado |
|-----------|-----------:|-----:|------------------:|-----------|
| `floating` | 460 | 447 | 500 | Error: «Corredera de 500 mm no cabe en profundidad útil 447 mm.» |
| `wall` + cajones | 330 | 317 | 500 | Error |
| `shoe` + cajones | 350 | 337 | 500 | Error |
| `open` + cajones | 300 | 287 | 500 | Error |
| `closet` | 580 | 567 | 500 | Sin error, pero elige 500 donde cabría 550 |

Los módulos añadidos desde el editor copian todos los valores de la plantilla (`default_module` en `routes/projects.py`), así que llevan `depth`. El error aparece con módulos guardados con parámetros incompletos: proyectos editados por la API, datos importados, o los ya vistos en la fase 6 con `params: {}` o `null`. No se rastrearon todos los orígenes posibles.

## 4. ¿Se valida la compatibilidad?

**Sí, en el motor**, y funciona bien:
- `slide_depth` es un error (`level: "error"`).
- Bloquea la fabricación (`fabricable: false`).
- Se muestra en la lista de avisos del editor.
- Aplica a v1 y v2.

Lo que no se valida o no se avisa:
- **Que la corredera asignada tenga longitudes.** El error dice "450 mm no cabe", pero no dice que esos 450 son un valor por defecto del motor y no un dato de la corredera elegida.
- **Que el nombre de la corredera ("450 mm") y la longitud usada coincidan.** Hoy coinciden por casualidad.
- **La holgura detrás de la corredera.** No existe como regla (pregunta V2).
- **Que las piezas de la caja de cajón sean coherentes cuando hay error.** El despiece sigue incluyendo laterales de cajón de 450 mm que no caben. Es aceptable mientras el error bloquee la fabricación.

## 5. Soluciones propuestas

Ninguna inventa reglas de fabricación ni datos de producto.

| # | Propuesta | Tipo | Toca | Efecto |
|---|-----------|:----:|------|--------|
| S1 | En la selección de `project_calc.py`, usar el **fondo efectivo del módulo** (parámetros guardados + valores de la plantilla) en vez de 560 por defecto. Mantener la regla `fondo − 30` tal cual | A (error comprobable) | `project_calc.py` (**cotización**) | Corrige el error secundario. `floating` sin `depth` pasa a elegir 400 y deja de dar error |
| S2 | Además, exigir en la selección que la longitud elegida tampoco supere el **fondo útil del motor** (`min(fondo − 30, útil)`), para que selección y validación usen el mismo límite | A (coherencia interna) | `project_calc.py` y una función pública del motor para el fondo útil | Hoy no cambia ningún resultado, porque `fondo − 30` ya es el más restrictivo. Evita que vuelva a pasar si cambian los montajes o el retranqueo |
| S3 | Cuando la corredera no tiene especificaciones y no cabe la longitud por defecto, decirlo en el mensaje: «la corredera asignada no tiene longitudes en el catálogo; se usó el valor por defecto de 450 mm». Sin elegir otra longitud | A (mensaje) | `parametric.py` o `project_calc.py` | El usuario sabe que la solución es completar la corredera en el catálogo o cambiar el fondo |
| S4 | Completar las especificaciones de la corredera del catálogo inicial (`clearance_total`, `lengths`) **con los datos reales del fabricante** | Decisión tuya + dato de producto | `seed.py` o el catálogo de la empresa | Con datos reales, `floating` elegiría automáticamente una corredera que cabe. No se proponen cifras: los 26 mm y las longitudes de esta prueba son de ensayo |
| S5 | Decidir si el mueble de baño debe traer cajones por defecto y con qué fondo | Decisión (V9, el carpintero de referencia) | Plantilla `floating` | Ya está en V9 (cajones frente a sifón). No se recomienda cambiar el fondo o los cajones sin esa decisión |
| S6 | Definir la holgura detrás de la corredera y qué significan los 30 mm de la selección | Decisión (V2, el carpintero de referencia) | `project_calc.py`, `parametric.py` | Ya está en V2 |

**No se recomienda:**
- acortar automáticamente la corredera a una longitud que no está en el catálogo;
- leer la longitud del nombre del producto ("450 mm");
- cambiar `DEFAULT_RULES["slide_length"]`.

Las tres opciones inventan o adivinan datos de producto.

**Orden sugerido:**
1. S1 + S2 + S3 en una fase corta. Toca la cotización, así que necesita tu autorización, con la misma comparación antes/después de la fase 6.
2. S4 cuando tengas la ficha real de la corredera.
3. S5 y S6 con el carpintero de referencia.

**Dependencias:**
- S1 y S2 son independientes del carpintero de referencia.
- S4 resuelve el caso por defecto de `floating` solo si las longitudes reales incluyen alguna de 447 mm o menos (en realidad, de 430 mm o menos, por la regla de 30 mm).

## Estado de H5

**Reclasificado de D a A + decisión.**
- La causa está identificada.
- Las correcciones S1 a S3 son técnicas.
- S4 es un dato de catálogo para ti.
- S5 y S6 ya estaban en V9 y V2.
