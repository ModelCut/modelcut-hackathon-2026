"""Integridad de herrajes en la cotización (fase 8B): H8-01 herraje inexistente, H8-02 herraje sin precio.

Precios y longitudes de ensayo, no datos de producto.

Uso: pytest tests/test_hardware_catalog_integrity.py   o   python tests/test_hardware_catalog_integrity.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import project_calc  # noqa: E402
from engine.project_calc import hardware_unit_price  # noqa: E402

MATS = {"mc": {"id": "mc", "name": "Mel 18", "thickness": 18, "board_length": 2440, "board_width": 1830, "price_per_board": 100, "has_grain": False},
        "mb": {"id": "mb", "name": "HDF 3", "thickness": 3, "board_length": 2440, "board_width": 1830, "price_per_board": 30, "has_grain": False}}


def item(i, t, price):
    return {i: {"id": i, "name": f"{t} {i}", "type": t, "price": price, "specs": {}}}


GOOD = {**item("hg", "hinge", 3), **item("sl", "slide", 9), **item("hd", "handle", 2), **item("lg", "leg", 1)}
DEFAULT_HW = {"hinge": "hg", "slide": "sl", "handle": "hd", "leg": "lg"}


def quote(modules, hw=GOOD, default_hw=DEFAULT_HW, version="v1"):
    prefs = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc"}, "default_hardware": default_hw}
    old = os.environ.pop(project_calc.V2_ENV_FLAG, None)
    try:
        if version == "v2":
            prefs["engine_version"] = "v2"
            os.environ[project_calc.V2_ENV_FLAG] = "1"
        return project_calc.compute_project({"spaces": [{"id": "s", "measurements_confirmed": True, "modules": modules}]}, MATS, {}, hw, prefs, {})
    finally:
        os.environ.pop(project_calc.V2_ENV_FLAG, None)
        if old is not None:
            os.environ[project_calc.V2_ENV_FLAG] = old


def mod(mid="a", tpl="base", params=None, **extra):
    return {"id": mid, "template": tpl, "name": f"Mueble {mid}", "params": {} if params is None else params, **extra}


def codes(res, code):
    return [w for w in res["warnings"] if w["code"] == code]


def line(res, key):
    return next((ln for ln in res["pricing"]["lines"] if ln["key"] == key), None)


# ---------------------------------------------------------------- H8-01

def test_missing_hardware_is_reported_per_module_and_component():
    res = quote([mod("a", "base_drawers", {"doors": 1, "drawers": 2})], default_hw={"hinge": "x1", "slide": "x2", "handle": "x3", "leg": "lg"})
    w = codes(res, "hardware_not_in_catalog")
    assert {(x["module_id"], x["hardware"], x["hardware_id"]) for x in w} == {("a", "hinge", "x1"), ("a", "slide", "x2"), ("a", "handle", "x3")}
    assert all(x["level"] == "warning" and "no existe en el catálogo" in x["msg"] and "incompleta" in x["msg"] for x in w)
    # sin sustituto: no hay línea para los inexistentes; la pata (que sí existe) se cotiza como siempre
    assert {h["hardware_id"] for h in res["hardware"]} == {"lg"}
    assert {ln["key"] for ln in res["pricing"]["lines"] if ln["key"].startswith("hw:")} == {"hw:lg"}


def test_missing_hardware_one_warning_per_module_and_component():
    res = quote([mod("a"), mod("b")], default_hw={"hinge": "x1", "handle": "hd"})
    w = codes(res, "hardware_not_in_catalog")
    assert sorted((x["module_id"], x["hardware"]) for x in w) == [("a", "hinge"), ("b", "hinge")]


def test_missing_leg_keeps_its_own_warning_without_duplicate():
    res = quote([mod()], default_hw={**DEFAULT_HW, "leg": "x4"})
    assert codes(res, "legs_not_quoted") and not [w for w in codes(res, "hardware_not_in_catalog") if w["hardware"] == "leg"]


def test_module_override_with_missing_id():
    res = quote([mod("a"), mod("b", hardware={"handle": "x9"})])
    w = codes(res, "hardware_not_in_catalog")
    assert [(x["module_id"], x["hardware"], x["hardware_id"]) for x in w] == [("b", "handle", "x9")]


def test_no_warning_when_not_needed():
    assert not codes(quote([mod("a", "open")], default_hw={"hinge": "x1", "slide": "x2", "handle": "x3"}), "hardware_not_in_catalog")


def test_unassigned_is_not_missing():
    res = quote([mod()], hw={}, default_hw={})
    assert not codes(res, "hardware_not_in_catalog") and codes(res, "no_hinge")  # aviso existente, distinto


# ---------------------------------------------------------------- H8-02

def test_unit_price_parsing():
    assert hardware_unit_price({"price": 3}) == (3.0, None)
    assert hardware_unit_price({"price": "3.5"}) == (3.5, None)
    assert hardware_unit_price({"price": 0}) == (0.0, "zero")
    assert hardware_unit_price({"price": None}) == (0.0, "missing")
    assert hardware_unit_price({}) == (0.0, "missing")
    assert hardware_unit_price({"price": ""}) == (0.0, "missing")
    assert hardware_unit_price({"price": "abc"}) == (0.0, "invalid")
    assert hardware_unit_price({"price": float("nan")}) == (0.0, "invalid")
    assert hardware_unit_price({"price": float("inf")}) == (0.0, "invalid")
    assert hardware_unit_price({"price": -2}) == (-2.0, "negative")


def test_zero_price_warns_once_per_hardware_with_its_modules():
    hw = {**GOOD, **item("hg", "hinge", 0)}
    res = quote([mod("a"), mod("b"), mod("c", "open")], hw=hw)
    w = codes(res, "hardware_no_price")
    assert len(w) == 1 and w[0]["hardware_id"] == "hg" and w[0]["reason"] == "zero"
    assert w[0]["module_ids"] == ["a", "b"] and w[0]["module_id"] == "a" and w[0]["level"] == "warning"
    assert "precio 0" in w[0]["msg"] and "8 unidad(es) en 2 mueble(s)" in w[0]["msg"]
    assert line(res, "hw:hg")["qty"] == 8 and line(res, "hw:hg")["cost"] == 0  # cantidad intacta, costo 0 registrado


def test_missing_price_and_invalid_price_are_distinguished():
    hw = {**GOOD, **item("hg", "hinge", None), **item("hd", "handle", "abc")}
    res = quote([mod()], hw=hw)  # antes: ValueError y la cotización entera fallaba
    reasons = {w["hardware_id"]: w["reason"] for w in codes(res, "hardware_no_price")}
    assert reasons == {"hg": "missing", "hd": "invalid"}
    assert line(res, "hw:hd")["cost"] == 0 and line(res, "hw:hg")["cost"] == 0


def test_negative_price_is_kept_and_warned():
    res = quote([mod()], hw={**GOOD, **item("hd", "handle", -2)})
    assert [w["reason"] for w in codes(res, "hardware_no_price")] == ["negative"]
    assert line(res, "hw:hd")["cost"] == -4  # se registra tal cual, no se corrige


def test_valid_prices_unchanged_and_silent():
    res = quote([mod("a"), mod("b", "base_drawers")])
    assert not codes(res, "hardware_no_price") and not codes(res, "hardware_not_in_catalog")
    assert line(res, "hw:hg")["unit"] == 3 and line(res, "hw:hg")["cost"] == 3 * line(res, "hw:hg")["qty"]
    text = quote([mod()], hw={**GOOD, **item("hg", "hinge", "3.5")})
    assert line(text, "hw:hg")["unit"] == 3.5 and not codes(text, "hardware_no_price")


def test_missing_and_zero_price_are_different_codes():
    res = quote([mod("a"), mod("b", hardware={"handle": "x9"})], hw={**GOOD, **item("hd", "handle", 0)})
    assert [w["hardware_id"] for w in codes(res, "hardware_no_price")] == ["hd"]
    assert [w["hardware_id"] for w in codes(res, "hardware_not_in_catalog")] == ["x9"]


def test_warnings_do_not_block_fabrication():
    ok = quote([mod()])
    bad = quote([mod()], hw={**GOOD, **item("hg", "hinge", 0)}, default_hw={**DEFAULT_HW, "handle": "x3"})
    assert ok["fabricable"] == bad["fabricable"]


def test_partial_and_null_params():
    hw = {**GOOD, **item("hg", "hinge", 0)}
    for params in ({}, {"width": 700}, None):
        m = {"id": "a", "template": "sink", "name": "F", "params": params}
        res = quote([m], hw=hw, default_hw={**DEFAULT_HW, "handle": "x3"})
        assert codes(res, "hardware_no_price") and codes(res, "hardware_not_in_catalog"), params


def test_v2_same_behaviour():
    res = quote([mod()], hw={**GOOD, **item("hg", "hinge", 0)}, default_hw={**DEFAULT_HW, "handle": "x3"}, version="v2")
    assert res.get("engine_version") == "v2"
    assert codes(res, "hardware_no_price") and codes(res, "hardware_not_in_catalog")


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
