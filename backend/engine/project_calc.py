"""Project calculation pipeline: modules -> parts -> cutting -> hardware -> costs. Single source of truth."""
import os

from engine.calc_profiles import LEGACY_PROFILE, PROFILES, profile_of, rules_for
from engine.parametric import DEFAULT_RULES, TEMPLATES, build_module, hinges_per_door, usable_depth
from engine.rule_values import clean_rules, unusable_dims
from engine.measures import part_measures

# Motor v2 experimental: solo si el servidor lo permite Y el proyecto (o la empresa) lo pide.
V2_ENV_FLAG = "MODELCUT_ENGINE_V2"


def engine_version_for(project: dict, prefs: dict) -> str:
    wanted = project.get("engine_version") or prefs.get("engine_version") or "v1"
    return "v2" if wanted == "v2" and os.environ.get(V2_ENV_FLAG) == "1" else "v1"


SLIDE_MARGIN = 30  # mm entre la corredera y el fondo del mueble; regla existente de Emergent (sentido pendiente: V2)


def effective_params(mod: dict) -> dict:
    """Parámetros con los que el motor calcula el módulo: los de la plantilla, sobrescritos por los guardados."""
    tpl = TEMPLATES.get(mod.get("template"), TEMPLATES["custom"])
    return {**tpl["defaults"], **(mod.get("params") or {})}


def select_slide_length(mod: dict, slide, back_thickness, rules: dict, version: str) -> dict:
    """Longitud de corredera del catálogo para el módulo (fase 7B, S1 y S2).

    Solo elige entre las longitudes que figuran en specs.lengths de la corredera asignada. El límite es el
    mismo para elegir y para validar: no supera la profundidad útil del motor (según el montaje del fondo) ni
    el fondo efectivo menos SLIDE_MARGIN. Sin longitudes en el catálogo devuelve length=None (el motor usa su
    valor por defecto). Si ninguna cabe, devuelve un error y la más corta del catálogo, para que el despiece
    use una longitud real; no se inventa otra.
    """
    lengths = sorted((slide or {}).get("specs", {}).get("lengths") or [], reverse=True)
    out = {"length": None, "source": None, "error": None, "lengths": lengths}
    if not lengths:
        return out
    depth = float(effective_params(mod)["depth"])
    usable = usable_depth(depth, back_thickness, {**rules, **(mod.get("rules") or {})}, version)
    limit = min(depth - SLIDE_MARGIN, usable)
    fit = [l for l in lengths if l <= limit]
    if fit:
        return {**out, "length": fit[0], "source": "catalog"}
    shortest = lengths[-1]
    return {**out, "length": shortest, "source": "catalog_no_fit", "error": {
        "level": "error", "code": "slide_no_fit",
        "msg": (f"{mod.get('name')}: ninguna longitud de «{slide.get('name')}» cabe "
                f"({', '.join(f'{l:g}' for l in sorted(lengths))} mm). Límite {limit:g} mm: el menor entre la "
                f"profundidad útil ({usable:g} mm) y el fondo menos {SLIDE_MARGIN} mm ({depth - SLIDE_MARGIN:g} mm).")}}


def slide_length_note(sel: dict, rules: dict, mod: dict, slide_id, slide) -> str:
    """S3: explica de dónde sale la longitud de corredera cuando no viene del catálogo."""
    if sel["source"]:
        return ""
    length = {**DEFAULT_RULES, **rules, **(mod.get("rules") or {})}["slide_length"]
    if "slide_length" in rules or "slide_length" in (mod.get("rules") or {}):
        return f"Los {length:g} mm de corredera vienen de la configuración (slide_length), no de datos del fabricante."
    if not slide_id:
        why = "no hay corredera asignada"
    elif not slide:
        why = "la corredera asignada no existe en el catálogo"
    else:
        why = "la corredera asignada no tiene longitudes en sus especificaciones"
    return f"Los {length:g} mm de corredera son el valor predeterminado del motor, no un dato verificado del fabricante: {why}."


