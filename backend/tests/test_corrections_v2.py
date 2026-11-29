"""Correcciones técnicas de la fase 5 en el motor v2: D13, H1, H2 y herrajes pendientes.

Cada corrección se comprueba con las reglas propias de Emergent (edge_gap, door_gap, canto frontal de las
piezas del cuerpo), no con los valores de Kiro.

Uso: pytest tests/test_corrections_v2.py   o   python tests/test_corrections_v2.py
"""
import itertools
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import project_calc  # noqa: E402
from engine.parametric import DEFAULT_RULES, TEMPLATES, build_module  # noqa: E402

TH = {"carcass": 18, "back": 3, "front": 18, "drawer": 15}
GEOM = {"interference", "outside_module", "shelf_in_niche", "shelves_no_space", "non_positive_dimension"}
TOL = 1e-6


def v1(tpl, params=None, rules=None):
    return build_module({"id": "m", "template": tpl, "params": params or {}}, TH, rules)


def v2(tpl, params=None, rules=None):
    return build_module({"id": "m", "template": tpl, "params": params or {}}, TH, rules, engine_version="v2")


def part(res, suffix):
    return next((p for p in res["parts"] if p["id"] == "m" + suffix), None)


def front_boxes(res):
    return [b for p in res["parts"] if p["role"] == "front" for b in p["boxes"]]


def vertical_gaps(res):
    """Huecos entre cada frente y el frente inmediatamente encima en la misma columna (con solape en x)."""
    boxes = front_boxes(res)
    gaps = []
    for a in boxes:
        above = [b for b in boxes if b is not a and b[1] >= a[1] + a[4] - TOL
                 and min(a[0] + a[3], b[0] + b[3]) - max(a[0], b[0]) > TOL]
        if above:
            nearest = min(above, key=lambda b: b[1])
            gaps.append(nearest[1] - (a[1] + a[4]))
    return gaps


def rules_of(res):
    return res["rules"]["edge_gap"], res["rules"]["door_gap"]


# ---------------------------------------------------------------- H2: puerta y cajón

def test_door_drawer_gap_is_door_gap_in_v2():
    for rules in ({}, {"edge_gap": 2, "door_gap": 4}, {"back_mount": "overlay"}):
        r = v2("base", {"width": 600, "doors": 1, "drawers": 1}, rules)
        door, drawer = part(r, "-door")["boxes"][0], part(r, "-df1")["boxes"][0]
        eg, dg = rules_of(r)
        assert abs(drawer[1] - (door[1] + door[4]) - dg) < TOL, (rules, door, drawer)


def test_v1_keeps_the_6mm_gap():
    r = v1("base", {"width": 600, "doors": 1, "drawers": 1})
    door, drawer = part(r, "-door")["boxes"][0], part(r, "-df1")["boxes"][0]
    assert abs(drawer[1] - (door[1] + door[4]) - 6) < TOL


def test_drawer_fronts_unchanged_door_absorbs_the_difference():
    for params in ({}, {"doors": 1, "drawers": 3}):
        r1, r2 = v1("closet", params), v2("closet", params)
        for p1 in r1["parts"]:
            if p1["id"].startswith("m-df"):
                p2 = part(r2, p1["id"][1:])
                assert abs(p1["length"] - p2["length"]) < 1e-3 and abs(p1["boxes"][0][1] - p2["boxes"][0][1]) < 1e-3
        eg, _ = rules_of(r2)
        assert abs(part(r2, "-door")["length"] - (part(r1, "-door")["length"] + 2 * eg)) < 1e-3
        assert abs(part(r2, "-door")["boxes"][0][1] - part(r1, "-door")["boxes"][0][1]) < TOL  # misma base


V1_ROUND = 0.05  # v1 redondea a 0,1 mm (D01): 253,666… es 253,7 en v1 y 253,667 en v2


def test_doors_only_and_drawers_only_unchanged():
    for tpl, params in (("base", {}), ("base_drawers", {}), ("wall", {})):
        r1, r2 = v1(tpl, params), v2(tpl, params)
        for p1 in r1["parts"]:
            if p1["role"] == "front":
                p2 = part(r2, p1["id"][1:])
                assert abs(p1["length"] - p2["length"]) <= V1_ROUND and abs(p1["width"] - p2["width"]) <= V1_ROUND, (tpl, p1["id"])
                assert abs(p1["boxes"][0][1] - p2["boxes"][0][1]) < 1e-3, (tpl, p1["id"])  # misma posición


