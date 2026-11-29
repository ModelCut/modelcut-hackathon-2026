"""Precios por proyecto (fase previa a los concursos): precio unitario, justificación de ceros y compatibilidad.

Sin servidor: usa el cálculo real (engine.project_calc / engine.pricing). Precios de ensayo, no de producto.
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import project_calc  # noqa: E402
from engine.pricing import compute_price  # noqa: E402
from engine.quote_checks import price_issues  # noqa: E402

MATS = {"mc": {"id": "mc", "name": "Mel 18", "thickness": 18, "board_length": 2440, "board_width": 1830, "price_per_board": 100, "has_grain": False},
        "mb": {"id": "mb", "name": "HDF 3", "thickness": 3, "board_length": 2440, "board_width": 1830, "price_per_board": 30, "has_grain": False}}
EDGES = {"e1": {"id": "e1", "name": "PVC 0.45", "thickness": 0.45, "price_per_m": 1}}
HW = {"hg": {"id": "hg", "name": "Bisagra", "type": "hinge", "price": 3, "specs": {}},
      "hd": {"id": "hd", "name": "Manija", "type": "handle", "price": 2, "specs": {}},
      "lg": {"id": "lg", "name": "Pata", "type": "leg", "price": 1, "specs": {}}}
PREFS = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc", "edge": "e1", "edge_front": "e1"},
         "default_hardware": {"hinge": "hg", "handle": "hd", "leg": "lg"}}
COMMERCIAL = {"margin_mode": "markup_on_cost", "margin_pct": 30, "tax_pct": 19, "labor_per_module": 50, "transport_cost": 10}


def project(pricing=None, n=1):
    mods = [{"id": f"m{i}", "template": "base", "name": f"Base {i}", "x": 600 * i, "params": {}} for i in range(n)]
    p = {"id": "p1", "name": "P", "spaces": [{"id": "s", "name": "Cocina", "measurements_confirmed": True, "modules": mods}]}
    if pricing is not None:
        p["pricing"] = pricing
    return p


def compute(proj, mats=MATS):
    return project_calc.compute_project(proj, mats, EDGES, HW, PREFS, COMMERCIAL)


def line(c, key):
    return next(l for l in c["pricing"]["lines"] if l["key"] == key)


def test_no_settings_is_identical_to_previous_behaviour():
    lines = [{"key": "board:a", "label": "A", "qty": 2, "unit": 100, "cost": 200}, {"key": "labor", "label": "MO", "cost": 50}]
    out = compute_price(copy.deepcopy(lines), COMMERCIAL)
    assert out["lines"] == [{**lines[0], "cost": 200.0, "overridden": False}, {**lines[1], "cost": 50.0, "overridden": False}]
    assert out["internal_cost"] == 250 and out["sale_subtotal"] == 325


def test_unit_price_follows_quantity_and_does_not_touch_catalog():
    mats = copy.deepcopy(MATS)
    ls = {"board:mc": {"unit": 250}}
    c1 = compute(project({"line_settings": ls}, n=1), mats)
    c3 = compute(project({"line_settings": ls}, n=3), mats)
    for c in (c1, c3):
        ln = line(c, "board:mc")
        assert ln["unit"] == 250 and ln["cost"] == ln["qty"] * 250 and ln["catalog_unit"] == 100 and ln["unit_overridden"]
    assert line(c3, "board:mc")["qty"] > line(c1, "board:mc")["qty"]  # la cantidad cambia, el precio sigue siendo correcto
    assert mats == MATS  # catálogo intacto
    other = compute(project(), mats)  # otro proyecto con el mismo catálogo
    assert line(other, "board:mc")["unit"] == 100 and "catalog_unit" not in line(other, "board:mc")


def test_zero_unit_is_kept_and_flagged():
    c = compute(project({"line_settings": {"hw:hg": {"unit": 0}}}))
    ln = line(c, "hw:hg")
    assert ln["unit"] == 0 and ln["cost"] == 0 and ln["price_status"] == "zero" and ln["catalog_unit"] == 3
    assert ("hw:hg", "zero") in [(i["key"], i["reason"]) for i in price_issues(c["pricing"])["incomplete"]]


def test_negative_unit_blocks():
    c = compute(project({"line_settings": {"hw:hd": {"unit": -1}}}))
    assert ("hw:hd", "negative") in [(i["key"], i["reason"]) for i in price_issues(c["pricing"])["blocking"]]


def test_justified_zero_forces_zero_and_is_accepted():
    ls = {"board:mc": {"justification": "client_supplied", "unit": 999}, "machining": {"justification": "not_applicable"},
          "subcontracts": {"justification": "included"}, "cutting": {"justification": "not_applicable"},
          "assembly": {"justification": "included"}, "installation": {"justification": "not_applicable"}}
    c = compute(project({"line_settings": ls}))
    ln = line(c, "board:mc")
    assert ln["cost"] == 0 and ln["unit"] == 0 and ln["catalog_unit"] == 100 and ln["justification"] == "client_supplied"
    issues = price_issues(c["pricing"])
    assert not issues["blocking"] and not issues["incomplete"], issues


def test_legacy_line_override_still_respected():
    c = compute(project({"overrides": {"hw:hg": 7}}))
    ln = line(c, "hw:hg")
    assert ln["cost"] == 7 and ln["overridden"] and "unit_overridden" not in ln
    # El precio del proyecto tiene prioridad sobre el ajuste anterior del total.
    c = compute(project({"overrides": {"hw:hg": 7}, "line_settings": {"hw:hg": {"unit": 5}}}))
    assert line(c, "hw:hg")["cost"] == line(c, "hw:hg")["qty"] * 5


def test_service_amount_via_settings():
    c = compute(project({"line_settings": {"transport": {"unit": 80}}}))
    ln = line(c, "transport")
    assert ln["cost"] == 80 and ln["catalog_cost"] == 10 and "unit" not in ln


def test_sale_subtotal_zero_is_kept():
    c = compute(project({"overrides": {"sale_subtotal": 0}}))
    assert c["pricing"]["sale_subtotal"] == 0 and c["pricing"]["total"] == 0
    c = compute(project({"overrides": {"sale_subtotal": None}}))
    assert c["pricing"]["sale_subtotal"] > 0  # vacío: cálculo automático


def test_invalid_settings_are_ignored():
    c = compute(project({"line_settings": {"hw:hg": {"unit": "abc", "justification": "otra"}, "x": "no-dict"}}))
    ln = line(c, "hw:hg")
    assert ln["cost"] == ln["qty"] * 3 and not ln["overridden"] and "justification" not in ln
