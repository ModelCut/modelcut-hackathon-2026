"""Selección de correderas (fase 7B): S1 fondo efectivo, S2 límite único y solo longitudes del catálogo,
S3 origen de la longitud en los mensajes.

Las longitudes de corredera de estas pruebas son de ensayo, no datos de un fabricante.

Uso: pytest tests/test_slide_selection.py   o   python tests/test_slide_selection.py
"""
import itertools
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import project_calc  # noqa: E402
from engine.parametric import TEMPLATES, usable_depth  # noqa: E402

MATS = {"mc": {"id": "mc", "name": "Mel 18", "thickness": 18, "board_length": 2440, "board_width": 1830, "price_per_board": 1, "has_grain": False},
        "mb": {"id": "mb", "name": "HDF 3", "thickness": 3, "board_length": 2440, "board_width": 1830, "price_per_board": 1, "has_grain": False}}
LENGTHS = [250, 300, 350, 400, 450, 500, 550]
HW = {"seed": {"id": "seed", "name": "Corredera telescópica 450 mm (par)", "type": "slide", "price": 0, "specs": {}},
      "spec": {"id": "spec", "name": "Corredera ensayo", "type": "slide", "price": 0, "specs": {"clearance_total": 26, "lengths": LENGTHS}},
      "long": {"id": "long", "name": "Corredera larga", "type": "slide", "price": 0, "specs": {"clearance_total": 26, "lengths": [500, 550]}},
      "one": {"id": "one", "name": "Corredera 420", "type": "slide", "price": 0, "specs": {"clearance_total": 26, "lengths": [420]}},
      "lenonly": {"id": "lenonly", "name": "Corredera sin holgura", "type": "slide", "price": 0, "specs": {"lengths": [300, 400, 500]}}}


def quote(mod, slide="spec", rules=None, version="v1"):
    prefs = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc"},
             "default_hardware": {"slide": slide} if slide else {}, "rules": rules or {}}
    old = os.environ.pop(project_calc.V2_ENV_FLAG, None)
    try:
        if version == "v2":
            prefs["engine_version"] = "v2"
            os.environ[project_calc.V2_ENV_FLAG] = "1"
        return project_calc.compute_project({"spaces": [{"id": "s", "measurements_confirmed": True, "modules": [mod]}]},
                                            MATS, {}, HW, prefs, {})
    finally:
        os.environ.pop(project_calc.V2_ENV_FLAG, None)
        if old is not None:
            os.environ[project_calc.V2_ENV_FLAG] = old


def mod(tpl, params="defaults", **extra):
    m = {"id": "a", "template": tpl, "name": tpl, **extra}
    if params == "defaults":
        m["params"] = dict(TEMPLATES[tpl]["defaults"])
    elif params != "absent":
        m["params"] = params
    return m


def slide_len(res):
    return next((p["length"] for p in res["parts"] if p["id"] == "a-dbs"), None)


def codes(res, code):
    return [w for w in res["warnings"] if w["code"] == code]


# ---------------------------------------------------------------- S1: fondo efectivo

def test_missing_depth_uses_template_depth_not_560():
    # floating: fondo 460, útil 447, límite min(430, 447) = 430 -> 400. Antes: 560 - 30 = 530 -> 500 y error.
    for params in ({}, None, "absent", {"width": 800}):
        res = quote(mod("floating", params))
        assert slide_len(res) == 400 and not codes(res, "slide_depth") and not codes(res, "slide_no_fit"), params


def test_missing_depth_closet_gets_the_longest_that_fits():
    assert slide_len(quote(mod("closet", {}))) == 550  # 580 - 30 = 550; antes 500 con 560


def test_saved_depth_still_wins():
    assert slide_len(quote(mod("closet", {"depth": 480}))) == 450  # 480 - 30 = 450
    assert slide_len(quote(mod("base_drawers"))) == 500  # 560 - 30 = 530, como antes


def test_margin_of_30_mm_kept():
    for depth in (430, 459, 460, 461, 480):
        res = quote(mod("base_drawers", {"depth": depth}), slide="spec", rules={"back_mount": "none"})
        assert slide_len(res) == max(l for l in LENGTHS if l <= depth - 30), depth


# ---------------------------------------------------------------- S2: límite único, solo longitudes del catálogo

def test_usable_depth_by_back_mount():
    rules = {"back_mount": "groove"}
    assert usable_depth(460, 3, rules) == 447 and usable_depth(460, 3, rules, "v2") == 447
    assert usable_depth(460, 3, {"back_mount": "overlay"}) == 454  # v1 (D04)
    assert usable_depth(460, 3, {"back_mount": "overlay"}, "v2") == 457
    assert usable_depth(460, 3, {"back_mount": "none"}) == 460 == usable_depth(460, 3, {"back_mount": "none"}, "v2")


