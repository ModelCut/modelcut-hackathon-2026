"""Trazabilidad de medidas por pieza (paso 1.4-3): diseño, corte, terminada ESTIMADA y desviación.

Solo informa: no cambia ninguna medida ni el redondeo del motor. La medida terminada es una estimación hasta que
el carpintero de referencia confirme el efecto real del canteado (repaso, presión de la canteadora, etc.).

- Proveedor (el proveedor cantea y recibe medidas finales): terminada estimada = medida de corte enviada.
- Taller (el carpintero cantea): terminada estimada = corte + espesor real del canto × lados canteados en esa
  dimensión. Si falta el espesor del canto, la terminada queda sin estimar (None); el motor ya da el error
  edge_thickness_missing.
No hay tolerancias: cualquier desviación distinta de 0 se informa tal cual, con su signo.
"""
from decimal import Decimal, InvalidOperation

_Q = Decimal("0.001")


def _dec(v):
    if v is None or isinstance(v, bool) or v == "":
        return None
    try:
        d = Decimal(repr(float(v))) if isinstance(v, float) else Decimal(str(v).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def _num(d):
    return float(d.quantize(_Q))


def is_integer_mm(v) -> bool:
    d = _dec(v)
    return d is not None and d == d.to_integral_value()


def part_measures(pt: dict, workshop: bool, edge_thickness: dict | None) -> dict:
    """Medidas de una pieza ya calculada por el motor (no la modifica).

    edge_thickness: {"body": mm, "front": mm} del catálogo (canto asignado al módulo).
    """
    e = pt.get("edges") or {}
    sides = {"length": (e.get("W1") or 0) + (e.get("W2") or 0), "width": (e.get("L1") or 0) + (e.get("L2") or 0)}
    th = None
    if workshop and (sides["length"] or sides["width"]):
        th = _dec((edge_thickness or {}).get("front" if pt.get("role") == "front" else "body"))
        if th is not None and th <= 0:
            th = None
    out = {"mode": "taller" if workshop else "proveedor", "estimated": True,
           "edge_thickness": _num(th) if th is not None else None}
    for dim, cut_key in (("length", "cut_length"), ("width", "cut_width")):
        design, cut = _dec(pt.get(dim)), _dec(pt.get(cut_key))
        n = sides[dim]
        if design is None or cut is None or (workshop and n and th is None):
            finished = None
        else:
            finished = cut + (th * n if workshop and n else 0)
        out[dim] = {"design": _num(design) if design is not None else None, "cut": _num(cut) if cut is not None else None,
                    "finished": _num(finished) if finished is not None else None,
                    "deviation": _num(finished - design) if finished is not None and design is not None else None,
                    "edged_sides": n, "cut_integer": is_integer_mm(pt.get(cut_key))}
    return out
