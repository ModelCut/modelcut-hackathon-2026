# Resultados de la fase 3 — validación geométrica (motor v2)

Fecha: 2026-11-19. Estado: **implementada en v2, v2 desactivada, sin desplegar.** v1 sin cambios.

## Qué valida v2

Todos son errores (`level: "error"`). `project_calc.py` ya marca el proyecto como no fabricable cuando hay un error, y el editor ya los muestra en la lista de avisos con el contador "N error(es) a corregir". No hizo falta tocar la cotización ni el frontend. Cada error lleva `parts` con los ids de las piezas afectadas.

| Código | Cuándo | Mensaje (ejemplo real) |
|--------|--------|------------------------|
| `interference` | Dos piezas visibles se solapan con volumen y no es una unión legítima | «Estante 1» y «Lateral» se superponen (2.0 × 18.0 × 527.0 mm). |
| `outside_module` | Una pieza sale del módulo (ancho, alto o fondo total con frentes) | «Repisa de nicho 2» sale del módulo (eje y). |
| `shelf_in_niche` | Un entrepaño invade la zona reservada al electrodoméstico (de la cara inferior de la repisa baja a la cara superior de la alta) | Entrepaño(s) 2 dentro del nicho del electrodoméstico (de 900 a 1518 mm). Reparto alrededor del nicho pendiente de definir. |
| `shelves_no_space` | El espesor de los entrepaños llena o supera el alto libre (hueco ≤ 0) | 30 entrepaños de 18 mm (540 mm) no caben en 364 mm de alto libre. |
| `non_positive_dimension` | Una pieza tiene medida nominal o de corte ≤ 0 | «Frente cajón 1» tiene una medida nula o negativa (…). |

### Uniones legítimas frente a superposiciones

- **Contacto:** dos caras que se tocan (solape ≤ 0,01 mm en algún eje) no son interferencia.
- **Unión legítima:** el fondo ranurado entra en una pieza del cuerpo hasta `groove_depth` (8 mm) y con el espesor del fondo. Es la única unión con penetración que construye Emergent.
- **No se acepta** ningún otro solape: un fondo que entra más que la ranura, un fondo ranurado dentro de una puerta, un fondo clavado que se solapa con el cuerpo, etc.
- La lista de uniones legítimas queda como pregunta V6.

### Sin errores duplicados

- Un entrepaño dentro del nicho se informa solo como `shelf_in_niche`, no también como interferencia con la repisa.
- Si los entrepaños no caben, solo se informa `shelves_no_space`: sus posiciones ya no tienen sentido, así que no se comprueban sus solapes.

### Sin falsos positivos

En un barrido de 11 plantillas × 2 juegos de espesores × 5 montajes (ranurado, encima, clavado, sin fondo, como Kiro) × 5 juegos de medidas, el único error fue el entrepaño de la torre dentro del nicho. Es el error conocido V3.

**v2 no redistribuye los entrepaños** alrededor del nicho; solo bloquea el módulo. La redistribución está pendiente del carpintero de referencia (V3).

## Pruebas

```
test_kiro_parity.py      v1: 300  PASS=186  XFAIL=114  FAIL=0  XPASS=0   (sin cambios)
                         v2: 300  PASS=242  XFAIL=58   FAIL=0  XPASS=0   (fase 2: 240 / 60)
test_interference_v2.py  21/21   (nuevo)
test_engine_v2.py        17/17
test_engine.py           12/12
v1 frente al respaldo: 924 build_module + 2 compute_project, JSON idéntico byte a byte
```

**Paridad**, 2 comprobaciones más en v2:
- **D11 corregido en v2:** K-L-30-entrepanos (30 entrepaños en 400 mm) ahora da error, como Kiro.
- **B-L-fondo-120 coincide con Kiro por otra regla:** Kiro da error por falta de sitio tras las tuberías; v2, porque los travesaños se solapan 83 mm. Está listado en `COINCIDENT` con su motivo; la causa D15 sigue abierta.
- **Reetiquetado:** B-L-13-entrepanos y B-L-fondo-120 pasaron de D11 a D15. Los errores de Kiro en esos casos vienen de las reglas de baño (zona del sifón y tuberías), no de que los entrepaños no quepan. v1 sigue con 114 fallos esperados.

**Pruebas nuevas** (`test_interference_v2.py`, 21):
- Reglas con cajas sintéticas: contacto, solape con su tamaño, ranura de hasta 8 mm aceptada y de 12 mm rechazada, ranura sin fondo ranurado, fondo dentro de una puerta, pieza fuera del módulo, piezas ocultas y accesorios.
- Sin falsos positivos en las plantillas, incluido que la ranura real existe y se acepta.
- Entrepaños que no caben: el caso de 30 sin errores duplicados; los límites de 0 y 1 mm; un tablero de 25 en vez de 18; un entrepaño más ancho que el interior; una medida negativa.
- Nichos: la torre por defecto bloqueada, un entrepaño fuera del nicho válido, un entrepaño que toca la repisa válido, un nicho que sale del módulo.
- Travesaños que se solapan con 117 mm útiles y que se tocan con 200.
- v1 sin validación geométrica.
- Proyecto: con v2 la torre no es fabricable y el error lleva `module_id`; con v1 no cambia.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/engine/interference.py` | Nuevo: solapes, unión de ranura, piezas fuera del módulo. |
| `backend/engine/parametric.py` | Solo en v2: error `shelves_no_space`, `_geometry_errors_v2` (medidas no positivas, nicho, interferencias). `total_depth` se calcula una vez (mismo valor). |
| `backend/tests/test_interference_v2.py` | Nuevo, 21 pruebas. |
| `backend/tests/test_kiro_parity.py` | D11 corregido en v2; reetiquetado D11 → D15; lista `COINCIDENT`. |
| `validaciones-carpintero.md` | V3 ampliada; nuevas V4 (hueco mínimo), V5 (travesaños en muebles poco profundos) y V6 (uniones legítimas). |

Sin cambios: visor 3D, optimizador, cotización (`pricing.py`, `project_calc.py`), rutas, frontend, Kiro.

## Riesgos

1. **La torre por defecto no es fabricable en v2** hasta decidir V3. Es intencionado (el entrepaño está dentro del nicho), pero bloqueará cualquier torre si v2 se activa antes de esa decisión.
2. **Las piezas de la caja de cajón no se comprueban**, porque Emergent no les da posición 3D (`boxes` vacías). Una corredera que no cabe se sigue detectando por `slide_depth`.
3. **Solo se comprueban piezas dentro de un mismo módulo.** Las colisiones entre módulos y con obstáculos siguen en `project_calc.py`, sin cambios.
4. Puede haber falsos positivos con uniones nuevas que se modelen en el futuro (V6).
5. pytest sigue sin estar instalado aquí; todo se ejecutó con `python`.

## Pendiente en v2 (58 comprobaciones)

| Código | Comprob. | Fase |
|--------|---------:|------|
| D08 herrajes menores | 16 | 4 |
| D07 entrepaño fijo | 14 | 2 |
| D15 baño, tuberías | 5 | 2 |
| C01 zócalo (convención) | 5 | — |
| P01 redondeo del hueco | 3 | Según V1 |
| D09, D12, D13 | 3 c/u | 2–4 |
| D10, D14 | 2 c/u | 2–4 |
| D16, D17, D18 | 1 c/u | 3–4 |
