"""Validación geométrica del motor v2 (fase 3): interferencias, nichos y entrepaños que no caben.

Uso: pytest tests/test_interference_v2.py   o   python tests/test_interference_v2.py
"""
import itertools
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import interference, project_calc  # noqa: E402
from engine.parametric import TEMPLATES, build_module  # noqa: E402

TH = {"carcass": 18, "back": 3, "front": 18, "drawer": 15}
GEOM = {"interference", "outside_module", "shelf_in_niche", "shelves_no_space", "non_positive_dimension"}


def v2(tpl, params=None, rules=None, th=TH):
    return build_module({"id": "m", "template": tpl, "params": params or {}}, th, rules, engine_version="v2")


def errs(res, code=None):
    return [w for w in res["warnings"] if w["level"] == "error" and (code is None or w["code"] == code)]


def geom(res):
    return [w for w in res["warnings"] if w["code"] in GEOM]


def box_part(pid, role, boxes, name="P"):
    return {"id": pid, "name": name, "role": role, "boxes": boxes, "visible": True}


CTX = {"width": 1000, "height": 1000, "depth_total": 600, "back_mount": "groove", "back_thickness": 3, "groove_depth": 8}


# ---------------------------------------------------------------- reglas básicas (cajas sintéticas)

def test_touching_faces_are_not_interference():
    a = box_part("m-side", "carcass", [[0, 0, 0, 18, 700, 560]])
    b = box_part("m-bottom", "carcass", [[18, 0, 0, 564, 18, 560]])
    assert interference.check([a, b], CTX) == []


def test_real_overlap_is_reported_with_size():
    a = box_part("m-side", "carcass", [[0, 0, 0, 18, 700, 560]], "Lateral")
    b = box_part("m-shelf", "carcass", [[16, 300, 13, 566, 18, 527]], "Estante")
    e = interference.check([a, b], CTX)
    assert [w["code"] for w in e] == ["interference"]
    assert "2.0 × 18.0 × 527.0" in e[0]["msg"] and e[0]["level"] == "error"


def test_groove_joint_allowed_up_to_groove_depth():
    side = box_part("m-side", "carcass", [[0, 0, 0, 18, 700, 560]])
    ok = box_part("m-back", "back", [[10, 10, 10, 580, 680, 3]])  # entra 8 mm en el lateral
    deep = box_part("m-back", "back", [[6, 10, 10, 580, 680, 3]])  # entra 12 mm: más que la ranura
    assert interference.check([side, ok], CTX) == []
    assert [w["code"] for w in interference.check([side, deep], CTX)] == ["interference"]


def test_groove_joint_not_allowed_without_groove():
    side = box_part("m-side", "carcass", [[0, 0, 0, 18, 700, 560]])
    back = box_part("m-back", "back", [[10, 10, 10, 580, 680, 3]])
    assert [w["code"] for w in interference.check([side, back], {**CTX, "back_mount": "overlay"})] == ["interference"]


def test_back_inside_a_front_is_never_a_joint():
    door = box_part("m-door", "front", [[0, 0, 0, 600, 700, 18]])
    back = box_part("m-back", "back", [[10, 10, 10, 580, 680, 3]])
    assert [w["code"] for w in interference.check([door, back], CTX)] == ["interference"]


def test_piece_outside_module():
    e = interference.check([box_part("m-top", "carcass", [[0, 990, 0, 600, 18, 560]])], CTX)
    assert [w["code"] for w in e] == ["outside_module"] and "eje y" in e[0]["msg"]


def test_hidden_and_accessory_parts_ignored():
    a = box_part("m-side", "carcass", [[0, 0, 0, 18, 700, 560]])
    hidden = {**box_part("m-x", "carcass", [[0, 0, 0, 18, 700, 560]]), "visible": False}
    acc = box_part("m-rod", "accessory", [[0, 0, 0, 18, 700, 560]])
    assert interference.check([a, hidden, acc], CTX) == []


# ---------------------------------------------------------------- módulos válidos: sin falsos positivos

def test_valid_modules_have_no_geometry_errors():
    rules_set = [{}, {"assembly": "over"}, {"back_mount": "overlay"}, {"back_mount": "none"},
                 {"back_mount": "overlay", "edge_gap": 2, "door_gap": 2, "edge_deduct_cut": True}]
    params_set = [{}, {"width": 801, "doors": 2}, {"width": 761, "doors": 3, "shelves": 2},
                  {"height": 1913.5, "depth": 447.3, "drawers": 3, "doors": 1}, {"width": 1300, "shelves": 5, "plinth": 0}]
    for tpl, rules, params in itertools.product(TEMPLATES, rules_set, params_set):
        if tpl == "tall":
            params = {**params, "niche_height": 0}  # el nicho por defecto tiene un entrepaño dentro (V3)
        found = geom(v2(tpl, params, rules))
        assert not found, (tpl, rules, params, [w["msg"] for w in found])


def test_grooved_back_really_enters_the_carcass():
    # Comprueba que el caso legítimo existe (el fondo entra en la ranura) y que se acepta.
    r = v2("base")
    back = next(p for p in r["parts"] if p["id"] == "m-back")
    side = next(p for p in r["parts"] if p["id"] == "m-side")
    ov = interference._overlap(back["boxes"][0], side["boxes"][0])
    assert ov is not None and abs(min(ov[0], ov[1]) - 8) < 1e-6
    assert not geom(r)


# ---------------------------------------------------------------- entrepaños que no caben

