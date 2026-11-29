# Resultados de la fase 1 — precisión y medidas de fabricación (motor v2)

Fecha: 2026-11-19. Estado: **implementada, desactivada por defecto, sin desplegar.**

## Qué hace v2

| Diferencia | Corrección en v2 |
|------------|------------------|
| D01 precisión | Medidas nominales cuantizadas a 0,001 mm con `Decimal` (redondeo HALF_UP) en vez de `round(x, 1)` en float. Corte, terminada y metros de canto se calculan en `Decimal`. 556,55 se mantiene 556,55. |
| D02 canto | El descuento usa el grosor del canto asignado a la pieza: `edge_front` para frentes y `edge` para el resto (`edgebands[id].thickness`). Si no hay grosor, usa `rules.edge_thickness` (0,45) y avisa con `edge_thickness_default`. |
| D03 tres medidas | `length`/`width` = nominal (sin cambio de nombre), `cut_length`/`cut_width` = corte, nuevos `finished_length`/`finished_width` = corte + grosor de todos los cantos de ese sentido. Nuevo `edge_thickness` por pieza. |

Además, en v2:
- Las `boxes` 3D se cuantizan igual que el despiece, así que la caja y la pieza miden lo mismo.
- Una medida con más de 3 decimales (p. ej. 250,666…) se redondea a 0,001 y genera el aviso `precision_rounded`. Kiro, en ese caso, detiene el cálculo; Emergent sigue y avisa.

**Sin cambios en las reglas constructivas.** Fórmulas, holguras, montaje y `edge_deduct_cut=False` por defecto son los mismos en v1 y v2. Con la configuración por defecto, el corte de v2 es igual al de v1 salvo el redondeo, y la terminada crece el grosor del canto.

## Activación (desactivada)

v2 solo se usa si se cumplen **las dos** condiciones:
1. La variable de entorno del servidor `MODELCUT_ENGINE_V2=1`.
2. El proyecto (`project.engine_version`) o la empresa (`prefs.engine_version`) piden `"v2"`.

Sin la variable, un proyecto que pida v2 se calcula con v1. Con v2, el resultado lleva `engine_version: "v2"`; con v1 no se añade nada.

## Pruebas

```
test_kiro_parity.py   v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0
                      v2: 300  PASS=220  XFAIL=80   FAIL=0  XPASS=0
test_engine_v2.py     11/11
test_engine.py        12/12
v1 frente al respaldo: 924 build_module + 2 compute_project, JSON idéntico byte a byte (3 696 736 bytes)
```

- 44 comprobaciones tenían D01, D02 o D03. En v2 ninguna falla ya por esas causas: **34 pasan** y 10 siguen fallando por otra causa ya registrada.
  - 6 tenían dos causas desde la fase 0, por ejemplo corte del entrepaño D01 + D04.
  - 4 son medidas terminadas (entrepaños de K1, C1 y B1, y zócalo de C1). Pasaron de "falta el campo" (D03) a mostrar la diferencia de su medida nominal. Se etiquetaron con esa causa ya registrada (D04, D07, D15, C01). No se añadió ningún código nuevo.
- La comparación de v1 con el respaldo cubre las 11 plantillas × 2 juegos de espesores × 7 juegos de reglas × 6 juegos de parámetros. Incluye un proyecto completo que pide v2 sin la variable de entorno.

### Puertas con canto de 2 mm (C1, 600 × 720, 1 puerta)

| Configuración | Nominal | Corte | Terminada |
|---------------|---------|-------|-----------|
| v1, descuento activo | 716 × 596 | 715,1 × 595,1 ✗ | — |
| **v2, descuento activo** | 716 × 596 | **712 × 592** ✓ | **716 × 596** ✓ |
| v2, reglas actuales (holguras 1,5/3, sin descuento) | 717 × 597 | 717 × 597 | 721 × 601 |

La última fila muestra lo que ocurre hoy en producción: la puerta se corta a la medida nominal y queda 4 mm más grande tras aplicar el canto. v2 lo hace visible en la medida terminada, pero no lo cambia, porque cambiar `edge_deduct_cut` es una regla constructiva (fase 3).

