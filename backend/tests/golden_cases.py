"""Casos de compatibilidad (golden) del motor de despiece: paso 1.0 de la fase 1.

Fija los resultados ACTUALES del motor para poder cambiarlo después sin alterar los proyectos existentes. Los datos
son ficticios: catálogo, precios y proyectos inventados para la prueba. No usa la base de datos ni credenciales.

- MODULE_CASES: build_module sobre las 11 plantillas y variantes de reglas (montaje del fondo, ensamble, descuento de
  canto, travesaños/techo, nicho, cajones, módulo demasiado pequeño). En v1 (motor por defecto) y, con el parámetro
  explícito engine_version="v2", en v2. Llamar a v2 así NO lo activa en la aplicación: la activación real sigue
  dependiendo de MODELCUT_ENGINE_V2 y del proyecto, que aquí no se tocan.
- PROJECT_CASES: compute_project (despiece, optimización de corte, cantos, herrajes, precios y avisos) con el motor
  por defecto (v1) para tres proyectos de referencia: cocina, clóset y baño.

Las medidas de estos casos son valores iniciales de las plantillas o valores editados a propósito; el motor no los
impone. Las pruebas solo comprueban que, para las mismas entradas, el resultado no cambia.
"""
import json
import os
import sys
from copy import deepcopy
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from engine.parametric import TEMPLATES, build_module  # noqa: E402
from engine import project_calc  # noqa: E402

GOLDEN_FILE = Path(__file__).resolve().parent / "fixtures" / "golden_engine.json"

# ---------------------------------------------------------------- catálogo ficticio
THICKNESS = {"carcass": 18, "back": 3, "front": 18, "drawer": 15}
V2_EDGE = {"body": 0.45, "front": 2}

MATERIALS = {
    "m_carc": {"id": "m_carc", "name": "Tablero ficticio blanco 18", "thickness": 18, "board_length": 2440, "board_width": 1830,
               "price_per_board": 100000, "has_grain": False},
    "m_front": {"id": "m_front", "name": "Tablero ficticio roble 18", "thickness": 18, "board_length": 2440, "board_width": 1830,
                "price_per_board": 150000, "has_grain": True},
    "m_back": {"id": "m_back", "name": "Fondo ficticio 3", "thickness": 3, "board_length": 2440, "board_width": 1830,
               "price_per_board": 40000, "has_grain": False},
    "m_drawer": {"id": "m_drawer", "name": "Tablero ficticio cajón 15", "thickness": 15, "board_length": 2440, "board_width": 1830,
                 "price_per_board": 0, "has_grain": False},  # precio 0 a propósito: aviso no_price
}
EDGEBANDS = {
    "e_body": {"id": "e_body", "name": "Canto ficticio 0.45", "thickness": 0.45, "price_per_m": 1200},
    "e_front": {"id": "e_front", "name": "Canto ficticio 2", "thickness": 2, "price_per_m": 3000},
}
HARDWARE = {
    "h_hinge": {"id": "h_hinge", "name": "Bisagra ficticia", "type": "hinge", "price": 5000, "specs": {}},
    "h_slide": {"id": "h_slide", "name": "Corredera ficticia con largos", "type": "slide", "price": 30000,
                "specs": {"lengths": [300, 350, 400, 450, 500], "clearance_total": 26}},
    "h_slide_plain": {"id": "h_slide_plain", "name": "Corredera ficticia sin especificaciones", "type": "slide", "price": 20000, "specs": {}},
    "h_handle": {"id": "h_handle", "name": "Manija ficticia", "type": "handle", "price": 8000, "specs": {}},
    "h_leg": {"id": "h_leg", "name": "Pata ficticia", "type": "leg", "price": 2500, "specs": {}},
    "h_push": {"id": "h_push", "name": "Push ficticio", "type": "push", "price": None, "specs": {}},  # sin precio
}
PREFS = {
    "default_materials": {"carcass": "m_carc", "front": "m_front", "back": "m_back", "drawer": "m_drawer",
                          "edge": "e_body", "edge_front": "e_front"},
    "default_hardware": {"hinge": "h_hinge", "slide": "h_slide", "handle": "h_handle"},
    "rules": {},
}
COMMERCIAL = {"margin_mode": "markup_on_cost", "margin_pct": 35, "tax_pct": 19, "discount_pct": 0, "labor_per_module": 50000,
              "cutting_per_board": 8000, "installation_cost": 120000, "transport_cost": 60000, "assembly_cost": 0}