def test_shelves_overfill_free_height():
    r = v2("closet", {"width": 900, "height": 400, "depth": 560, "plinth": 0, "doors": 0, "drawers": 0, "shelves": 30, "rod": 0})
    e = errs(r, "shelves_no_space")
    assert len(e) == 1 and "30 entrepaños de 18 mm (540 mm) no caben en 364 mm" in e[0]["msg"]
    assert not errs(r, "interference")  # no se repite como 435 solapes entre entrepaños


def test_shelves_limit_zero_and_one_mm():
    base = {"width": 600, "depth": 300, "plinth": 0, "doors": 0, "drawers": 0, "shelves": 3}
    full = v2("open", {**base, "height": 36 + 3 * 18})  # hueco libre 0
    one = v2("open", {**base, "height": 36 + 3 * 18 + 4})  # 4 huecos de 1 mm
    assert errs(full, "shelves_no_space")
    assert not geom(one)


def test_thicker_board_makes_shelves_not_fit():
    p = {"width": 600, "height": 300, "depth": 300, "plinth": 0, "doors": 0, "drawers": 0, "shelves": 12}
    assert not errs(v2("open", p), "shelves_no_space")  # 12 × 18 = 216 ≤ 264
    assert errs(v2("open", p, th={**TH, "carcass": 25}), "shelves_no_space")  # 12 × 25 = 300 > 250


def test_shelf_wider_than_interior_is_interference():
    e = errs(v2("open", {"shelves": 2}, {"shelf_clearance": -2}), "interference")
    assert e and all("Estante" in w["msg"] and "Lateral" in w["msg"] for w in e)


def test_negative_dimension_is_error():
    # 300 frentes en 770 mm de cuerpo: (770 − 2 × 1,5 − 299 × 3) / 300 < 0
    r = v2("base_drawers", {"drawers": 300})
    assert errs(r, "non_positive_dimension")


# ---------------------------------------------------------------- nichos

def test_default_tall_shelf_invades_niche():
    r = v2("tall")
    e = errs(r, "shelf_in_niche")
    assert len(e) == 1 and "Entrepaño(s) 2" in e[0]["msg"] and "de 900 a 1518 mm" in e[0]["msg"]
    assert not errs(r, "interference")  # el solape entrepaño-repisa ya va en shelf_in_niche


def test_tall_shelf_outside_niche_is_valid():
    r = v2("tall", {"shelves": 1, "niche_bottom": 1300})  # entrepaño en 1091, nicho de 1400 a 2018
    assert not geom(r)


def test_shelf_touching_niche_is_valid():
    # Un entrepaño cuya cara superior toca la repisa baja del nicho no la invade.
    r = v2("tall", {"shelves": 1})
    shelf = next(p for p in r["parts"] if p["id"] == "m-shelf")["boxes"][0]
    top = shelf[1] + shelf[4]
    r2 = v2("tall", {"shelves": 1, "niche_bottom": top - 100})  # repisa baja en y0 + nb = top
    assert not errs(r2, "shelf_in_niche")


def test_rails_overlap_in_shallow_module():
    # Dos travesaños de 100 mm en 117 mm de fondo útil (fondo 120, clavado de 3): se solapan 83 mm (V5).
    r = v2("floating", {"width": 600, "height": 500, "depth": 120, "doors": 1, "drawers": 0, "shelves": 0, "top": "rails"},
           {"back_mount": "overlay"})
    e = errs(r, "interference")
    # Desde la fase 5 son dos piezas (delantero con canto y trasero)
    assert len(e) == 1 and "Travesaño superior delantero" in e[0]["msg"] and "Travesaño superior trasero" in e[0]["msg"]
    assert "83.0" in e[0]["msg"]
    ok = v2("floating", {"width": 600, "height": 500, "depth": 203, "doors": 1, "drawers": 0, "shelves": 0, "top": "rails"},
            {"back_mount": "overlay"})
    assert not geom(ok)  # 200 mm útiles: los travesaños se tocan, no se solapan


def test_niche_above_module_is_outside():
    assert errs(v2("tall", {"shelves": 0, "niche_bottom": 1500}), "outside_module")


# ---------------------------------------------------------------- v1 y fabricabilidad

def test_v1_has_no_geometry_validation():
    for tpl in TEMPLATES:
        assert not geom(build_module({"id": "m", "template": tpl, "params": {}}, TH)), tpl


def test_geometry_error_blocks_fabrication_only_in_v2():
    mats = {"mc": {"id": "mc", "name": "Mel 18", "thickness": 18, "board_length": 2440, "board_width": 1830, "price_per_board": 1, "has_grain": False},
            "mb": {"id": "mb", "name": "HDF 3", "thickness": 3, "board_length": 2440, "board_width": 1830, "price_per_board": 1, "has_grain": False}}
    prefs = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc"}}
    proj = {"engine_version": "v2", "spaces": [{"id": "s", "measurements_confirmed": True,
                                                 "modules": [{"id": "t", "template": "tall", "name": "Torre", "params": {}}]}]}
    old = os.environ.pop(project_calc.V2_ENV_FLAG, None)
    try:
        v1_res = project_calc.compute_project(proj, mats, {}, {}, prefs, {})
        assert not [w for w in v1_res["warnings"] if w["code"] in GEOM]
        os.environ[project_calc.V2_ENV_FLAG] = "1"
        v2_res = project_calc.compute_project(proj, mats, {}, {}, prefs, {})
        bad = [w for w in v2_res["warnings"] if w["code"] == "shelf_in_niche"]
        assert bad and bad[0]["module_id"] == "t" and v2_res["fabricable"] is False
    finally:
        os.environ.pop(project_calc.V2_ENV_FLAG, None)
        if old is not None:
            os.environ[project_calc.V2_ENV_FLAG] = old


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