def test_selection_respects_usable_depth_when_it_is_the_tighter_limit():
    # Con un retranqueo de fondo de 40 mm, el útil (417) es menor que el fondo - 30 (430): 420 no cabe.
    res = quote(mod("floating"), slide="one", rules={"back_inset": 40})
    assert codes(res, "slide_no_fit") and "417" in codes(res, "slide_no_fit")[0]["msg"]
    res_ok = quote(mod("floating"), slide="one", rules={"back_inset": 10})
    assert slide_len(res_ok) == 420 and not codes(res_ok, "slide_no_fit")


def test_selected_length_always_from_catalog_and_within_both_limits():
    for tpl, back, version, slide in itertools.product(TEMPLATES, ("groove", "overlay", "none"), ("v1", "v2"), ("spec", "lenonly", "long")):
        m = mod(tpl, {**TEMPLATES[tpl]["defaults"], "drawers": 2})
        res = quote(m, slide=slide, rules={"back_mount": back}, version=version)
        L = slide_len(res)
        assert L in HW[slide]["specs"]["lengths"], (tpl, back, version, slide, L)
        D = float(TEMPLATES[tpl]["defaults"]["depth"])
        lim = min(D - 30, usable_depth(D, 3, {"back_mount": back}, version))
        if codes(res, "slide_no_fit"):
            assert L == min(HW[slide]["specs"]["lengths"]) and not any(l <= lim for l in HW[slide]["specs"]["lengths"])
        else:
            assert L <= lim and not codes(res, "slide_depth"), (tpl, back, version, slide)


def test_no_compatible_length_is_an_error_without_inventing_one():
    res = quote(mod("floating"), slide="long")
    e = codes(res, "slide_no_fit")
    assert len(e) == 1 and e[0]["level"] == "error" and e[0]["module_id"] == "a"
    assert "500, 550" in e[0]["msg"] and "430" in e[0]["msg"]
    assert slide_len(res) == 500  # la más corta del catálogo, no una longitud inventada
    assert not codes(res, "slide_depth")  # sin error duplicado
    assert res["fabricable"] is False


def test_no_fit_without_drawers_is_silent():
    res = quote(mod("open"), slide="long")
    assert not codes(res, "slide_no_fit") and slide_len(res) is None


def test_lengths_without_clearance_are_used():
    res = quote(mod("base_drawers"), slide="lenonly")
    assert slide_len(res) == 500 and codes(res, "slide_unverified")  # holgura sin verificar, longitud del catálogo


def test_v2_same_selection():
    assert slide_len(quote(mod("floating", {}), version="v2")) == 400
    assert codes(quote(mod("floating"), slide="long", version="v2"), "slide_no_fit")


# ---------------------------------------------------------------- S3: mensajes

def test_default_450_is_labelled_as_engine_default():
    res = quote(mod("floating"), slide="seed")
    msg = codes(res, "slide_depth")[0]["msg"]
    assert msg.startswith("Corredera de 450 mm no cabe en profundidad útil 447 mm.")
    assert "valor predeterminado del motor" in msg and "no tiene longitudes" in msg
    assert "valor predeterminado del motor" in codes(res, "slide_unverified")[0]["msg"]
    assert res["fabricable"] is False  # S3 no quita el bloqueo


def test_default_note_reason_without_slide_or_with_unknown_slide():
    assert "no hay corredera asignada" in codes(quote(mod("floating"), slide=None), "slide_depth")[0]["msg"]
    assert "no existe en el catálogo" in codes(quote(mod("floating"), slide="zz"), "slide_depth")[0]["msg"]


def test_configured_length_is_labelled_as_configuration():
    res = quote(mod("floating"), slide="seed", rules={"slide_length": 460})
    msg = codes(res, "slide_depth")[0]["msg"]
    assert "Corredera de 460 mm" in msg and "configuración (slide_length)" in msg
    assert "valor predeterminado" not in msg


def test_no_note_when_length_comes_from_catalog():
    res = quote(mod("base_drawers"), slide="lenonly")
    assert all("valor predeterminado" not in w["msg"] for w in res["warnings"])


def test_fitting_default_has_no_error():
    res = quote(mod("base_drawers"), slide="seed")
    assert slide_len(res) == 450 and not codes(res, "slide_depth")
    assert "valor predeterminado del motor" in codes(res, "slide_unverified")[0]["msg"]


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