def _mod(mid, template, x=0, wall="A", params=None, **extra):
    return {"id": mid, "name": f"{template} {mid}", "template": template, "x": x, "wall": wall,
            "params": {**deepcopy(TEMPLATES[template]["defaults"]), **(params or {})}, **extra}


# ---------------------------------------------------------------- casos de build_module
def _module_cases():
    cases = {}
    for tpl in TEMPLATES:
        cases[f"plantilla:{tpl}"] = ({"id": "m", "template": tpl, "params": {}}, {})
    base = {"id": "m", "template": "base", "params": {}}
    for mount in ("groove", "overlay", "none"):
        for asm in ("between", "over"):
            cases[f"base:fondo={mount}:ensamble={asm}"] = (base, {"back_mount": mount, "assembly": asm})
    cases["base:descuento_canto"] = (base, {"edge_deduct_cut": True})
    cases["base:techo_completo"] = ({"id": "m", "template": "base", "params": {"top": "full"}}, {})
    cases["base:holguras_editadas"] = (base, {"door_gap": 2, "edge_gap": 2, "groove_depth": 6, "back_inset": 12})
    cases["cajonera:corredera_500"] = ({"id": "m", "template": "base_drawers", "params": {}}, {"slide_length": 500})
    cases["mixto:puertas_y_cajones"] = ({"id": "m", "template": "base", "params": {"doors": 2, "drawers": 2}}, {})
    cases["torre:nicho_editado"] = ({"id": "m", "template": "tall", "params": {"niche_height": 450, "niche_bottom": 900}}, {})
    cases["estante:fondo_clavado_descuento"] = ({"id": "m", "template": "open", "params": {"shelves": 5}},
                                                 {"back_mount": "overlay", "edge_deduct_cut": True})
    cases["medidas_decimales"] = ({"id": "m", "template": "custom", "params": {"width": 601.5, "height": 799.25, "depth": 401.75,
                                                                               "doors": 2, "shelves": 2}}, {})
    cases["demasiado_pequeno"] = ({"id": "m", "template": "custom", "params": {"width": 60, "height": 60, "depth": 80}}, {})
    cases["valores_editados"] = ({"id": "m", "template": "closet", "params": {"width": 1150, "height": 2350, "depth": 600,
                                                                              "plinth": 120, "doors": 3, "drawers": 3, "shelves": 2}}, {})
    return cases


MODULE_CASES = _module_cases()


