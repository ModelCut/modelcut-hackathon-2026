# Integración del motor paramétrico — Tareas

## Fase 0: arnés de paridad con Kiro — terminada (2026-11-19)

- [x] 0.1 `backend/tests/fixtures/kiro_reference_cases.json`
  - 26 casos: K1, K2, K3, C1, C2, C3, B1, B2, B3, E1, E2, E3, dos variaciones sin descuento de canto y 12 límites de `Kiro/docs/architecture/motor-despiece.md` §5.
  - Valores de Kiro sin ajustar. Traducción a Emergent: alto = cuerpo + zócalo; reglas configurables existentes `back_mount=overlay`, `edge_gap=2`, `door_gap=2`, `edge_deduct_cut=true`, `edge_thickness=0.45`; `shelf_setback=0` en clóset y estante.
  - Supuestos donde Kiro no documenta una medida (anotados en el campo `kiro` de cada caso): K3 900 × 2100; límites de entrepaños del clóset 900 × 560; C3 con alto, fondo y zócalo de C1; B3 con patas de 150.
- [x] 0.2 `backend/tests/test_kiro_parity.py`
  - Corre con pytest (`pytest tests/test_kiro_parity.py`) o sin él (`python tests/test_kiro_parity.py`, imprime el informe). En esta máquina no hay pytest y no se instaló.
  - 300 comprobaciones con id `caso:pieza:campo` (existencia, cantidad, medida solicitada, de corte, terminada, metros de canto, posición, herrajes, avisos, error de geometría, piezas sobrantes).
- [x] 0.3 Diferencias conocidas registradas como fallo esperado estricto (`KNOWN`, 19 códigos `D01`–`D18` y `C01`). Si una corrección arregla una, la prueba falla con XPASS hasta que se quite de `KNOWN`.
- [x] 0.4 Ejecución: ver `resultados-fase0.md`.

**Archivos tocados:** solo los dos nuevos de `backend/tests/` y este spec. `engine/`, `routes/` y `pdf/` son idénticos al respaldo (SHA-256). Kiro, visor 3D, optimizador y cotización sin cambios.

## Fases siguientes (cada una requiere autorización)

- [x] 1. Medidas exactas en `v2` (D01, D02, D03) — terminada el 2026-11-19, desactivada por defecto. Ver `resultados-fase1.md`.
  - [x] 1.1 `build_module(..., engine_version="v2", edge_thickness={"body", "front"})` con `Decimal`, 0,001 mm.
  - [x] 1.2 `project_calc.py`: v2 solo con `MODELCUT_ENGINE_V2=1` y `engine_version="v2"` en proyecto o empresa; grosor del canto del catálogo.
  - [x] 1.3 Paridad en v1 y v2 (600 comprobaciones), 11 pruebas de v2, v1 idéntico al respaldo.
  - [ ] 1.4 Pendiente antes de activar: columnas de medida terminada en el CSV y en la interfaz (fase 4).
- [ ] 2. Piezas estructurales en `v2`.
  - [x] 2.1 D04 profundidad con fondo clavado (también en repisas de nicho y comprobación de corredera), D05 huecos iguales, D06 cuerpo delante del fondo en 3D. Terminada el 2026-11-19, ver `resultados-fase2.md`.
  - [ ] 2.2 Decisiones pendientes del carpintero de referencia: V1 redondeo del hueco (P01), V2 holgura de corredera, V3 entrepaños de la torre con nicho. Ver `validaciones-carpintero.md`.
  - [ ] 2.3 Entrepaños fijos (D07), cantos de travesaño (D13) y de lateral suspendido (D14), baño (D15).
- [x] 3. Validación geométrica en `v2` (interferencias, nicho, entrepaños que no caben, medidas no positivas, piezas fuera del módulo). D11 corregido. Terminada el 2026-11-19, ver `resultados-fase3.md`.
  - [ ] 3.1 Decisiones pendientes del carpintero de referencia: V3 (ampliada), V4 hueco mínimo, V5 travesaños en muebles poco profundos, V6 uniones legítimas.
- [x] Auditoría de las 58 diferencias pendientes (solo lectura, 2026-11-19): A 3 · B 43 · C 12 · D 0, más H1–H6 fuera de la paridad. Ver `auditoria-pendientes-fase4.md`; preguntas V7–V13 en `validaciones-carpintero.md`.
  - [x] Paso 1 (sin el carpintero de referencia, solo v2): H1, H2, D13. Fase 5, ver `resultados-fase5.md`.
  - [x] Paso 2 (sin el carpintero de referencia, toca la cotización): H3 y H4. Fase 6, ver `resultados-fase6.md`.
  - [x] Paso 3 (sin el carpintero de referencia, solo v2): aviso `hardware_pending` sin cantidades. Fase 5.
- [ ] 4. Cantos: descuento activo en `v2`, metros sobre la medida de corte (D16), columnas nuevas en el CSV.
- [ ] 5. Herrajes y reglas: tornillos y herrajes menores (D08), patas (D09), bisagras (D10), mínimo de alto (D18), umbrales de aviso (D12), patas sin zócalo (D17).
- [ ] 6. Compatibilidad: comparación `v1`/`v2` en optimizador y cotización con `prj_closet`, `prj_cocina`, `prj_bano`.
- [ ] 7. Activación: `engine_version` en proyectos, `v2` para proyectos nuevos, recálculo opcional con diferencias visibles.
