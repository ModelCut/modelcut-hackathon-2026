# Resultados de la fase 0 — paridad con Kiro

Ejecutado el 2026-11-19 con `python backend/tests/test_kiro_parity.py` (Python 3.14.4, sin pytest, sin escribir `__pycache__`).

```
Comprobaciones: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0   (código de salida 0)
test_engine.py: 12/12
```

- **186 coinciden** con Kiro.
- **114 difieren** y todas tienen causa registrada. No hay ninguna diferencia sin explicar ni ningún fallo esperado que pase.

## Diferencias por causa

Una comprobación puede tener varias causas, por eso la suma pasa de 114.

| Código | Comprob. | Causa | Fase |
|--------|---------:|-------|------|
| D03 | 22 | Sin medida terminada real prevista | 1 |
| D01 | 17 | Redondeo a 0,1 mm en float (556,55 → 556,5) | 1 |
| D08 | 16 | Sin tornillos, clips de zócalo, soportes, colgadores ni anclajes | 4 |
| D06 | 14 | Fondo clavado: cuerpo en z = 0 en vez de z = 3 en 3D | 2 |
| D07 | 13 | Sin entrepaño fijo | 2 |
| D02 | 6 | Canto global 0,45: puerta cortada a 715,1 × 595,1 en vez de 712 × 592 | 1 |
| D04 | 6 | Fondo restado dos veces en el entrepaño (534 en vez de 537) | 2 |
| D05 | 4 | Reparto de entrepaños desigual (534 en vez de 520; 370,8 en vez de 712) | 2 |
| C01 | 4 | Zócalo de Emergent (98 mm, con canto, frente a 32 mm). Convención que se mantiene | — |
| D09 | 3 | Siempre 4 patas | 4 |
| D11 | 3 | Sin errores de geometría | 4 |
| D12 | 3 | Umbrales de aviso distintos | 4 |
| D13 | 3 | Travesaño delantero sin canto | 2 |
| D15 | 3 | Baño sin hueco para tuberías | 2 |
| D10 | 2 | Bisagras por alto, no por ancho | 4 |
| D14 | 2 | Lateral suspendido sin canto inferior | 2 |
| D16 | 1 | Metros de canto sobre la medida solicitada | 3 |
| D17 | 1 | Patas generan zócalo | 4 |
| D18 | 1 | Mínimo de alto interior bloquea casos que Kiro calcula | 4 |

## Por caso (coinciden / total)

| Caso | | Caso | | Caso | |
|------|--|------|--|------|--|
| K1 | 22/39 | C1 | 38/66 | B1 | 29/51 |
| K1-sin-descuento | 3/4 | C1-sin-descuento | 3/4 | B2 | 15/17 |
| K2 | 11/14 | C2 | 11/13 | B3 | 8/9 |
| K3 | 0/1 | C3 | 7/11 | B-L-13-entrepanos | 0/1 |
| K-L-30-entrepanos | 0/1 | C-L-puerta-600 | 4/4 | B-L-12-entrepanos | 1/1 |
| K-L-54 | 1/1 | C-L-puerta-601 | 3/4 | B-L-fondo-120 | 0/1 |
| K-L-55 | 0/1 | C-L-patas-1000 | 1/1 | E1 | 20/41 |
| | | C-L-patas-1001 | 0/1 | E2 | 0/1 |
| | | C-L-1400 | 4/4 | E3 | 2/5 |
| | | C-L-801 | 3/4 | | |

Coinciden siempre: medidas solicitadas de laterales, techo, piso, fondo y puertas; anchos interiores; posiciones x e y del cuerpo; cantidades; manillas; bisagras y patas por debajo de los límites; aviso de puerta ancha a 697 mm.

`K-L-54` coincide por casualidad: los dos dan error, pero por reglas distintas.

## Primera corrección recomendada

**D01 + D02 + D03 (medidas exactas, fase 1)**, por tres razones:

1. Explica 44 de las 114 diferencias y toca todas las piezas de todos los módulos. Las demás correcciones se comprobarían contra medidas que siguen redondeadas.
2. D02 es el error con efecto directo en taller. Con canto de 2 mm, la puerta de C1 debe cortarse a 712 × 592. Emergent la corta a 716 × 596 con su configuración por defecto (sin descuento) y a 715,1 × 595,1 con el descuento activo: entre 3,1 y 4 mm más grande en cada sentido.
3. Solo añade campos (`finished_length`, `finished_width`, grosor por borde). El optimizador y la cotización siguen recibiendo `cut_length`/`cut_width`.

Requiere que `build_module` reciba el grosor de cada canto asignado. Hoy `project_calc.py` asigna `edgeband_id` después de llamar al motor. Ese cambio en `project_calc.py` forma parte de la fase 1 y necesita tu autorización, porque toca la cotización.

Siguiente después de esa: **D04 + D05 + D06** (entrepaños y fondo en 3D). Son tres correcciones pequeñas en `parametric.py` que, tras la fase 1, hacen coincidir 21 comprobaciones más y corrigen lo que el carpintero ve en el visor.
