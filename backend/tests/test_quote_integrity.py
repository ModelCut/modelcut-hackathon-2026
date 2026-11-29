"""Integridad de la cotización (fase 6): bisagras de las puertas generadas (H3) y patas sin cotizar (H4).

Uso: pytest tests/test_quote_integrity.py   o   python tests/test_quote_integrity.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import project_calc  # noqa: E402
from engine.parametric import build_module, hinges_per_door  # noqa: E402

TH = {"carcass": 18, "back": 3, "front": 18, "drawer": 15}
MATS = {"mc": {"id": "mc", "name": "Mel 18", "thickness": 18, "board_length": 2440, "board_width": 1830, "price_per_board": 100, "has_grain": False},
        "mb": {"id": "mb", "name": "HDF 3", "thickness": 3, "board_length": 2440, "board_width": 1830, "price_per_board": 30, "has_grain": False}}
HW = {"hg": {"id": "hg", "name": "Bisagra", "type": "hinge", "price": 3},
      "hd": {"id": "hd", "name": "Manija", "type": "handle", "price": 2},
      "lg": {"id": "lg", "name": "Pata niveladora", "type": "leg", "price": 1}}
SEED_HW = {"hinge": "hg", "handle": "hd"}  # como seed.py: la pata existe en el catálogo pero no está por defecto


def quote(modules, default_hw=SEED_HW):
    prefs = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc"}, "default_hardware": default_hw}
    proj = {"spaces": [{"id": "s", "measurements_confirmed": True, "modules": modules}]}
    return project_calc.compute_project(proj, MATS, {}, HW, prefs, {})


def hw_qty(res, hid):
    return next((h["qty"] for h in res["hardware"] if h["hardware_id"] == hid), 0)


def codes(res, code):
    return [w for w in res["warnings"] if w["code"] == code]


def generated_hinges(module):
    """Bisagras esperadas: regla actual por alto × copias de cada puerta que genera el motor."""
    res = build_module({**module, "id": "m"}, TH)
    return sum(hinges_per_door(p["length"]) * p["qty"] for p in res["parts"] if p["id"].startswith("m-door"))


def old_formula(module):
    """Cálculo anterior a la fase 6: alturas de puerta × params.doors del módulo guardado."""
    res = build_module({**module, "id": "m"}, TH)
    heights = res["hardware"]["door_heights"]
    return sum(hinges_per_door(h) for h in heights) * int(((module.get("params") or {}).get("doors")) or 0)


# ---------------------------------------------------------------- H3: bisagras

def test_hinges_counted_when_params_doors_missing():
    m = {"id": "a", "template": "sink", "name": "Fregadero", "params": {}}
    res = quote([m])
    assert old_formula(m) == 0  # el error H3
    assert hw_qty(res, "hg") == generated_hinges(m) == 4  # 2 puertas de 717 mm × 2 bisagras


def test_explicit_doors_give_the_same_count_as_before():
    cases = [("base", {"doors": 1}), ("base", {"doors": 3, "width": 1200}), ("closet", {"doors": 1, "drawers": 3}),
             ("tall", {"doors": 2}), ("wall", {"doors": 2}), ("custom", {"doors": 2, "height": 1700}), ("base", {"doors": 0})]
    for tpl, params in cases:
        m = {"id": "a", "template": tpl, "name": tpl, "params": params}
        assert hw_qty(quote([m]), "hg") == old_formula(m) == generated_hinges(m), (tpl, params)


def test_tall_counts_both_door_pieces():
    m = {"id": "a", "template": "tall", "name": "Torre", "params": {}}
    res = build_module({**m, "id": "m"}, TH)
    doors = [p for p in res["parts"] if p["id"].startswith("m-door")]
    assert {p["id"] for p in doors} == {"m-door", "m-door2"}
    assert hw_qty(quote([m]), "hg") == sum(hinges_per_door(p["length"]) * p["qty"] for p in doors)


def test_hinge_rule_per_door_unchanged():
    # Puerta de ~1694 mm: 4 bisagras por la regla actual (≤ 2000 mm), 2 puertas.
    m = {"id": "a", "template": "custom", "name": "Alto", "params": {"doors": 2, "height": 1700}}
    assert hw_qty(quote([m]), "hg") == 8


def test_no_doors_no_hinges():
    assert hw_qty(quote([{"id": "a", "template": "open", "name": "Abierto", "params": {}}]), "hg") == 0


def test_params_null_or_missing_quote_like_empty():
    empty = quote([{"id": "a", "template": "base", "name": "Base", "params": {}}])
    for m in ({"id": "a", "template": "base", "name": "Base", "params": None}, {"id": "a", "template": "base", "name": "Base"}):
        res = quote([m])  # params null hacía fallar la cotización entera (AttributeError)
        assert hw_qty(res, "hg") == hw_qty(empty, "hg") == 4
        assert res["pricing"]["total"] == empty["pricing"]["total"]


def test_module_without_hinge_selected_still_warns():
    res = quote([{"id": "a", "template": "sink", "name": "Fregadero", "params": {}}], default_hw={"handle": "hd"})
    assert hw_qty(res, "hg") == 0 and codes(res, "no_hinge")  # ahora sí se detecta que faltan bisagras


# ---------------------------------------------------------------- H4: patas

def test_legs_without_assigned_product_warn():
    res = quote([{"id": "a", "template": "base", "name": "Base", "params": {}}])
    w = codes(res, "legs_not_quoted")
    assert len(w) == 1 and w[0]["level"] == "warning" and w[0]["module_id"] == "a"
    assert "4 patas" in w[0]["msg"] and "no hay ninguna pata asignada" in w[0]["msg"] and "incompleta" in w[0]["msg"]
    assert hw_qty(res, "lg") == 0 and not [ln for ln in res["pricing"]["lines"] if ln["key"] == "hw:lg"]


def test_legs_with_unknown_product_warn():
    res = quote([{"id": "a", "template": "base", "name": "Base", "params": {}, "hardware": {"leg": "zz"}}])
    w = codes(res, "legs_not_quoted")
    assert len(w) == 1 and "no existe en el catálogo" in w[0]["msg"]


def test_valid_leg_is_quoted_as_before_and_does_not_warn():
    res = quote([{"id": "a", "template": "base", "name": "Base", "params": {}}], default_hw={**SEED_HW, "leg": "lg"})
    assert not codes(res, "legs_not_quoted")
    line = next(ln for ln in res["pricing"]["lines"] if ln["key"] == "hw:lg")
    assert (line["qty"], line["cost"]) == (4, 4)  # mismo cálculo de siempre: 4 patas × 1


def test_no_legs_no_warning():
    for tpl in ("wall", "floating", "open"):  # sin zócalo: el motor no genera patas
        assert not codes(quote([{"id": "a", "template": tpl, "name": tpl, "params": {}}]), "legs_not_quoted"), tpl


def test_legs_warning_does_not_block_fabrication():
    a = quote([{"id": "a", "template": "base", "name": "Base", "params": {}}])
    b = quote([{"id": "a", "template": "base", "name": "Base", "params": {}}], default_hw={**SEED_HW, "leg": "lg"})
    assert a["fabricable"] == b["fabricable"]


def test_v2_uses_the_same_counts():
    m = {"id": "a", "template": "sink", "name": "Fregadero", "params": {}}
    old = os.environ.pop(project_calc.V2_ENV_FLAG, None)
    try:
        os.environ[project_calc.V2_ENV_FLAG] = "1"
        prefs = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc"}, "default_hardware": SEED_HW,
                 "engine_version": "v2"}
        res = project_calc.compute_project({"spaces": [{"id": "s", "measurements_confirmed": True, "modules": [m]}]},
                                           MATS, {}, HW, prefs, {})
        assert res.get("engine_version") == "v2"
        assert hw_qty(res, "hg") == 4 and codes(res, "legs_not_quoted")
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
