"""Perfiles de cálculo por proyecto (fase 1, paso 1.1).

Un perfil decide qué valores iniciales de las reglas constructivas usa un proyecto. Existe para poder cambiar los
valores iniciales en proyectos NUEVOS sin alterar los cálculos de los proyectos que ya existen.

Orden de prioridad de las reglas (de menor a mayor):
    DEFAULT_RULES del motor  <  valores del perfil  <  reglas de la empresa (prefs.rules)  <  reglas del módulo
Todas son valores iniciales editables: lo que el carpintero cambie en la empresa o en el módulo siempre prevalece.

- "emergent-v1": cálculo actual. Es el de todo proyecto sin `calc_profile` (todos los existentes). No añade nada:
  el motor recibe exactamente las mismas reglas que antes de existir los perfiles.
- "ref-2026-11": perfil de los proyectos nuevos. Los valores del carpintero de referencia se activan paso a paso, cada uno con
  autorización y pruebas propias. Aplicado: pasos 1.2 (fondos), 1.3 (cantos), 1.5 (juntas uniformes H1/H2) y 1.4 parte 1 (reparto entero de
  frentes y entrepaños).
  `planned` documenta lo pendiente; el motor no lo lee.

Este módulo no contiene fórmulas de fabricación.
"""

LEGACY_PROFILE = "emergent-v1"
NEW_PROJECT_PROFILE = "ref-2026-11"

PROFILES = {
    LEGACY_PROFILE: {
        "label": "Cálculo original de ModelCut (proyectos existentes)",
        "rule_overrides": {},
    },
    NEW_PROJECT_PROFILE: {
        "label": "Reglas de fabricación del carpintero de referencia (noviembre de 2026)",
        # Valores iniciales aplicados. Paso 1.2 (autorizado 2026-11-22), fondos ranurados, el carpintero de referencia regla 5:
        #   groove_depth 4: profundidad de la ranura en laterales, base y techo.
        #   back_insert 3:  lo que el fondo entra en cada ranura (regla nueva; sin ella se usa el cálculo original).
        #   back_inset 15:  del borde trasero del lateral a la cara trasera del fondo (lado trasero de la ranura).
        # Paso 1.3 (autorizado 2026-11-22), cantos, el carpintero de referencia regla 4:
        #   edge_deduct_cut False: el proveedor aplica los cantos y recibe medidas finales (corte = final). Se
        #     cambia con la configuración existente «Descontar canto en medida de corte» (empresa o módulo): taller.
        #   edge_thickness_source "catalog": en taller se descuenta el espesor REAL del canto asignado; si falta, error.
        # Paso 1.5 (autorizado 2026-11-22), juntas uniformes de frentes (correcciones H1 y H2 de v2, en v1):
        #   front_gaps "uniform": la puerta superior de las torres deja edge_gap arriba (H1) y entre puerta y cajón
        #     queda door_gap (H2). edge_gap (1,5) y door_gap (3) no cambian y siguen siendo editables.
        # Paso 1.4, parte 1 (autorizado 2026-11-22, el carpintero de referencia): integer_layout reparte en milímetros enteros los frentes
        #   (hacia abajo; sobrante en la holgura inferior o, en puertas en fila, en las laterales) y los huecos entre
        #   entrepaños (sobrante en el hueco inferior). No redondea fondos, cajas, estructura ni el corte en taller.
        "rule_overrides": {"groove_depth": 4, "back_insert": 3, "back_inset": 15,
                           "edge_deduct_cut": False, "edge_thickness_source": "catalog", "front_gaps": "uniform",
                           "integer_layout": True},
        "applied": {"groove_depth": "1.2", "back_insert": "1.2", "back_inset": "1.2",
                    "edge_deduct_cut": "1.3", "edge_thickness_source": "1.3", "front_gaps": "1.5",
                    "integer_layout": "1.4 (parte 1)"},
        # Valores previstos, NO aplicados (los lee la documentación y las pruebas, no el motor):
        "planned": {
            "cut_precision": {"value": 1, "step": "1.4", "source": "el carpintero de referencia, regla 10 (regla nueva)"},
            # Decisión del carpintero de referencia, 2026-11-22: el redondeo CNC es HACIA ARRIBA (no hacia abajo ni al más cercano).
            "cut_rounding": {"value": "up", "step": "1.4", "source": "el carpintero de referencia, 2026-11-22: redondeo CNC hacia arriba"},
            "edge_gap": {"value": 3, "step": "1.5", "source": "el carpintero de referencia, regla 6 (por confirmar: holgura por lado)"},
            "door_gap": {"value": 3, "step": "1.5", "source": "Por confirmar"},
        },
    },
}


def profile_of(project: dict):
    """(perfil, aviso | None). Sin perfil: el original. Perfil desconocido: el original, con un aviso visible."""
    name = (project or {}).get("calc_profile")
    if not name:
        return LEGACY_PROFILE, None
    if name not in PROFILES:
        return LEGACY_PROFILE, {"level": "warning", "code": "calc_profile_unknown",
                                "msg": f"Perfil de cálculo «{name}» desconocido: se usa el cálculo original ({LEGACY_PROFILE})."}
    return name, None


def rules_for(profile: str, company_rules: dict | None) -> dict:
    """Reglas que se pasan al motor: los valores del perfil, sustituidos por las reglas de la empresa.

    Con un perfil sin valores propios devuelve una copia de las reglas de la empresa, sin añadir ninguna clave:
    es exactamente lo que el motor recibía antes (algunos avisos dependen de qué claves están presentes).
    """
    return {**PROFILES[profile]["rule_overrides"], **(company_rules or {})}