def rule_sources(used: dict, module_rules: dict, catalog_keys, company_rules: dict, profile: str) -> dict:
    """Reglas efectivas de un módulo y su origen (paso 1.6), para mostrarlas en la interfaz sin repetir la precedencia.

    `used` son las reglas que el motor aplicó de verdad (build_module devuelve su mezcla en res["rules"]); aquí solo se
    indica de qué capa viene cada una, en el mismo orden en que el motor las aplica:
    module (ajuste del módulo) > catalog (dato de la corredera del catálogo) > company (empresa) > profile > engine.
    No calcula ni cambia ningún valor.
    """
    overrides = PROFILES[profile]["rule_overrides"]
    out = {}
    for key in sorted(used):
        if key in module_rules:
            source = "module"
        elif key in catalog_keys:
            source = "catalog"
        elif key in company_rules:
            source = "company"
        elif key in overrides:
            source = "profile"
        else:
            source = "engine"
        out[key] = {"value": used[key], "source": source}
    return out


def door_hinges(parts: list, module_id: str) -> int:
    """Bisagras de las puertas que el motor generó (H3, fase 6).

    Misma regla que antes (hinges_per_door según el alto de cada puerta), multiplicada por las copias reales
    de cada pieza de puerta. Antes se multiplicaba por params.doors del módulo guardado, que puede faltar
    (el motor usa entonces el valor de la plantilla) y daba 0 bisagras.
    """
    return sum(hinges_per_door(p["length"]) * max(0, int(p["qty"]))
               for p in parts if p["id"].startswith(f"{module_id}-door"))


HW_LABEL = {"hinge": "bisagra", "slide": "corredera", "handle": "manija", "leg": "pata"}


def hardware_not_in_catalog(mod: dict, key: str, hid, qty) -> dict:
    """H8-01 (fase 8B): un herraje asignado no existe en el catálogo. No se sustituye por ningún otro."""
    return {"level": "warning", "code": "hardware_not_in_catalog", "module_id": mod["id"], "hardware": key, "hardware_id": hid,
            "msg": f"{mod.get('name')}: la {HW_LABEL.get(key, key)} asignada («{hid}») no existe en el catálogo. "
                   f"{qty} unidad(es) quedan fuera de la cotización, que está incompleta."}


def hardware_unit_price(h: dict):
    """Precio unitario de un herraje y el problema que tenga (H8-02, fase 8B). Ver parse_price."""
    return parse_price(h.get("price"))


def parse_price(raw):
    """Precio unitario de catálogo y su problema (fases 8B y 8C): (valor, None | zero | missing | invalid | negative).

    Un precio numérico válido se usa tal cual (mismo valor que antes). Sin precio, 0 o no numérico: el costo
    queda en 0 (no se inventa ninguno) y se informa el motivo. Antes, un texto no numérico hacía fallar la
    cotización entera y un NaN la dejaba en NaN. Un precio negativo se respeta tal cual.
    """
    if raw is None or raw == "":
        return 0.0, "missing"
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0.0, "invalid"
    if value != value or value in (float("inf"), float("-inf")):
        return 0.0, "invalid"
    if value == 0:
        return 0.0, "zero"
    if value < 0:
        return value, "negative"
    return value, None


def _with_status(line: dict, problem) -> dict:
    """Fase 8C: marca la línea solo si su precio tiene un problema (las líneas correctas no cambian)."""
    if problem:
        line["price_status"] = problem
    return line


_PRICE_PROBLEM = {"missing": "no tiene precio", "zero": "tiene precio 0", "invalid": "tiene un precio no válido",
                  "negative": "tiene un precio negativo"}


def hardware_price_warning(h: dict, hid, qty, problem: str, module_ids: list) -> dict:
    """H8-02: un aviso por herraje usado (no por módulo), con los módulos que lo usan."""
    cost = "su costo se registra tal cual" if problem == "negative" else "su costo no está incluido"
    return {"level": "warning", "code": "hardware_no_price", "reason": problem, "hardware_id": hid,
            "module_id": module_ids[0] if module_ids else None, "module_ids": list(module_ids),
            "msg": f"El herraje «{h.get('name')}» {_PRICE_PROBLEM[problem]} ({qty} unidad(es) en {len(module_ids)} mueble(s)): "
                   f"{cost}. La cotización está incompleta hasta configurar su precio en el catálogo."}


def legs_not_quoted(leg_qty, leg_id, hardware: dict, mod: dict):
    """Aviso si el motor genera patas que no llegan a la cotización (H4, fase 6). No asigna precio ni producto."""
    if not leg_qty or (leg_id and leg_id in hardware):
        return None
    why = "no hay ninguna pata asignada en los herrajes" if not leg_id else "la pata asignada no existe en el catálogo"
    return {"level": "warning", "code": "legs_not_quoted", "module_id": mod["id"],
            "msg": f"{mod.get('name')}: el despiece lleva {leg_qty} patas, pero {why}. "
                   f"La cotización no incluye su costo y está incompleta."}