### Medidas decimales

| Caso | v1 | v2 |
|------|----|----|
| Lateral 557 con canto 0,45 descontado | 556,5 | 556,55 |
| Puerta de 801 / 2 | 397,5 → corte 396,6 | 397,5 → corte 393,5 |
| Lateral sin descuento, terminada | — | 557,45 |
| Puerta de 761 / 3 | 250,7 (caja 3D 250,666…) | 250,667 (caja 3D 250,667) + aviso |

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/engine/parametric.py` | `engine_version` y `edge_thickness` opcionales en `build_module`; `_dec`, `_q`, `_finish_v2`; avisos `edge_thickness_default` y `precision_rounded`. La rama v1 es la de antes. |
| `backend/engine/project_calc.py` | `engine_version_for` (doble condición) y paso del grosor de `edge` / `edge_front` al motor solo en v2. |
| `backend/tests/test_kiro_parity.py` | Ejecuta las 300 comprobaciones en v1 y v2; `FIXED_IN["v2"] = {D01, D02, D03}`; 4 etiquetas añadidas (ver arriba). |
| `backend/tests/fixtures/kiro_reference_cases.json` | Grosor de canto por rol para v2 (cuerpo 0,45, frentes 2). |
| `backend/tests/test_engine_v2.py` | Nuevo: 11 pruebas de v2. |

Sin cambios: Kiro, visor 3D, optimizador, `pricing.py`, rutas, frontend.

## Riesgos

1. **CSV de despiece.** La columna "Largo final / Ancho final" de `/export/parts.csv` exporta la medida nominal. Con v2 la medida terminada real es otra. No se cambió (rutas fuera de alcance); debe hacerse antes de activar v2 (fase 3).
2. **Las fórmulas geométricas siguen en float.** v2 lo absorbe cuantizando a 0,001 mm en el límite de cada pieza. El error de float es del orden de 1e-13 mm, pero no es aritmética exacta de extremo a extremo como en Kiro.
3. **Un canto por pieza.** El modelo de datos de Emergent asigna un solo canto a cada pieza. Cada borde con canto usa el grosor de ese canto; no se pueden mezclar cantos distintos en una misma pieza.
4. **Grosor de canto no numérico** en el catálogo (p. ej. el texto "0,45") haría fallar el cálculo v2. El catálogo actual usa números.
5. **Cambios pequeños en el optimizador con v2:** medidas como 253,7 pasan a 253,667, y las cajas 3D cambian como mucho 0,0005 mm. Los metros de canto ganan precisión (6 decimales); los totales se siguen redondeando a 0,01 m.
6. **La interfaz no muestra la medida terminada** todavía.
7. **pytest no está instalado aquí.** Las pruebas se ejecutaron con `python`; `pytest.ini` exige `pytest-xdist`, y no se probaron con pytest.

## Diferencias pendientes en v2 (80 comprobaciones)

| Código | Comprob. | Causa | Fase |
|--------|---------:|-------|------|
| D08 | 16 | Sin tornillos, clips, soportes, colgadores ni anclajes | 4 |
| D06 | 14 | Fondo clavado desplazado en 3D | 2 |
| D07 | 14 | Sin entrepaño fijo | 2 |
| D04 | 8 | Fondo restado dos veces en el entrepaño | 2 |
| C01 | 5 | Zócalo de Emergent (convención) | — |
| D05 | 4 | Reparto de entrepaños | 2 |
| D15 | 4 | Baño sin hueco de tuberías | 2 |
| D09, D11, D12, D13 | 3 c/u | Patas, errores de geometría, umbrales, canto de travesaño | 2–4 |
| D10, D14 | 2 c/u | Bisagras, canto inferior del suspendido | 2–4 |
| D16, D17, D18 | 1 c/u | Metros de canto sobre corte, zócalo por patas, mínimo de alto | 3–4 |

Siguiente propuesta (sin iniciar): **D04 + D05 + D06** en v2.
