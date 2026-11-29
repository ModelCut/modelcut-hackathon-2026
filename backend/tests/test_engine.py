import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.parametric import build_module, hinges_per_door  # noqa: E402
from engine.optimizer import optimize  # noqa: E402
from engine.pricing import compute_price, sale_from_cost  # noqa: E402

TH = {"carcass": 18, "back": 3, "front": 18, "drawer": 15}


def part(res, pid):
    return next(p for p in res["parts"] if p["id"].endswith(pid))


def test_base_between_sides():
    r = build_module({"id": "m", "template": "base", "params": {"width": 800}}, TH)
    assert part(r, "-bottom")["length"] == 764


def test_thickness_change_recalculates():
    r = build_module({"id": "m", "template": "base", "params": {"width": 800}}, {**TH, "carcass": 15})
    assert part(r, "-bottom")["length"] == 770


def test_assembly_over_changes_formula():
    r = build_module({"id": "m", "template": "base", "params": {"width": 800}, "rules": {"assembly": "over"}}, TH)
    assert part(r, "-bottom")["length"] == 800
    assert part(r, "-side")["length"] == 870 - 100 - 36


def test_doors_width():
    r = build_module({"id": "m", "template": "base", "params": {"width": 600, "doors": 2}}, TH)
    assert part(r, "-door")["width"] == round((600 - 3 - 3) / 2, 1)


def test_drawer_box_uses_slide_clearance():
    r = build_module({"id": "m", "template": "base_drawers", "params": {"width": 600}, "rules": {"slide_clearance": 26}}, TH)
    assert part(r, "-dbf")["length"] == 600 - 36 - 26 - 30


def test_too_small_error():
    r = build_module({"id": "m", "template": "base", "params": {"width": 40}}, TH)
    assert any(w["level"] == "error" for w in r["warnings"])


def test_hinges():
    assert hinges_per_door(700) == 2 and hinges_per_door(1200) == 3 and hinges_per_door(1900) == 4


def test_optimizer_grain_no_rotation():
    parts = [{"id": "p", "name": "x", "qty": 1, "cut_length": 2000, "cut_width": 500, "grain": "length"}]
    res = optimize(parts, 2440, 1830)
    pc = res["boards"][0]["pieces"][0]
    assert not pc["rotated"] and pc["l"] == 2000


def test_optimizer_grain_group_continuity():
    parts = [{"id": f"d{i}", "name": f"f{i}", "qty": 1, "cut_length": 200, "cut_width": 597, "grain": "length", "grain_group": "g", "group_order": i} for i in range(3)]
    res = optimize(parts, 2440, 1830, kerf=4)
    pcs = sorted(res["boards"][0]["pieces"], key=lambda p: p["x"])
    assert [p["part_id"] for p in pcs] == ["d0", "d1", "d2"]
    assert pcs[1]["x"] - pcs[0]["x"] == 204 and pcs[0]["y"] == pcs[1]["y"]


def test_optimizer_no_fit_warning():
    parts = [{"id": "p", "name": "x", "qty": 1, "cut_length": 3000, "cut_width": 500, "grain": "length"}]
    assert optimize(parts, 2440, 1830)["warnings"]


def test_margin_vs_markup():
    assert round(sale_from_cost(100, 20, "markup_on_cost"), 2) == 120
    assert round(sale_from_cost(100, 20, "margin_on_sale"), 2) == 125


def test_price_breakdown():
    r = compute_price([{"key": "a", "label": "A", "cost": 100}], {"margin_mode": "markup_on_cost", "margin_pct": 50, "tax_pct": 19})
    assert r["sale_subtotal"] == 150 and r["tax"] == 28.5 and r["profit"] == 50