# ---------------------------------------------------------------- proyectos de referencia
def _projects():
    cocina = {"id": "p_cocina", "name": "Cocina ficticia", "spaces": [{
        "id": "s1", "name": "Cocina", "width": 3600, "height": 2400, "depth": 600, "measurements_confirmed": True,
        "obstacles": [{"type": "ventana", "label": "Ventana", "x": 1500, "width": 800, "y": 1100, "height": 900}],
        "countertop": {"type": "granito", "mode": "included", "length_m": 3.1, "price_per_m": 250000},
        "modules": [
            _mod("c1", "base", 0, hardware={"leg": "h_leg"}),
            _mod("c2", "base_drawers", 600),
            _mod("c3", "sink", 1200),
            _mod("c4", "corner", 2000),
            _mod("c5", "wall", 0),
            _mod("c6", "wall", 600, params={"height": 800}),
            _mod("c7", "tall", 2900),
        ]}]}
    closet = {"id": "p_closet", "name": "Clóset ficticio", "cut_settings": {"priority": "min_cuts", "kerf": 3, "trim": 8},
              "spaces": [{
                  "id": "s1", "name": "Habitación", "width": 2400, "height": 2500, "measurements_confirmed": False,
                  "obstacles": [], "countertop": {"mode": "excluded"},
                  "modules": [
                      _mod("k1", "closet", 0, rules={"back_mount": "overlay"}),
                      _mod("k2", "closet", 1000, params={"drawers": 0, "shelves": 3}, rules={"assembly": "over"}),
                      _mod("k3", "shoe", 1900, hardware={"handle": "h_push"}),
                      _mod("k4", "open", 1800, wall="B"),
                      _mod("k5", "open", 2300),  # se sale del ancho y choca con k3: avisos exceeds_space y collision
                  ]}]}
    bano = {"id": "p_bano", "name": "Baño ficticio", "spaces": [{
        "id": "s1", "name": "Baño", "width": 1600, "height": 2400, "measurements_confirmed": True,
        "obstacles": [{"type": "desague", "label": "Desagüe", "x": 300, "width": 100}],
        "countertop": {"mode": "visual"},
        "modules": [
            _mod("b1", "floating", 0, hardware={"slide": "h_slide_plain"}),
            _mod("b2", "custom", 900, params={"width": 500, "height": 700, "depth": 350, "doors": 1, "shelves": 2}),
            _mod("b3", "floating", 0, params={"depth": 260, "drawers": 1}, hardware={"slide": "h_slide"}, visual_only=True),
        ]}]}
    prefs_bano = deepcopy(PREFS)
    prefs_bano["rules"] = {"edge_deduct_cut": True, "groove_depth": 6}  # reglas de empresa editadas
    return {"cocina": (cocina, PREFS), "closet": (closet, PREFS), "bano": (bano, prefs_bano)}


PROJECT_CASES = _projects()


# ---------------------------------------------------------------- fotos (snapshots)
def _plain(obj):
    return json.loads(json.dumps(obj, sort_keys=True))


def module_snapshot(module, rules, version):
    kw = {"engine_version": "v2", "edge_thickness": V2_EDGE} if version == "v2" else {}
    res = build_module(deepcopy(module), THICKNESS, deepcopy(rules), **kw)
    return _plain({"parts": res["parts"], "warnings": res["warnings"], "hardware": res.get("hardware"), "outer": res["outer"],
                   "engine_version": res.get("engine_version", "v1")})


def project_snapshot(project, prefs):
    if os.environ.get(project_calc.V2_ENV_FLAG) == "1":
        raise RuntimeError(f"{project_calc.V2_ENV_FLAG}=1 en el entorno: las fotos de proyecto deben ser del motor por defecto (v1).")
    res = project_calc.compute_project(deepcopy(project), deepcopy(MATERIALS), deepcopy(EDGEBANDS), deepcopy(HARDWARE),
                                       deepcopy(prefs), deepcopy(COMMERCIAL))
    return _plain(res)


def build_all():
    out = {"modules": {}, "projects": {}}
    for name, (module, rules) in MODULE_CASES.items():
        for version in ("v1", "v2"):
            out["modules"][f"{version}|{name}"] = module_snapshot(module, rules, version)
    for name, (project, prefs) in PROJECT_CASES.items():
        out["projects"][name] = project_snapshot(project, prefs)
    return out


def diff(expected, actual, path="", limit=15):
    """Lista de rutas donde difieren dos objetos JSON (máximo `limit`)."""
    found = []

    def walk(a, b, p):
        if len(found) >= limit:
            return
        if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
            found.append(f"{p or '/'}: tipo {type(a).__name__} -> {type(b).__name__}")
        elif isinstance(a, dict):
            for k in sorted(set(a) | set(b)):
                if k not in a:
                    found.append(f"{p}/{k}: nuevo")
                elif k not in b:
                    found.append(f"{p}/{k}: desaparece")
                else:
                    walk(a[k], b[k], f"{p}/{k}")
        elif isinstance(a, list):
            if len(a) != len(b):
                found.append(f"{p}: longitud {len(a)} -> {len(b)}")
            for i, (x, y) in enumerate(zip(a, b)):
                walk(x, y, f"{p}[{i}]")
        elif a != b:
            found.append(f"{p}: {a!r} -> {b!r}")

    walk(expected, actual, path)
    return found
