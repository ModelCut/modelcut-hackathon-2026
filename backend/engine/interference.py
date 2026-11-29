"""Validación geométrica del motor v2: piezas que se superponen o salen del módulo.

Solo la usa `build_module` con engine_version="v2". Trabaja sobre las cajas 3D de las piezas
([x, y, z, ancho, alto, fondo], mm, origen abajo-izquierda-atrás del módulo).

Reglas:
- Dos caras que se tocan no son una interferencia (solape <= EPS en algún eje).
- Unión constructiva legítima: el fondo ranurado entra en las piezas del cuerpo hasta la
  profundidad de la ranura (`groove_depth`) y con el espesor del fondo. Es la única que hoy
  construye Emergent. Cualquier otro solape con volumen es un error.
"""

EPS = 0.01  # mm: tolerancia de contacto; las cajas de v2 están cuantizadas a 0,001 mm


def _overlap(a, b):
    """Dimensiones (x, y, z) del solape de dos cajas, o None si solo se tocan o están separadas."""
    dims = []
    for i in range(3):
        lo = max(a[i], b[i])
        hi = min(a[i] + a[i + 3], b[i] + b[i + 3])
        if hi - lo <= EPS:
            return None
        dims.append(hi - lo)
    return dims


def _is_groove_joint(pa, pb, ov, ctx):
    if ctx["back_mount"] != "groove":
        return False
    back, other = (pa, pb) if pa["id"].endswith("-back") else (pb, pa) if pb["id"].endswith("-back") else (None, None)
    if back is None or other["role"] != "carcass":
        return False
    ox, oy, oz = ov
    return oz <= ctx["back_thickness"] + EPS and min(ox, oy) <= ctx["groove_depth"] + EPS


def _label(pt, i):
    return pt["name"] if len(pt["boxes"]) == 1 else f"{pt['name']} {i + 1}"


def check(parts, ctx, skip_pairs=(), skip_ids=()):
    """Errores de interferencia y de piezas fuera del módulo.

    ctx: width, height, depth_total, back_mount, back_thickness, groove_depth.
    skip_pairs: pares de sufijos de id ya informados con un error más claro (p. ej. ("-shelf", "-niche")).
    skip_ids: piezas que no se comprueban porque su posición ya no tiene sentido (p. ej. entrepaños que no caben).
    """
    errors = []
    items = [(pt, i, b) for pt in parts if pt.get("visible", True) and pt["role"] != "accessory"
             and pt["id"] not in skip_ids for i, b in enumerate(pt["boxes"])]
    skip = {frozenset(s) for s in skip_pairs}
    lim = (ctx["width"], ctx["height"], ctx["depth_total"])

    for pt, i, b in items:
        out = [ax for ax, k in zip("xyz", range(3)) if b[k] < -EPS or b[k] + b[k + 3] > lim[k] + EPS]
        if out:
            errors.append({"level": "error", "code": "outside_module", "parts": [pt["id"]],
                           "msg": f"«{_label(pt, i)}» sale del módulo (eje {', '.join(out)})."})

    seen = set()
    for a in range(len(items)):
        pa, ia, ba = items[a]
        for c in range(a + 1, len(items)):
            pb, ib, bb = items[c]
            sa, sb = pa["id"][pa["id"].rfind("-"):], pb["id"][pb["id"].rfind("-"):]
            if frozenset((sa, sb)) in skip:
                continue
            ov = _overlap(ba, bb)
            if ov is None or _is_groove_joint(pa, pb, ov, ctx):
                continue
            key = (pa["id"], ia, pb["id"], ib)
            if key in seen:
                continue
            seen.add(key)
            errors.append({"level": "error", "code": "interference", "parts": [pa["id"], pb["id"]],
                           "msg": f"«{_label(pa, ia)}» y «{_label(pb, ib)}» se superponen "
                                  f"({ov[0]:.1f} × {ov[1]:.1f} × {ov[2]:.1f} mm)."})
    return errors
