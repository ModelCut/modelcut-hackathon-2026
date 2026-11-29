# Resultados de la fase 6 — integridad de cotizaciones (H3, H4)

Fecha: 2026-11-19. Estado: **implementado en `project_calc.py`; afecta a la cotización de producción (v1) y a v2.** v2 sigue desactivada. Sin desplegar.

Es la única intervención autorizada en `project_calc.py` en esta fase. No se tocaron el motor (`parametric.py`), los precios (`pricing.py`), el optimizador, el PDF, las rutas, el catálogo (`seed.py`), el frontend, el visor 3D ni Kiro.

## Cambios

### H3: bisagras de las puertas realmente generadas

| | Antes | Ahora |
|--|-------|-------|
| Cálculo | `Σ hinges_per_door(alto de cada pieza de puerta) × params.doors` del módulo guardado | `Σ hinges_per_door(alto de cada pieza de puerta) × copias reales de esa pieza` (`door_hinges`) |
| Regla por puerta | `hinges_per_door`: 2 hasta 900 mm, 3 hasta 1600, 4 hasta 2000, 5 por encima | **Sin cambios** |
| Módulo sin `doors` en sus parámetros | 0 bisagras, aunque el motor genere las puertas de la plantilla | Las bisagras de las puertas generadas |
| Módulo con `params: null` | La cotización entera fallaba (`AttributeError`) | Cotiza igual que con `params: {}` |
| Módulo con `doors` explícito | Correcto | **Mismo resultado** |

Se usan las mismas piezas de puerta (`-door`, `-door2`) y las mismas alturas que antes leía a través de `door_heights`. Solo cambia el multiplicador. Las copias negativas (datos inválidos) cuentan como 0, igual que antes (`range(negativo)` = 0).

### H4: patas que no llegan a la cotización

Aviso nuevo `legs_not_quoted` (`level: "warning"`, con `module_id`) cuando el motor genera patas (`hardware.legs` > 0) y:
- no hay ninguna pata asignada (ni por defecto ni en el módulo), **o**
- la pata asignada no existe en el catálogo. Antes desaparecía en silencio del resumen de herrajes.

Ejemplo: «Base: el despiece lleva 4 patas, pero no hay ninguna pata asignada en los herrajes. La cotización no incluye su costo y está incompleta.»

No asigna producto, precio ni cantidad. Con una pata válida, el cálculo es el de siempre (4 × precio) y no hay aviso. El aviso no bloquea la fabricación.

## Comparación de cotizaciones antes y después

Arnés en `%TEMP%` (fuera del proyecto):
- `mc_p6_scen.py`, `mc_p6_run.py`, `mc_p6_cmp.py`: cotizan los mismos 24 proyectos con el backend del respaldo (antes) y con el actual (después), con v2 desactivada.
- `mc_p6_null.py`: comprueba los proyectos con `params: null`.
- `mc_p6_identity.py`: identidad del motor.

**Escenarios:** 4 catálogos × 6 juegos de módulos.
- **Catálogos:**
  - como `seed.py` (pata en catálogo pero no por defecto);
  - con pata por defecto;
  - con una pata inexistente;
  - sin bisagra.
- **Juegos de módulos:**
  - las 11 plantillas con parámetros completos;
  - con `params: {}`;
  - con solo `width`;
  - sin clave `params`;
  - con `params: null`;
  - 11 casos con `doors` explícito, la torre con dos piezas de puerta y herrajes propios del módulo.

**Reglas de la comparación** (cualquier otra diferencia cuenta como problema):
1. Todo lo que no es avisos, herrajes ni precio debe ser idéntico: módulos, piezas, corte, cantos, estadísticas, fabricabilidad.
2. Ningún aviso desaparece. Los únicos nuevos permitidos son `legs_not_quoted` y `no_hinge`.
3. Solo puede cambiar la cantidad de bisagras, y debe coincidir con un conteo independiente hecho a partir de las puertas generadas.
4. Solo cambian las líneas de precio de bisagras, y el coste interno cambia exactamente en esa diferencia.
5. Por módulo:
   - con `doors` explícito, la fórmula antigua y la nueva dan lo mismo;
   - cada `no_hinge` nuevo corresponde a un módulo que pasó de 0 bisagras a más de 0;
   - nunca hay `legs_not_quoted` con una pata válida;
   - toda pata sin producto válido se avisa.

**Resultado: 0 problemas.**

| Métrica | Valor |
|---------|------:|
| Proyectos comparados campo a campo | 20 |
| Proyectos que antes fallaban (`params: null`) y ahora cotizan | 4 |
| Módulos con `doors` explícito: misma cuenta que antes | 32 de 32 |
| Módulos sin `doors` que generan puertas (antes 0 bisagras) | 136 |
| Proyectos con bisagras corregidas | 12 |
| Avisos nuevos `legs_not_quoted` | 105 |
| Avisos nuevos `no_hinge`: el módulo pasó de 0 a más de 0 bisagras y no tiene bisagra asignada. Es un aviso que ya existía y ahora se dispara correctamente | 26 |
| Cambios de fabricabilidad | 0 |