def test_all_adjacent_fronts_use_door_gap():
    params_set = [{}, {"doors": 2, "drawers": 3}, {"doors": 1, "drawers": 1}, {"doors": 3, "drawers": 2, "width": 1200}]
    rules_set = [{}, {"edge_gap": 2, "door_gap": 4}, {"back_mount": "overlay"}]
    for tpl, params, rules in itertools.product(TEMPLATES, params_set, rules_set):
        if tpl == "tall":
            continue  # el nicho deja un hueco abierto entre las dos puertas (ver test de H1)
        r = v2(tpl, params, rules)
        if not r["parts"]:
            continue
        _, dg = rules_of(r)
        # 0,002 mm: v2 cuantiza a 0,001 la posición y el alto de cada frente por separado; con alturas periódicas
        # (p. ej. 253,666…, avisadas con precision_rounded) el hueco puede quedar en 3,001.
        assert all(abs(g - dg) <= 0.002 for g in vertical_gaps(r)), (tpl, params, rules, vertical_gaps(r))


# ---------------------------------------------------------------- H1: puerta superior de la torre

def test_tall_top_door_leaves_edge_gap():
    for rules in ({}, {"edge_gap": 2}):
        r = v2("tall", {}, rules)
        eg, _ = rules_of(r)
        top = max(b[1] + b[4] for b in part(r, "-door2")["boxes"])
        assert abs(r["outer"]["height"] - top - eg) < TOL, (rules, top)


def test_v1_tall_top_door_still_flush():
    r = v1("tall")
    assert abs(max(b[1] + b[4] for b in part(r, "-door2")["boxes"]) - r["outer"]["height"]) < TOL


def test_top_door_bottom_and_lower_door_unchanged():
    r1, r2 = v1("tall"), v2("tall")
    assert part(r1, "-door2")["boxes"][0][1] == part(r2, "-door2")["boxes"][0][1]
    assert part(r1, "-door")["length"] == part(r2, "-door")["length"]
    assert abs(part(r1, "-door2")["length"] - part(r2, "-door2")["length"] - DEFAULT_RULES["edge_gap"]) < 1e-3


def test_fronts_keep_edge_gap_at_module_top_and_plinth():
    for tpl in TEMPLATES:
        for rules in ({}, {"edge_gap": 2, "door_gap": 4}):
            r = v2(tpl, {}, rules)
            boxes = front_boxes(r)
            if not boxes:
                continue
            eg, _ = rules_of(r)
            plinth = float(r["params"].get("plinth") or 0)
            assert abs(r["outer"]["height"] - max(b[1] + b[4] for b in boxes) - eg) < TOL, (tpl, rules)
            assert abs(min(b[1] for b in boxes) - (plinth + eg)) < TOL, (tpl, rules)


# ---------------------------------------------------------------- D13: canto del travesaño delantero

def test_front_rail_has_front_edge_rear_rail_does_not():
    r = v2("base", {"width": 600}, {"edge_deduct_cut": True})
    front, rear = part(r, "-rail"), part(r, "-railb")
    assert front["qty"] == rear["qty"] == 1
    assert front["edges"] == {"L1": 1, "L2": 0, "W1": 0, "W2": 0}
    assert rear["edges"] == {"L1": 0, "L2": 0, "W1": 0, "W2": 0}
    assert (front["cut_length"], front["cut_width"]) == (564, 99.55)
    assert front["edge_m"] == 0.564 and rear["edge_m"] == 0


def test_v1_rails_unchanged():
    rail = part(v1("base"), "-rail")
    assert rail["qty"] == 2 and not any(rail["edges"].values()) and part(v1("base"), "-railb") is None


def test_every_carcass_piece_flush_with_front_has_front_edge():
    """Regla propia de Emergent: las piezas del cuerpo que llegan al frente llevan canto en el borde frontal."""
    for tpl, rules in itertools.product(TEMPLATES, ({}, {"back_mount": "overlay"}, {"assembly": "over"})):
        r = v2(tpl, {}, rules)
        D = float(r["params"]["depth"])
        for pt in r["parts"]:
            if pt["role"] == "carcass" and any(abs(b[2] + b[5] - D) < TOL for b in pt["boxes"]):
                assert pt["edges"]["L1"] == 1, (tpl, rules, pt["id"])


def test_rails_split_keeps_total_and_geometry():
    r1, r2 = v1("base"), v2("base")
    old = part(r1, "-rail")
    assert part(r2, "-rail")["boxes"] + part(r2, "-railb")["boxes"] == [[float(v) for v in b] for b in old["boxes"]]
    assert part(r2, "-rail")["qty"] + part(r2, "-railb")["qty"] == old["qty"]


