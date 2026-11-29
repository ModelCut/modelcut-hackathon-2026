"""Aptitud para fabricar (DEV-028d): motivos concretos por los que un diseño no puede pasar a una orden de fabricación.

Solo lee el resultado del motor (compute_project); no calcula medidas ni cambia reglas. Condiciones:
- ningún aviso del motor de nivel «error»;
- ninguna medida de corte con decimales (aviso `cut_decimal`, solo proyectos con el perfil nuevo).
Cada motivo indica, cuando el motor lo informa, el espacio, el módulo y las piezas afectadas.

Medidas del espacio sin confirmar en obra (decisión del fundador, 2026-11-25): para el concurso NO impiden despiece,
cotización ni fabricación. La comprobación se conserva (REQUIRE_CONFIRMED_MEASUREMENTS) para convertirla después del
concurso en un recordatorio informativo, nunca en un requisito. El campo `measurements_confirmed` y los datos
históricos no cambian; las revisiones guardadas con el motivo antiguo se filtran al leerlas (`effective`).
"""

BLOCKING_CODES = {"cut_decimal"}  # avisos de nivel «warning» que también impiden fabricar (centro de corte: mm enteros)
UNCONFIRMED_CODE = "measurements_unconfirmed"
REQUIRE_CONFIRMED_MEASUREMENTS = False
SUMMARY_LIMIT = 5


def _unconfirmed_msg(space_name):
    return f"Medidas sin confirmar en obra en «{space_name}»."


def effective(fab):
    """Aptitud guardada (p. ej. en una revisión anterior) sin los motivos que ya no impiden fabricar. None si no hay."""
    if not isinstance(fab, dict):
        return None
    issues = [i for i in fab.get("issues") or [] if REQUIRE_CONFIRMED_MEASUREMENTS or i.get("code") != UNCONFIRMED_CODE]
    return {"ok": not issues, "issues": issues}


def fabrication_check(spaces, compute) -> dict:
    """{"ok": bool, "issues": [{code, level, msg, space_id, space_name, module_id, module_name, parts}]}."""
    spaces = spaces or []
    where = {m.get("id"): (sp, m) for sp in spaces for m in (sp.get("modules") or [])}
    part_names = {p.get("id"): p.get("name") for p in (compute or {}).get("parts", [])}
    issues = []
    if REQUIRE_CONFIRMED_MEASUREMENTS:
        for sp in spaces:
            if not sp.get("measurements_confirmed"):
                issues.append({"code": UNCONFIRMED_CODE, "level": "error", "msg": _unconfirmed_msg(sp.get("name") or ""),
                               "space_id": sp.get("id"), "space_name": sp.get("name"), "module_id": None, "module_name": None, "parts": []})
    for w in (compute or {}).get("warnings", []):
        if w.get("level") != "error" and w.get("code") not in BLOCKING_CODES:
            continue
        mid = w.get("module_id") or next(iter(w.get("module_ids") or []), None)
        sp, mod = where.get(mid, (None, None))
        parts = [part_names.get(pid) or pid for pid in (w.get("parts") or [])]
        issues.append({"code": w.get("code"), "level": w.get("level"), "msg": w.get("msg", ""),
                       "space_id": sp.get("id") if sp else None, "space_name": sp.get("name") if sp else None,
                       "module_id": mid, "module_name": mod.get("name") if mod else None, "parts": parts})
    return {"ok": not issues, "issues": issues}


def not_fabricable_message(check) -> str:
    """Mensaje del servidor con los motivos (los del motor, tal cual: el frontend los traduce)."""
    issues = check.get("issues") or []
    shown = " ".join(i["msg"] for i in issues[:SUMMARY_LIMIT])
    more = f" (+{len(issues) - SUMMARY_LIMIT} más)" if len(issues) > SUMMARY_LIMIT else ""
    return f"El diseño no está listo para fabricar ({len(issues)} motivo(s)): {shown}{more}"


# ---------------------------------------------------------------- huella técnica del diseño (órdenes duplicadas)
# Campos de cada pieza que importan para fabricar (salida determinista del motor). No entran precios, nombres de
# módulo, notas, estados ni navegación: cambiarlos no es un diseño nuevo.
PART_FIELDS = ("id", "module_id", "material_id", "edgeband_id", "qty", "length", "width", "cut_length", "cut_width",
               "thickness", "grain", "grain_group", "group_order", "edges")
CUT_DEFAULTS = {"kerf": 4, "trim": 10, "priority": "min_waste"}  # igual que el despiece (PartsPanel)


def design_fingerprint(parts, cut_settings=None) -> str:
    """Huella del contenido técnico que se envía a fabricar: piezas (medidas, cantidades, material, canto, veta) y
    ajustes de corte. Dos diseños con la misma huella son la misma orden aunque el número de versión sea distinto
    (cada guardado sube la versión, también los de precios o navegación)."""
    import hashlib
    import json
    rows = sorted(([p.get(k) for k in PART_FIELDS] for p in parts or []), key=lambda r: json.dumps(r, sort_keys=True, default=str))
    cs = {**CUT_DEFAULTS, **{k: v for k, v in (cut_settings or {}).items() if k in CUT_DEFAULTS and v is not None}}
    raw = json.dumps([rows, [cs[k] for k in sorted(cs)]], sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def order_fingerprint(mo):
    """Huella de una orden guardada: la registrada al crearla o, en las órdenes con despiece guardado anteriores a
    esta corrección, la calculada a partir de ese despiece. Órdenes sin despiece guardado: None (no comparables)."""
    if mo.get("design_fingerprint"):
        return mo["design_fingerprint"]
    if mo.get("parts") is not None:
        return design_fingerprint(mo["parts"], (mo.get("design") or {}).get("cut_settings"))
    return None


# ---------------------------------------------------------------- avisos de precio de elementos justificados
def drop_justified_price_warnings(compute, materials) -> None:
    """DEV-028d: el motor avisa de un material o herraje sin precio (o en 0) aunque en Costes esté marcado como
    suministrado por el cliente, no aplica o incluido en otro coste. Esos avisos se quitan del resultado que ve el
    usuario; el motor, sus fórmulas y la foto golden no cambian. Se mantienen los avisos de lo que sí se cobra."""
    from engine.pricing import JUSTIFIED_ZERO
    lines = ((compute or {}).get("pricing") or {}).get("lines", [])
    justified = {ln.get("key") for ln in lines if ln.get("justification") in JUSTIFIED_ZERO}
    if not justified:
        return
    mat_msgs = {f"El material «{(materials.get(k.split(':', 1)[1]) or {}).get('name')}» no tiene precio configurado."
                for k in justified if k.startswith("board:")}

    def keep(w):
        if w.get("code") == "hardware_no_price" and f"hw:{w.get('hardware_id')}" in justified:
            return False
        if w.get("code") == "no_price" and w.get("msg") in mat_msgs:
            return False
        return True
    compute["warnings"] = [w for w in compute.get("warnings", []) if keep(w)]
