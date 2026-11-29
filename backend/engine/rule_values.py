"""Validación de los valores de las reglas constructivas que llegan de la interfaz (paso 1.6, corrección aislada).

No contiene fórmulas de fabricación ni valores predeterminados: solo decide si un valor es usable.

- null o texto vacío = "sin ajuste": la clave se quita y se hereda el valor de la capa anterior
  (módulo > empresa > perfil > valores del motor). Es lo que envía la interfaz al vaciar un campo numérico.
- Reglas numéricas: número finito y no negativo. Un número escrito como texto ("4" o "1,5") se convierte.
  Cualquier otro valor es inválido: al guardar se rechaza; al calcular (datos ya guardados) se ignora y se avisa.
- Las demás reglas (opciones de texto o sí/no) no se validan aquí; solo se quita su null.
"""
import math

NUMERIC_RULES = {
    "groove_depth": "Profundidad de ranura del fondo",
    "back_inset": "Separación del fondo al borde trasero",
    "back_insert": "Inserción del fondo en la ranura",
    "shelf_setback": "Retranqueo de estantes",
    "shelf_clearance": "Holgura lateral de estantes",
    "door_gap": "Separación entre puertas",
    "edge_gap": "Holgura perimetral de frentes",
    "rail_width": "Ancho de travesaños",
    "slide_clearance": "Holgura de correderas",
    "slide_length": "Largo de corredera",
    "drawer_height_clearance": "Holgura de altura de cajón",
    "edge_thickness": "Espesor de canto",
}


def _number(v):
    """Número finito, o None si el valor no es un número usable."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v if math.isfinite(v) else None
    if isinstance(v, str):
        try:
            n = float(v.strip().replace(",", "."))
        except ValueError:
            return None
        return n if math.isfinite(n) else None
    return None


def clean_rules(rules):
    """(reglas limpias, errores). No modifica el diccionario recibido.

    Las reglas válidas se devuelven tal cual (mismo valor y tipo), salvo los números escritos como texto, que se
    convierten. Con reglas sin null ni valores inválidos, el resultado es igual al recibido.
    """
    if rules is None:
        return {}, []
    if not isinstance(rules, dict):
        return {}, ["Las reglas constructivas no tienen un formato válido."]
    out, errors = {}, []
    for key, value in rules.items():
        if value is None or (isinstance(value, str) and not value.strip()):
            continue  # sin ajuste: se hereda
        if key in NUMERIC_RULES:
            n = _number(value)
            label = NUMERIC_RULES[key]
            if n is None:
                errors.append(f"«{label}» debe ser un número.")
                continue
            if n < 0:
                errors.append(f"«{label}» no puede ser negativo.")
                continue
            out[key] = n if isinstance(value, str) else value
        else:
            out[key] = value
    return out, errors


# ---------------------------------------------------------------- medidas obligatorias del módulo (fase 2, punto 1)
# Ancho, alto y fondo del mueble. Sin ellas el motor no puede calcular el módulo. No hay valores por defecto aquí: si
# la clave falta, el motor usa la de la plantilla (como siempre); si está y no es usable, es un error.
REQUIRED_DIMS = {"width": "Ancho", "height": "Alto", "depth": "Fondo"}


def clean_dims(params):
    """(parámetros, errores) para guardar. No modifica el diccionario recibido.

    Para ancho, alto y fondo presentes en `params`: null o vacío, texto no numérico, no finito, 0 o negativo son
    errores (se rechaza al guardar; ninguna medida se inventa ni se corrige). Un número escrito como texto ("600",
    "600,5") se convierte. El resto de parámetros se devuelve tal cual.
    """
    if params is None:
        return {}, []
    if not isinstance(params, dict):
        return params, ["Las medidas del mueble no tienen un formato válido."]
    out, errors = dict(params), []
    for key, label in REQUIRED_DIMS.items():
        if key not in params:
            continue
        value = params[key]
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"«{label}» es obligatorio.")
            continue
        n = _number(value)
        if n is None:
            errors.append(f"«{label}» debe ser un número.")
        elif n <= 0:
            errors.append(f"«{label}» debe ser mayor que 0.")
        elif isinstance(value, str):
            out[key] = n
    return out, errors


def unusable_dims(params) -> list:
    """Medidas obligatorias que el motor no puede leer como número (datos ya guardados). Lista de etiquetas.

    Solo detecta lo que haría fallar el cálculo (null, vacío, texto no numérico). 0 o negativo ya los informa el
    motor con su error «too_small», sin fallar: no se cambia ese comportamiento.
    """
    bad = []
    for key, label in REQUIRED_DIMS.items():
        value = (params or {}).get(key)
        try:
            float(value)
        except (TypeError, ValueError):
            bad.append(label)
    return bad
