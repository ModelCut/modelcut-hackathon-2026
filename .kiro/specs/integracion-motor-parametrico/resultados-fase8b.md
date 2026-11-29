# Resultados de la fase 8B — integridad de cotizaciones (H8-01, H8-02)

Fecha: 2026-11-21. Estado: **implementado en `project_calc.py`; afecta a la cotización de producción (v1) y a v2.** v2 sigue desactivada. Sin desplegar.

Solo se implementaron H8-01 y H8-02 de `auditoria-herrajes-fase8.md`. No se tocaron:
- las reglas de fabricación ni el motor (`parametric.py`);
- las cantidades de herrajes;
- los catálogos (`seed.py`) ni los precios (`pricing.py`);
- el optimizador, el PDF, las rutas, el frontend, el visor 3D ni Kiro.

## Cambios

### H8-01: herraje asignado que no existe en el catálogo

Aviso nuevo `hardware_not_in_catalog` (`level: "warning"`):
- **Cuándo:** el módulo necesita bisagras, correderas o manijas, tiene un id asignado (por defecto o propio del módulo) y ese id no existe en el catálogo.
- **Campos:** `module_id`, `hardware` (componente: `hinge`, `slide`, `handle`) y `hardware_id` (el id que falta).
- **Uno por módulo y componente.** Las patas no se repiten: ya tienen su propio aviso `legs_not_quoted` desde la fase 6.
- **No se sustituye por ningún producto.** Las unidades siguen fuera de la cotización, como antes, pero ahora se dice.

Ejemplo: «base: la manija asignada («hd») no existe en el catálogo. 2 unidad(es) quedan fuera de la cotización, que está incompleta.»

### H8-02: herraje sin precio

Aviso nuevo `hardware_no_price` (`level: "warning"`):
- **Uno por herraje usado en el proyecto**, no por módulo, para no repetirlo.
- **Campos:** `hardware_id`, `reason`, `module_ids` (todos los módulos que lo usan) y `module_id` (el primero, para que el editor lo pueda seleccionar).

| `reason` | Precio en el catálogo | Costo registrado | Antes |
|----------|-----------------------|------------------|-------|
| `zero` | `0` | 0 | 0, sin aviso |
| `missing` | `null`, ausente o `""` | 0 | 0, sin aviso |
| `invalid` | Texto no numérico, NaN o infinito | 0 | **La cotización entera fallaba** (`ValueError`) con texto; con NaN, el total quedaba en NaN |
| `negative` | `< 0` | **El valor tal cual** (no se corrige) | Igual, sin aviso |
| — | Número válido (también `"3.5"` como texto) | Igual que antes | Igual |

Ejemplo: «El herraje «Bisagra cazoleta 35 mm recta» tiene precio 0 (38 unidad(es) en 8 mueble(s)): su costo no está incluido. La cotización está incompleta hasta configurar su precio en el catálogo.»

**Precio 0 frente a herraje inexistente:** son códigos distintos. El inexistente no tiene línea de precio y se avisa por módulo. El de precio 0 sí tiene línea, con su cantidad y costo 0, y se avisa por herraje.

Las cantidades no cambian: cada línea conserva su `qty`. Ninguno de los dos avisos bloquea la fabricación.

## Comparación antes y después

Línea de base: el backend al final de la fase 7B, reconstruido en `%TEMP%\mc_p8b_prev` revirtiendo los dos bloques cambiados. El script se detiene si un bloque no coincide exactamente.

**Escenarios** (`mc_p8b_run.py`): 2 versiones × 9 catálogos × 3 juegos de parámetros = **54 proyectos**, cada uno con las 11 plantillas.
- **Catálogos:**
  - `completo`: todo con precio y asignado;
  - `precio_texto`: precios numéricos guardados como texto;
  - `seed`: precios 0, como `seed.py`;
  - `incompleto`: faltan la corredera y la manija asignadas;
  - `vacio`;
  - `fantasma`: todos los ids inexistentes;
  - `precios_raros`: `null`, `""`, negativo y `"abc"`;
  - `nan`;
  - `por_modulo`: módulos con un herraje propio inexistente.
- **Parámetros:** completos, `{"width": 700}`, `null`.

