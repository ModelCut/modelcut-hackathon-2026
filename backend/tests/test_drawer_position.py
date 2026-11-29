"""Posición de los cajones (params.drawer_position, autorizado 2026-11-26): "top" (predeterminado) o "bottom".

- Sin el parámetro (todos los proyectos existentes y la foto golden), el resultado es idéntico al de siempre.
- "bottom" solo cambia DÓNDE van los frentes: piezas, medidas, cantidades, cantos, herrajes y costes iguales.
- Geometría: cajones sobre el zócalo (edge_gap), puerta arriba (edge_gap bajo el borde), junta entre ambos simétrica a
  la de "top" (door_gap con juntas uniformes; 2·edge_gap + door_gap en v1 original); mm enteros en el perfil nuevo.
- Ambos perfiles (emergent-v1 y ref-2026-11) y el motor v2. En la torre con nicho no se aplica.
- Los clósets nuevos (/modules/default) llevan "bottom"; los muebles bajos de cocina, sin parámetro (arriba).
"""
import copy
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine.parametric import TEMPLATES, build_module  # noqa: E402
from engine.calc_profiles import NEW_PROJECT_PROFILE, PROFILES  # noqa: E402
from engine.project_calc import compute_project  # noqa: E402
from golden_cases import EDGEBANDS, HARDWARE, MATERIALS, PREFS  # noqa: E402

THICK = {"carcass": 18, "back": 3, "front": 18, "drawer": 15}
RULES = {"legacy": {}, "carpintero": PROFILES[NEW_PROJECT_PROFILE]["rule_overrides"]}
EPS = 1e-6


def module(template="closet", position=None, **params):
    p = {**copy.deepcopy(TEMPLATES[template]["defaults"]), **params}
    if position is not None:
        p["drawer_position"] = position
    return {"id": "m", "template": template, "params": p}


def build(mod, profile="legacy", version=None):
    return build_module(copy.deepcopy(mod), THICK, copy.deepcopy(RULES[profile]), engine_version=version)


def no_boxes(parts):
    return sorted(({k: v for k, v in p.items() if k != "boxes"} for p in parts), key=lambda p: p["id"])


def fronts(res):
    drawers = sorted((p for p in res["parts"] if "-df" in p["id"]), key=lambda p: p["id"])
    doors = [p for p in res["parts"] if p["id"].endswith("-door")]
    return drawers, doors


CASES = [("legacy", None), ("carpintero", None), ("legacy", "v2")]


@pytest.mark.parametrize("profile, version", CASES)
@pytest.mark.parametrize("template", ["closet", "base", "base_drawers", "floating", "tall", "custom"])
def test_sin_parametro_igual_que_top_y_que_un_valor_desconocido(profile, version, template):
    ref = build(module(template), profile, version)
    for pos in ("top", "arriba", "", 3):
        assert build(module(template, pos), profile, version)["parts"] == ref["parts"]


@pytest.mark.parametrize("profile, version", CASES)
@pytest.mark.parametrize("params", [{}, {"drawers": 3}, {"drawers": 1, "doors": 1}, {"height": 2187.5}])
def test_bottom_mismas_piezas_y_medidas(profile, version, params):
    top = build(module("closet", "top", **params), profile, version)
    bottom = build(module("closet", "bottom", **params), profile, version)
    assert no_boxes(top["parts"]) == no_boxes(bottom["parts"])  # medidas, cantidades, cantos, veta: iguales
    assert top["hardware"] == bottom["hardware"]  # bisagras (por alto de puerta), correderas, manijas, patas
    assert [w["code"] for w in top["warnings"]] == [w["code"] for w in bottom["warnings"]]