Ejemplos (catálogo como `seed.py`, bisagra a 3, sin pata por defecto):

| Proyecto | Bisagras | Coste interno | Total |
|----------|---------:|--------------:|------:|
| 11 plantillas con `params: {}` | 0 → 38 | 1530,21 → 1644,21 (+114 = 38 × 3) | 2367,23 → 2543,59 |
| 11 plantillas con solo `width` | 0 → 38 | 1650,80 → 1764,80 (+114) | 2553,79 → 2730,15 |
| 11 casos explícitos (3 sin `doors`) | 35 → 47 | 1686,07 → 1722,07 (+36) | 2608,35 → 2664,04 |
| 11 plantillas con parámetros completos | sin cambio | sin cambio | sin cambio (solo avisos de patas) |

Los proyectos con `params: null` cotizan exactamente igual que los mismos módulos con `params: {}`: mismas piezas, herrajes, coste y avisos, en los 4 catálogos.

**Motor:** las 924 salidas de `build_module` (v1) son idénticas al respaldo. En los 2 proyectos completos de esa batería, todo es idéntico salvo 7 avisos `legs_not_quoted` añadidos en cada uno (su catálogo no tiene pata por defecto).

## Pruebas

```
test_quote_integrity.py  13/13   (nuevo)
test_kiro_parity.py      v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0
                         v2: 300  PASS=245  XFAIL=55   FAIL=0  XPASS=0
test_corrections_v2.py   19/19
test_interference_v2.py  21/21
test_engine_v2.py        17/17
test_engine.py           12/12
```

`test_quote_integrity.py` comprueba:
- **H3:**
  - Sin `doors`: 0 con la fórmula antigua, 4 ahora.
  - Con `doors` explícito: igual que antes, en 7 casos.
  - La torre cuenta sus dos piezas de puerta.
  - La regla por alto no cambia (puerta de ~1694 mm → 4 por puerta).
  - Sin puertas, sin bisagras.
  - `params: null` y sin clave cotizan como `{}`.
  - `no_hinge` cuando faltan bisagras sin seleccionar.
- **H4:**
  - Aviso sin pata asignada y con pata inexistente.
  - Sin aviso con pata válida; la línea de precio sigue en 4 × 1.
  - Sin aviso cuando no hay patas.
  - El aviso no cambia la fabricabilidad.
- **v2:** el mismo conteo y el mismo aviso.

No se ejecutaron `test_modelcut_api.py`, `test_ai_endpoints.py` ni `test_hybrid_ai.py`: necesitan el servidor con MongoDB, que no hay en esta máquina. pytest sigue sin estar instalado; todo se ejecutó con `python`.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/engine/project_calc.py` | `door_hinges` (H3) y `legs_not_quoted` (H4); el bucle de herrajes usa las dos funciones |
| `backend/tests/test_quote_integrity.py` | Nuevo, 13 pruebas |

## Riesgos

1. **Cambian precios de producción** al recalcular proyectos cuyos módulos guardados no tienen `doors`: suben por las bisagras que faltaban. Es la corrección pedida.
   - **Las cotizaciones ya emitidas no cambian solas.** `routes/quotes.py` guarda una copia (`snapshot`) y los `totals` al crearlas, y el portal del cliente muestra esos totales guardados.
   - El precio nuevo solo aparece al actualizar la cotización desde el proyecto o al crear una revisión. En ese momento el carpintero verá la diferencia frente a la versión anterior.
2. **Más avisos visibles:** en una empresa creada con `seed.py` (sin pata por defecto), cada mueble con zócalo mostrará `legs_not_quoted` hasta que se asigne una pata. Es lo que se pidió (avisar de que el costo está incompleto); la solución de fondo es elegir la pata por defecto, que es un dato de catálogo para decidir contigo.
3. **El mismo problema puede existir con otros herrajes.** Una bisagra o corredera asignada que no existe en el catálogo también desaparece en silencio del resumen. No se tocó (fuera del alcance de H4); queda registrado.
4. **Proyectos que antes fallaban ahora cotizan:** un proyecto con algún módulo con `params: null` daba error al calcular y ahora devuelve una cotización. Es consecuencia directa de H3, porque el fallo estaba en la línea sustituida.

## Estado

H3 y H4 cerrados. Siguen abiertos de la auditoría: H5 (corredera del suspendido por defecto, clase D) y H6 (cajones frente a sifón, dentro de V9).