from engine.optimizer import best_of
from engine.pricing import compute_price

ROLE_MAT = {"carcass": "carcass", "plinth": "carcass", "back": "back", "front": "front", "drawer": "drawer"}


def _mat(materials, mid):
    return materials.get(mid) if mid else None


def compute_project(project: dict, materials: dict, edgebands: dict, hardware: dict, prefs: dict, commercial: dict) -> dict:
    defaults = prefs.get("default_materials", {})
    # Perfil de cálculo (paso 1.1): sin perfil, "emergent-v1" y las mismas reglas de empresa que antes, sin añadir claves.
    profile, profile_warning = profile_of(project)
    # Paso 1.6: un null guardado (campo vaciado en la interfaz) es "sin ajuste" y se hereda; un valor inválido ya
    # guardado se ignora con un error visible, en lugar de impedir calcular y abrir el proyecto. Con reglas válidas
    # no cambia nada: clean_rules devuelve las mismas claves y valores.
    company_rules, company_errors = clean_rules(prefs.get("rules", {}))
    rules = rules_for(profile, company_rules)
    warnings, modules_out, all_parts = [], [], []
    if profile_warning:
        warnings.append(profile_warning)
    for msg in company_errors:
        warnings.append({"level": "error", "code": "rule_invalid", "msg": f"Configuración de la empresa: {msg} Se usa el valor heredado."})
    hw_count = {}
    hw_users = {}  # herraje -> módulos que lo usan (para los avisos de H8-02)
    any_unconfirmed = False
    version = engine_version_for(project, prefs)

    for sp in project.get("spaces", []):
        if not sp.get("measurements_confirmed"):
            any_unconfirmed = True
        spans = []
        for mod in sp.get("modules", []):
            # Fase 2, punto 1: un módulo guardado sin ancho, alto o fondo usable (p. ej. un campo vaciado antes de
            # esta validación) no se calcula y se informa con un error. No se inventa ninguna medida: el proyecto se
            # abre, el resto de módulos se calcula y el carpintero escribe la medida que falta.
            missing = unusable_dims(effective_params(mod))
            if missing:
                warnings.append({"level": "error", "code": "module_dims_missing", "module_id": mod.get("id"),
                                 "msg": f"{mod.get('name') or 'Módulo'}: falta {', '.join(missing).lower()} o no es un número. "
                                        "Escribe la medida del mueble; mientras tanto no se calcula su despiece."})
                continue
            if mod.get("rules") is not None:
                mod_rules, mod_errors = clean_rules(mod.get("rules"))
                if mod_errors or mod_rules != mod.get("rules"):
                    mod = {**mod, "rules": mod_rules}  # copia: el proyecto recibido no se modifica
                for msg in mod_errors:
                    warnings.append({"level": "error", "code": "rule_invalid", "module_id": mod.get("id"),
                                     "msg": f"{mod.get('name')}: {msg} Se usa el valor heredado."})
            mm = {**defaults, **{k: v for k, v in (mod.get("materials") or {}).items() if v}}
            th = {}
            for role in ("carcass", "back", "front", "drawer"):
                m = _mat(materials, mm.get(role)) or _mat(materials, mm.get("carcass"))
                if not m:
                    warnings.append({"level": "error", "code": "no_material", "msg": f"{mod.get('name')}: falta material «{role}».", "module_id": mod["id"]})
                th[role] = float(m["thickness"]) if m else {"back": 3, "front": 18, "carcass": 18, "drawer": 15}[role]
            mrules = dict(rules)
            mhw = {**prefs.get("default_hardware", {}), **{k: v for k, v in (mod.get("hardware") or {}).items() if v}}
            slide = hardware.get(mhw.get("slide"))
            catalog_keys = set()  # reglas que fija el catálogo de herrajes (solo para indicar su origen, paso 1.6)
            if slide and slide.get("specs", {}).get("clearance_total"):
                mrules["slide_clearance"] = slide["specs"]["clearance_total"]
                catalog_keys.add("slide_clearance")
            sel = select_slide_length(mod, slide, th["back"], mrules, version)
            if sel["length"] is not None:
                mrules["slide_length"] = sel["length"]
                catalog_keys.add("slide_length")
            eth = {}
            for key, role in (("edge", "body"), ("edge_front", "front")):
                eb = edgebands.get(mm.get(key)) if mm.get(key) else None
                if eb and eb.get("thickness") not in (None, ""):
                    eth[role] = eb["thickness"]
            if version == "v2":
                res = build_module(mod, th, mrules, engine_version="v2", edge_thickness=eth)
            else:
                # v1 solo usa el espesor del catálogo con el perfil ref-2026-11 (paso 1.3); si no, lo ignora.
                res = build_module(mod, th, mrules, edge_thickness=eth)
            h = res.get("hardware") or {}
            slide_note = slide_length_note(sel, mrules, mod, mhw.get("slide"), slide)
            if h.get("drawers") and sel["error"]:
                # S2: ninguna longitud del catálogo cabe. Este error sustituye al slide_depth del motor, que solo
                # repetiría el problema con la longitud más corta del catálogo.
                res["warnings"] = [w for w in res["warnings"] if w["code"] != "slide_depth"] + [sel["error"]]
            elif h.get("drawers") and slide_note:
                for w in res["warnings"]:
                    if w["code"] == "slide_depth":
                        w["msg"] = f"{w['msg']} {slide_note}"  # S3: de dónde sale la longitud
            for w in res["warnings"]:
                w["module_id"] = mod["id"]
            warnings += res["warnings"]
            if h.get("drawers") and mhw.get("slide") and not (slide and slide.get("specs", {}).get("clearance_total")):
                msg = f"{mod.get('name')}: corredera sin especificaciones verificadas; se usa la holgura del perfil."
                if slide_note:
                    msg += f" {slide_note}"
                warnings.append({"level": "info", "code": "slide_unverified", "msg": msg, "module_id": mod["id"]})
            if h:
                hinge_qty = door_hinges(res["parts"], mod["id"])
                for key, qty in (("hinge", hinge_qty), ("slide", h.get("drawers", 0)), ("handle", h.get("fronts", 0)), ("leg", h.get("legs", 0))):
                    hid = mhw.get(key)
                    if qty and hid:
                        hw_count[hid] = hw_count.get(hid, 0) + qty
                        users = hw_users.setdefault(hid, [])
                        if mod["id"] not in users:
                            users.append(mod["id"])
                        # H8-01: las patas ya avisan con legs_not_quoted (fase 6); no se duplica
                        if hid not in hardware and key != "leg":
                            warnings.append(hardware_not_in_catalog(mod, key, hid, qty))
                    elif qty and not hid and key in ("hinge", "slide"):
                        warnings.append({"level": "info", "code": f"no_{key}", "msg": f"{mod.get('name')}: sin {'bisagra' if key=='hinge' else 'corredera'} seleccionada.", "module_id": mod["id"]})
                leg_warning = legs_not_quoted(h.get("legs", 0), mhw.get("leg"), hardware, mod)
                if leg_warning:
                    warnings.append(leg_warning)
            for pt in res["parts"]:
                pt["material_id"] = mm.get(ROLE_MAT.get(pt["role"], "carcass")) or mm.get("carcass")
                pt["space_id"] = sp["id"]
                pt["module_name"] = mod.get("name")
                pt["edgeband_id"] = mm.get("edge_front") if pt["role"] == "front" else mm.get("edge")
            if profile != LEGACY_PROFILE:
                # Paso 1.4-3: diseño, corte, terminada estimada y desviación por pieza (solo informa; proyectos con
                # perfil nuevo). Aviso si alguna medida de corte tiene decimales (proveedores que cortan en mm enteros).
                workshop = bool((res.get("rules") or {}).get("edge_deduct_cut"))
                decimal_cut = []
                for pt in res["parts"]:
                    if pt["role"] == "accessory":
                        continue
                    pt["measures"] = part_measures(pt, workshop, eth)
                    if not (pt["measures"]["length"]["cut_integer"] and pt["measures"]["width"]["cut_integer"]):
                        decimal_cut.append(pt["name"])
                if decimal_cut:
                    names = sorted(set(decimal_cut))
                    # Alcance del MVP (2026-11-23): el centro de corte trabaja en mm enteros. Este aviso bloquea la orden
                    # de fabricación (routes/projects.create_mo); ninguna medida se corrige automáticamente.
                    warnings.append({"level": "warning", "code": "cut_decimal", "module_id": mod["id"],
                                     "msg": f"{mod.get('name')}: medidas con decimales en {', '.join(names[:6])}"
                                            f"{' y otras' if len(names) > 6 else ''}. El centro de corte trabaja en milímetros "
                                            "enteros: corrige estas medidas; mientras tanto no se puede crear la orden de fabricación."})
            all_parts += [p for p in res["parts"] if p["role"] != "accessory"]
            modules_out.append({"id": mod["id"], "space_id": sp["id"], "name": mod.get("name"), "template": mod.get("template"),
                                "x": mod.get("x", 0), "z": mod.get("z", 0), "rotation": mod.get("rotation", 0), "wall": mod.get("wall", "A"),
                                "elevation": float(res["params"].get("elevation") or 0), "outer": res["outer"], "parts": res["parts"],
                                "materials": mm, "visible": mod.get("visible", True), "visual_only": mod.get("visual_only", False)})
            if profile != LEGACY_PROFILE:
                # Paso 1.6: reglas efectivas y su origen, solo con perfil nuevo (los proyectos antiguos no cambian).
                modules_out[-1]["effective_rules"] = rule_sources(res.get("rules") or {}, mod.get("rules") or {}, catalog_keys,
                                                                  company_rules, profile)
            W = res["outer"]["width"]
            x = float(mod.get("x") or 0)
            el = float(res["params"].get("elevation") or 0)
            spans.append((x, x + W, el, el + res["outer"]["height"], mod.get("name"), mod.get("wall", "A"), mod["id"],
                          res["outer"].get("total_depth", res["outer"]["depth"])))
            sw = float(sp.get("width") or 0)
            if sw and x + W > sw + 0.5:
                warnings.append({"level": "error", "code": "exceeds_space", "msg": f"{mod.get('name')} supera el ancho disponible ({x + W:.0f} > {sw:.0f} mm).", "module_id": mod["id"]})
            sh = float(sp.get("height") or 0)
            if sh and el + res["outer"]["height"] > sh + 0.5:
                warnings.append({"level": "error", "code": "exceeds_height", "msg": f"{mod.get('name')} supera la altura disponible.", "module_id": mod["id"]})
            for ob in sp.get("obstacles", []):
                ox, ow = float(ob.get("x") or 0), float(ob.get("width") or 0)
                oy, oh = float(ob.get("y") or 0), float(ob.get("height") or 0)
                if ow and x < ox + ow and ox < x + W and (not oh or (el < oy + oh and oy < el + res["outer"]["height"])):
                    warnings.append({"level": "warning", "code": "obstacle", "msg": f"{mod.get('name')} coincide con «{ob.get('label') or ob.get('type')}». Verifica en obra.", "module_id": mod["id"]})
        for i in range(len(spans)):
            for j in range(i + 1, len(spans)):
                a, b = spans[i], spans[j]
                if a[5] == b[5] and a[0] < b[1] - 0.5 and b[0] < a[1] - 0.5 and a[2] < b[3] - 0.5 and b[2] < a[3] - 0.5:
                    # DEV-025: misma detección (misma pared, tolerancia 0,5 mm). Solo se añaden los dos módulos y la zona
                    # de intersección (mm, coordenadas de la pared: x a lo largo, y desde el suelo, z desde la pared hasta
                    # el menos profundo de los dos), para resaltarla en 2D y 3D. No cambia ninguna medida.
                    zone = {"wall": a[5], "x0": max(a[0], b[0]), "x1": min(a[1], b[1]), "y0": max(a[2], b[2]), "y1": min(a[3], b[3]),
                            "z0": 0.0, "z1": min(a[7], b[7])}
                    warnings.append({"level": "error", "code": "collision", "msg": f"Colisión entre «{a[4]}» y «{b[4]}».", "module_id": b[6],
                                     "module_ids": [a[6], b[6]], "zone": zone})

    cs = {**{"kerf": 4, "trim": 10, "priority": "min_waste"}, **(project.get("cut_settings") or {})}
    by_mat = {}
    for p in all_parts:
        by_mat.setdefault(p["material_id"], []).append(p)
    cutting, lines = [], []
    for mid, plist in by_mat.items():
        m = materials.get(mid)
        if not m:
            continue
        for p in plist:
            if not m.get("has_grain"):
                p["grain"] = "none"
        best, alts = best_of(plist, float(m["board_length"]), float(m["board_width"]), cs["kerf"], cs["trim"], cs["priority"])
        warnings += best["warnings"]
        cutting.append({"material_id": mid, "material_name": m["name"], "thickness": m["thickness"], "color": m.get("color"), **best, "alternatives": alts})
        price, price_problem = parse_price(m.get("price_per_board"))
        if not price:
            warnings.append({"level": "warning", "code": "no_price", "msg": f"El material «{m['name']}» no tiene precio configurado."})
        lines.append(_with_status({"key": f"board:{mid}", "group": "Tableros", "label": f"{m['name']} — {best['boards_count']} tablero(s)", "qty": best["boards_count"], "unit": price, "cost": best["boards_count"] * price}, price_problem))

    edge_m = {}
    for p in all_parts:
        if p["edge_m"]:
            edge_m[p.get("edgeband_id") or "_none"] = edge_m.get(p.get("edgeband_id") or "_none", 0) + p["edge_m"]
    edge_summary = []
    for eid, meters in edge_m.items():
        eb = edgebands.get(eid)
        meters_w = round(meters * 1.1, 2)
        edge_summary.append({"edgeband_id": eid, "name": eb["name"] if eb else "Canto sin asignar", "meters": round(meters, 2), "meters_with_waste": meters_w})
        if eb:
            eprice, eproblem = parse_price(eb.get("price_per_m"))
            lines.append(_with_status({"key": f"edge:{eid}", "group": "Cantos", "label": f"{eb['name']} — {meters_w} m", "qty": meters_w, "unit": eprice, "cost": meters_w * eprice}, eproblem))
        else:
            warnings.append({"level": "info", "code": "no_edge", "msg": f"{round(meters, 1)} m de canto sin tipo asignado."})

    hw_summary = []
    for hid, qty in hw_count.items():
        h = hardware.get(hid)
        if not h:
            continue
        hw_summary.append({"hardware_id": hid, "name": h["name"], "type": h["type"], "qty": qty, "verified": bool(h.get("specs"))})
        unit, problem = hardware_unit_price(h)
        lines.append(_with_status({"key": f"hw:{hid}", "group": "Herrajes", "label": f"{h['name']} × {qty}", "qty": qty, "unit": unit, "cost": qty * unit}, problem))
        if problem:
            warnings.append(hardware_price_warning(h, hid, qty, problem, hw_users.get(hid, [])))

    pr = project.get("pricing") or {}
    n_mod = len(modules_out)
    boards_total = sum(c["boards_count"] for c in cutting)
    extra = [
        ("cutting", "Corte", pr.get("cutting", boards_total * float(commercial.get("cutting_per_board", 0)))),
        ("machining", "Mecanizado", pr.get("machining", 0)),
        ("labor", "Mano de obra", pr.get("labor", n_mod * float(commercial.get("labor_per_module", 0)))),
        ("assembly", "Montaje", pr.get("assembly", float(commercial.get("assembly_cost", 0)))),
        ("installation", "Instalación", pr.get("installation", float(commercial.get("installation_cost", 0)))),
        ("transport", "Transporte", pr.get("transport", float(commercial.get("transport_cost", 0)))),
        ("subcontracts", "Subcontrataciones", pr.get("subcontracts", 0)),
    ]
    for k, label, c in extra:
        lines.append({"key": k, "group": "Servicios", "label": label, "cost": float(c or 0)})
    for sp in project.get("spaces", []):
        ct = sp.get("countertop") or {}
        if ct.get("mode") == "included" and ct.get("length_m"):
            cprice, cproblem = parse_price(ct.get("price_per_m"))
            lines.append(_with_status({"key": f"ct:{sp['id']}", "group": "Encimera", "label": f"Encimera {ct.get('type','')} — {ct['length_m']} m", "cost": float(ct["length_m"]) * cprice}, cproblem))
    comm = {**commercial, **(project.get("commercial") or {})}
    pricing = compute_price(lines, comm, pr.get("overrides"), pr.get("line_settings"))
    errors = [w for w in warnings if w["level"] == "error"]
    out = {"modules": modules_out, "parts": all_parts, "cutting": cutting, "edges": edge_summary, "hardware": hw_summary,
           "pricing": pricing, "warnings": warnings, "fabricable": not errors and not any_unconfirmed,
           "measurements_confirmed": not any_unconfirmed, "stats": {"modules": n_mod, "parts": sum(p["qty"] for p in all_parts), "boards": boards_total}}
    if version == "v2":
        out["engine_version"] = "v2"
    if profile != LEGACY_PROFILE:
        out["calc_profile"] = profile  # el resultado del perfil original queda sin esta clave, igual que antes
    return out