# ---------------------------------------------------------------- herrajes pendientes

def pending(res):
    return {w["hardware"]: w for w in res["warnings"] if w["code"] == "hardware_pending"}


def test_pending_hardware_from_known_facts_only():
    assert set(pending(v2("base"))) == {"soportes_entrepano", "fijacion_uniones"}  # estante regulable, ranurado
    assert set(pending(v2("base", {}, {"back_mount": "overlay"}))) == {"soportes_entrepano", "fijacion_uniones", "fijacion_fondo"}
    assert "soportes_entrepano" not in pending(v2("base", {"shelves": 0}))
    assert "suspension" in pending(v2("wall")) and "suspension" in pending(v2("floating"))
    for tpl in ("base", "tall", "closet", "open"):
        assert "suspension" not in pending(v2(tpl)), tpl


def test_pending_hardware_has_no_quantities_or_prices():
    for tpl in TEMPLATES:
        for w in pending(v2(tpl, {}, {"back_mount": "overlay"})).values():
            assert w["level"] == "warning"
            assert set(w) == {"level", "code", "hardware", "parts", "msg"}, w
            assert "V10" in w["msg"] and "no se incluye en la cotización" in w["msg"]


def test_v1_has_no_pending_hardware():
    for tpl in TEMPLATES:
        assert not pending(v1(tpl)), tpl


def test_pending_hardware_does_not_block_or_change_the_quote():
    mats = {"mc": {"id": "mc", "name": "Mel 18", "thickness": 18, "board_length": 2440, "board_width": 1830, "price_per_board": 100, "has_grain": False},
            "mb": {"id": "mb", "name": "HDF 3", "thickness": 3, "board_length": 2440, "board_width": 1830, "price_per_board": 30, "has_grain": False}}
    hw = {"h1": {"id": "h1", "name": "Bisagra", "type": "hinge", "price": 3}}
    prefs = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc"}, "default_hardware": {"hinge": "h1"}}
    # "doors" explícito: sin él, project_calc.py cuenta 0 bisagras aunque el motor genere puertas (H3, fuera de
    # esta fase porque toca la cotización).
    proj = {"engine_version": "v2", "spaces": [{"id": "s", "measurements_confirmed": True,
                                                 "modules": [{"id": "b", "template": "sink", "name": "Fregadero", "params": {"doors": 2}}]}]}
    old = os.environ.pop(project_calc.V2_ENV_FLAG, None)
    try:
        os.environ[project_calc.V2_ENV_FLAG] = "1"
        res = project_calc.compute_project(proj, mats, {}, hw, prefs, {})
        warn = [w for w in res["warnings"] if w["code"] == "hardware_pending"]
        assert warn and all(w["module_id"] == "b" for w in warn)
        assert res["fabricable"] is True
        assert [h["hardware_id"] for h in res["hardware"]] == ["h1"]  # solo herrajes del catálogo
        assert not [ln for ln in res["pricing"]["lines"] if "pending" in str(ln.get("key"))]
    finally:
        os.environ.pop(project_calc.V2_ENV_FLAG, None)
        if old is not None:
            os.environ[project_calc.V2_ENV_FLAG] = old


# ---------------------------------------------------------------- sin interferencias nuevas

def test_corrections_add_no_geometry_errors():
    params_set = [{}, {"doors": 2, "drawers": 3}, {"doors": 1, "drawers": 1}, {"doors": 3, "drawers": 2, "width": 1200},
                  {"top": "rails"}, {"top": "full"}]
    rules_set = [{}, {"edge_gap": 2, "door_gap": 4}, {"back_mount": "overlay"}, {"assembly": "over"}]
    for tpl, params, rules in itertools.product(TEMPLATES, params_set, rules_set):
        if tpl == "tall":
            params = {**params, "niche_height": 0}  # V3: el nicho por defecto tiene un entrepaño dentro
        found = [w["msg"] for w in v2(tpl, params, rules)["warnings"] if w["code"] in GEOM]
        assert not found, (tpl, params, rules, found)


def test_tall_with_niche_only_reports_the_known_shelf():
    codes = [w["code"] for w in v2("tall")["warnings"] if w["code"] in GEOM]
    assert codes == ["shelf_in_niche"]


if __name__ == "__main__":
    names = [n for n in sorted(globals()) if n.startswith("test_")]
    failed = 0
    for n in names:
        try:
            globals()[n]()
            print(f"PASS {n}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {n}: {exc!r}")
    print(f"{len(names) - failed}/{len(names)} pasan")
    sys.exit(1 if failed else 0)