@pytest.mark.parametrize("profile, version", CASES)
@pytest.mark.parametrize("params", [{}, {"drawers": 3}, {"drawers": 1, "doors": 1}, {"height": 2187.5}])
def test_bottom_geometria(profile, version, params):
    mod = module("closet", "bottom", **params)
    res = build(mod, profile, version)
    r = {**RULES[profile]}
    eg, dg = r.get("edge_gap", 1.5), r.get("door_gap", 3)
    p = mod["params"]
    y0, H = float(p["plinth"]), float(p["height"])
    drawers, doors = fronts(res)
    dboxes = [d["boxes"][0] for d in drawers]
    # Frente cajón 1 sigue siendo el de arriba; el grupo empieza en edge_gap sobre el zócalo
    assert all(dboxes[i][1] > dboxes[i + 1][1] for i in range(len(dboxes) - 1))
    assert abs(dboxes[-1][1] - (y0 + eg)) < EPS
    for a, b in zip(dboxes, dboxes[1:]):  # junta entre cajones = door_gap
        assert abs(a[1] - (b[1] + b[4]) - dg) < EPS
    drawer_top = dboxes[0][1] + dboxes[0][4]
    for b in doors[0]["boxes"]:
        assert abs(b[1] + b[4] - (H - eg)) < EPS or b[1] + b[4] <= H - eg + EPS  # puerta arriba, dentro del módulo
        assert b[1] >= drawer_top + dg - EPS  # sin solaparse con los cajones
    # Mismo hueco entre puerta y cajones que en "top" (simétrico)
    top = build(module("closet", "top", **params), profile, version)
    tdr, tdo = fronts(top)
    gap_top = min(b[1] for b in [d["boxes"][0] for d in tdr]) - (tdo[0]["boxes"][0][1] + tdo[0]["boxes"][0][4])
    gap_bottom = doors[0]["boxes"][0][1] - drawer_top
    assert gap_bottom >= dg - EPS
    if not (profile == "carpintero" and "height" in params):
        assert abs(gap_top - gap_bottom) < EPS
    # Con alto decimal en el perfil nuevo el sobrante del redondeo de la puerta va a su holgura inferior: en "top" es la
    # de encima del zócalo y en "bottom" la de encima de los cajones (test_perfil_nuevo_milimetros_enteros_…).


def test_perfil_nuevo_milimetros_enteros_y_sobrante_en_las_holguras():
    res = build(module("closet", "bottom", height=2187.5), "carpintero")
    drawers, doors = fronts(res)
    for prt in drawers + doors:
        assert float(prt["length"]).is_integer() and float(prt["width"]).is_integer()
    # El sobrante del redondeo queda en la holgura entre cajones y puerta (no se pega al borde ni al zócalo)
    assert abs(drawers[-1]["boxes"][0][1] - (80 + 1.5)) < EPS
    assert abs(doors[0]["boxes"][0][1] + doors[0]["boxes"][0][4] - (2187.5 - 1.5)) < EPS


@pytest.mark.parametrize("profile", ["legacy", "carpintero"])
def test_solo_cajones_ocupan_todo_el_frente(profile):
    top = build(module("base_drawers", "top"), profile)
    bottom = build(module("base_drawers", "bottom"), profile)
    assert no_boxes(top["parts"]) == no_boxes(bottom["parts"])
    db = [d["boxes"][0] for d in fronts(bottom)[0]]
    assert abs(db[-1][1] - (100 + 1.5)) < EPS


def test_torre_con_nicho_no_cambia():
    tall = module("tall", "bottom", drawers=1)
    assert build(tall)["parts"] == build(module("tall", "top", drawers=1))["parts"]


@pytest.mark.parametrize("profile", [None, NEW_PROJECT_PROFILE])
def test_proyecto_completo_mismo_despiece_herrajes_y_costes(profile):
    def project(pos):
        mods = [{"id": "c1", "name": "Clóset", "template": "closet", "x": 0, "wall": "A",
                 "params": {**copy.deepcopy(TEMPLATES["closet"]["defaults"]), **({"drawer_position": pos} if pos else {})}}]
        p = {"id": "p", "name": "P", "spaces": [{"id": "s", "name": "Habitación", "width": 3000, "height": 2400, "depth": 600,
                                                "measurements_confirmed": True, "obstacles": [], "modules": mods}]}
        if profile:
            p["calc_profile"] = profile
        return compute_project(p, MATERIALS, EDGEBANDS, HARDWARE, copy.deepcopy(PREFS), {})
    old, top, bottom = project(None), project("top"), project("bottom")
    assert old["parts"] == top["parts"]  # sin parámetro = top
    assert no_boxes(top["parts"]) == no_boxes(bottom["parts"])
    for k in ("hardware", "edges", "cutting", "stats", "fabricable"):
        assert top[k] == bottom[k], k
    assert top["pricing"] == bottom["pricing"]
    assert [w["code"] for w in top["warnings"]] == [w["code"] for w in bottom["warnings"]]


def test_closets_nuevos_abajo_y_cocina_arriba():
    import asyncio
    from test_calc_profile import USER, _load_project_routes
    routes, _ = _load_project_routes()
    m = asyncio.run(routes.module_default({"template": "closet"}, USER))
    assert m["params"]["drawer_position"] == "bottom"
    for tpl in ("base", "base_drawers", "sink", "tall", "floating", "shoe"):
        assert "drawer_position" not in asyncio.run(routes.module_default({"template": tpl}, USER))["params"], tpl
    assert "drawer_position" not in TEMPLATES["closet"]["defaults"]  # la plantilla del motor (y la foto golden) no cambia