**Reglas** (`mc_p8b_cmp.py`; cualquier otra diferencia es un problema):
- Todo lo que no es avisos ni precio, idéntico: módulos, piezas, corte, cantos, herrajes y estadísticas.
- Los avisos existentes no cambian; solo se añaden los dos códigos nuevos, nunca como error.
- Las líneas de precio y los totales son idénticos, salvo las de precio NaN, que pasan a 0.
- La fabricabilidad no cambia.
- Cada herraje del resumen con precio ≤ 0 o no válido tiene su aviso, y ninguno con precio válido lo tiene.
- No hay avisos duplicados, ni aviso de herraje inexistente para patas.

**Resultado: 0 problemas.**

| Métrica (v1 + v2) | Valor |
|-------------------|------:|
| Proyectos comparados campo a campo | 48 |
| Proyectos que antes fallaban (`"abc"`) y ahora cotizan | 6 |
| Totales NaN que ahora son un número | 6 |
| `hardware_not_in_catalog` | 222 (manija 120, bisagra 66, corredera 36) |
| `hardware_no_price` | 18 `zero`, 6 `invalid`, más `missing` y `negative` en `precios_raros` |
| Proyectos con avisos nuevos en `completo`, `precio_texto` y `vacio` | 0 |

En `vacio` no hay avisos nuevos porque no hay nada asignado. Ahí siguen los avisos existentes `no_hinge`, `no_slide` y `legs_not_quoted`. La manija sin asignar (H8-03) sigue sin aviso: no entraba en esta fase.

## Pruebas

```
test_hardware_catalog_integrity.py  15/15   (nuevo)
test_slide_selection.py             16/16
test_quote_integrity.py             13/13
test_kiro_parity.py                 v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0
                                    v2: 300  PASS=245  XFAIL=55   FAIL=0  XPASS=0
test_corrections_v2.py              19/19
test_interference_v2.py             21/21
test_engine_v2.py                   17/17
test_engine.py                      12/12
build_module v1 frente al respaldo: 924 resultados idénticos
Plantillas y DEFAULT_RULES idénticas al respaldo; 12 archivos protegidos sin cambios; sin __pycache__
```

`test_hardware_catalog_integrity.py` comprueba:
- **H8-01:**
  - aviso por módulo y componente con el id que falta;
  - sin sustituto;
  - un aviso por módulo;
  - sin duplicado para las patas;
  - herraje propio del módulo;
  - sin aviso si el módulo no lo necesita;
  - sin asignar no es lo mismo que inexistente.
- **H8-02:**
  - lectura de todos los tipos de precio;
  - un aviso por herraje con sus módulos;
  - cantidad intacta y costo 0;
  - `missing` frente a `invalid`;
  - el negativo se conserva;
  - los precios válidos no cambian y no avisan;
  - precio 0 frente a inexistente.
- **Comunes:**
  - no bloquean la fabricación;
  - funcionan con parámetros parciales y nulos;
  - v2 se comporta igual.

No se ejecutaron las pruebas de API (necesitan MongoDB). pytest sigue sin estar instalado; todo se ejecutó con `python`.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/engine/project_calc.py` | `hardware_not_in_catalog`, `hardware_unit_price`, `hardware_price_warning`, `HW_LABEL`; registro de los módulos que usan cada herraje (`hw_users`) |
| `backend/tests/test_hardware_catalog_integrity.py` | Nuevo, 15 pruebas |

## Riesgos

1. **Con el catálogo inicial (`seed.py`), toda empresa nueva verá avisos `hardware_no_price`**: los herrajes se crean con precio 0. Es lo que se pidió; desaparecen al poner precios en el catálogo.
2. **Un precio no numérico ya no hace fallar la cotización**: ahora cotiza con costo 0 y un aviso. Es más seguro que el error, pero una cotización con esos avisos no debería enviarse sin revisar. Hoy nada impide enviarla (son avisos, no errores). Si debe bloquearse, es una decisión tuya.
3. **El precio negativo se respeta y resta del total.** Se avisa, pero no se corrige.
4. **Los avisos nuevos usan la lista genérica del editor.** `module_ids` es un campo nuevo que el frontend todavía no usa: al pulsar el aviso se selecciona el primer módulo.

## Pendiente de la auditoría de herrajes

H8-03 a H8-06 (clase A, sin autorizar), H8-07 a H8-11 (el carpintero de referencia y fichas) y H8-12 a H8-14 (datos del proveedor).
