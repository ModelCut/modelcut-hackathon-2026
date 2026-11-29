# Resultados de la fase 2 — entrepaños y fondo clavado (motor v2)

Fecha: 2026-11-19. Estado: **implementada en v2, v2 desactivada, sin desplegar.** v1 sin cambios.

## Correcciones (solo v2)

| Código | Error en v1 | Corrección en v2 | Ejemplo (C1, 600 × 720 × 560, fondo clavado de 3 mm) |
|--------|-------------|------------------|----------------------------------------------------|
| D04 | Con fondo clavado, el fondo se restaba dos veces: de los laterales y otra vez de la profundidad útil | Profundidad útil = fondo del mueble − z de la cara delantera del fondo | Entrepaño 562 × **537** (v1: 534) |
| D05 | `paso = alto libre / (n + 1)` sin descontar el espesor: huecos desiguales | `hueco = (alto libre − n × espesor) / (n + 1)`; los huecos son iguales | Entrepaño en y = **451** (v1: 460) |
| D06 | Con fondo clavado, el cuerpo empezaba en z = 0, encima del fondo; quedaban 3 mm entre cuerpo y puerta | El cuerpo empieza en z = espesor del fondo y termina en z = fondo del mueble | Laterales, base, techo y travesaños en z = **3**; travesaño delantero en z = **460** (v1: 457) |

La misma fórmula de profundidad útil (D04) se usa en otros dos sitios, y v2 los corrige también:
- Las **repisas del nicho** de la torre (557 en vez de 554 con fondo clavado).
- La **comprobación de la corredera** (`slide_depth`). Con fondo de 460 y corredera de 457, v1 daba error ("útil 454") y v2 la acepta (útil 457). La holgura que debe quedar detrás está pendiente: `validaciones-carpintero.md` V2.

**Convenciones de Emergent conservadas:** reparto uniforme de entrepaños, retranqueo frontal (`shelf_setback`), holgura lateral, fondo ranurado por defecto, posición del zócalo y de los frentes. Con fondo ranurado o sin fondo, la geometría de v2 es la de v1 salvo la altura de los entrepaños (prueba `test_groove_geometry_identical_to_v1_except_shelf_height`).

**Regla de Kiro no adoptada:** Kiro redondea el hueco a milímetros enteros hacia abajo. v2 reparte exacto. Queda como pregunta V1 para el carpintero de referencia (código P01 en la paridad).

## Pruebas

```
test_kiro_parity.py   v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0   (sin cambios)
                      v2: 300  PASS=240  XFAIL=60   FAIL=0  XPASS=0   (fase 1: 220 / 80)
test_engine_v2.py     17/17   (11 de la fase 1 + 6 nuevas)
test_engine.py        12/12
v1 frente al respaldo: 924 build_module + 2 compute_project, JSON idéntico byte a byte (3 696 736 bytes)
```

- **20 comprobaciones más pasan en v2.** Las 26 marcadas con D04, D05 o D06 ya no fallan por esas causas; 6 siguen fallando por otra causa ya registrada: D07 (3), P01 (2) y D07 + P01 (1).
- **Código nuevo P01** (pendiente de validación): 3 alturas de entrepaño (K1, E1, E3). En v1 también fallan por esa causa, además de D05.
  - K1: v2 da 520,5 · 1041 · 1561,5; Kiro da 520 · 1040 · 1560.
  - E3: v2 da 660,667 · 1321,333; Kiro da 660 · 1320.
- Pruebas nuevas de v2:
  - Fondo restado una sola vez con retranqueo 0 y 20.
  - Fondo ranurado y sin fondo, sin cambios.
  - Repisas del nicho y corredera, con los límites 457 (cabe) y 458 (no cabe).
  - Huecos iguales en las 11 plantillas × 1, 2, 3 y 5 entrepaños × 3 montajes.
  - Cuerpo delante del fondo y sin pasar del frente en 6 plantillas.
  - Fondo ranurado igual a v1 salvo la altura de los entrepaños.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/engine/parametric.py` | Variables `cz` (inicio del cuerpo), `zb` (cara delantera del fondo) y `usable` (profundidad útil). En v1 valen 0, `back_space` y la expresión original, así que el resultado no cambia. Reparto de entrepaños nuevo solo en v2. |
| `backend/tests/test_kiro_parity.py` | `FIXED_IN["v2"]` añade D04, D05 y D06; código P01 con 3 comprobaciones. |
| `backend/tests/test_engine_v2.py` | 6 pruebas nuevas. |
| `.kiro/specs/integracion-motor-parametrico/validaciones-carpintero.md` | Nuevo: V1, V2 y V3. |

Sin cambios: `project_calc.py` (desde la fase 1), visor 3D, optimizador, cotización, rutas, frontend, Kiro.

## Riesgos

1. **El 3D de v2 cambia con fondo clavado.** El visor no se modificó, pero las cajas del cuerpo se desplazan 3 mm hacia delante. Es la posición correcta; no se ha revisado a ojo en el navegador.
2. **El aviso de corredera puede desaparecer en v2** en casos que v1 bloqueaba. Es más correcto, pero la holgura real depende de V2.
3. **Entrepaños en el nicho de la torre** (V3): error previo, sin corregir.
4. **Huecos negativos:** si los entrepaños no caben, v2 (como v1) los solapa sin error. Es D11, de la fase 4.
5. pytest sigue sin estar instalado aquí; todo se ejecutó con `python`.

## Pendiente en v2 (60 comprobaciones)

| Código | Comprob. | Fase |
|--------|---------:|------|
| D08 herrajes menores | 16 | 4 |
| D07 entrepaño fijo | 14 | 2 (siguiente) |
| C01 zócalo (convención) | 5 | — |
| D15 baño, tuberías | 4 | 2 |
| P01 redondeo del hueco | 3 | Según V1 |
| D09, D11, D12, D13 | 3 c/u | 2–4 |
| D10, D14 | 2 c/u | 2–4 |
| D16, D17, D18 | 1 c/u | 3–4 |
