# Integración del motor paramétrico de Kiro en Emergent — Requisitos

> Estado: **auditoría terminada, sin cambios de código.** Pendiente de autorización del fundador para empezar la fase 1 (`tasks.md`).
> Fecha: 2026-11-19. Fuentes: `<prototipo-kiro>` (solo lectura) y `backend/engine/` de Emergent (solo lectura; las pruebas se ejecutaron sobre una copia en `%TEMP%\mc_verify`).

## Objetivo

Que el despiece de Emergent tenga medidas exactas, piezas estructurales completas, cantos correctos y coherencia con el diseño 3D, tomando del motor de Kiro lo que esté mejor resuelto y demostrado, sin romper el optimizador ni la cotización.

## Requisitos

### R1. Medidas exactas
1. Cada pieza debe tener tres medidas: solicitada, de corte y terminada real prevista (modelo de Kiro).
2. La medida de corte debe descontar el grosor real de cada canto que lo exija, según el material de canto asignado a ese borde, no un valor global.
3. Los cálculos no deben perder precisión: 556,55 mm debe seguir siendo 556,55 mm (hoy Emergent devuelve 556,5).
4. La posición 3D de cada pieza debe salir de las mismas medidas que el despiece (sin cajas de 253,666 frente a 253,7 en la lista).

### R2. Piezas estructurales completas y bien colocadas
1. Los entrepaños deben repartirse en huecos iguales, descontando su propio espesor.
2. La profundidad de los entrepaños no debe descontar el fondo dos veces.
3. El fondo, los laterales y los frentes deben quedar sin huecos ni solapes en 3D, con cualquier tipo de montaje de fondo.
4. Deben distinguirse entrepaños fijos (estructurales, atornillados) y regulables (sobre soportes).

### R3. Cantos
1. Cada borde de cada pieza indica si lleva canto, qué material y si descuenta en corte.
2. Los metros de canto se calculan sobre la medida de corte, por material de canto.

### R4. Herrajes y reglas
1. Tornillos de unión, bisagras, patas, clips, soportes de entrepaño y colgadores deben salir del despiece, con reglas documentadas.
2. Las reglas deben producir advertencias con código (`advertencia_*`), errores de geometría que detienen el cálculo (`error_geometria_*`) y herrajes pendientes (`herraje_pendiente_*`).

### R5. Compatibilidad
1. El optimizador (`engine/optimizer.py`) y la cotización (`engine/pricing.py`, `project_calc.py`) deben seguir recibiendo `length`, `width`, `cut_length`, `cut_width`, `qty`, `edges`, `edge_m`, `grain`, `thickness`, `role`, `boxes`.
2. Los proyectos guardados en MongoDB deben seguir abriéndose y dando el mismo resultado mientras no se migren.
3. Las funciones de Emergent que Kiro no tiene (cajones, nicho de torre, barra de colgar, frentes con veta continua) no se pierden.

### R6. Sustitución segura
1. El motor actual no se sustituye hasta que el nuevo pase pruebas comparativas con módulos idénticos y con los casos de referencia de Kiro (`docs/architecture/motor-despiece.md` §5).
2. Cada proyecto guarda la versión del motor con que se calculó (`engine_version`).
3. El cambio se activa por módulo o por proyecto y se puede revertir.

## Fuera de alcance de esta auditoría
- Cambios en Kiro, en el backend, en el motor, en la cotización, en el optimizador o en el visor 3D.
- Instalaciones y despliegues.
