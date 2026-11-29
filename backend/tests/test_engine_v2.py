"""Motor v2 experimental (fase 1): decimales exactos, grosor real del canto y medida terminada.

Uso: pytest tests/test_engine_v2.py   o   python tests/test_engine_v2.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.parametric import TEMPLATES, build_module  # noqa: E402
from engine.optimizer import optimize  # noqa: E402
from engine import project_calc  # noqa: E402

TH = {"carcass": 18, "back": 3, "front": 18, "drawer": 15}
EDGES = {"body": 0.45, "front": 2}
KIRO_LIKE = {"back_mount": "overlay", "edge_gap": 2, "door_gap": 2, "edge_deduct_cut": True}
C1 = {"id": "m", "template": "base", "params": {"width": 600, "height": 820, "depth": 560, "plinth": 100, "doors": 1, "drawers": 0, "shelves": 1, "top": "rails"}}


def part(res, suffix):
    return next(p for p in res["parts"] if p["id"] == "m" + suffix)


def v2(module, rules=None, edges=EDGES, th=TH):
    return build_module(module, th, rules, engine_version="v2", edge_thickness=edges)


def codes(res):
    return {w["code"] for w in res["warnings"]}


def test_v1_is_default_and_unchanged_shape():
    r = build_module(C1, TH)
    assert "engine_version" not in r
    d = part(r, "-door")
    assert "finished_length" not in d and "_raw_length" not in d


def test_unknown_version_rejected():
    try:
        build_module(C1, TH, engine_version="v9")
    except ValueError:
        return
    raise AssertionError("v9 aceptada")


def test_door_2mm_edge_deducted():
    d = part(v2(C1, KIRO_LIKE), "-door")
    assert (d["length"], d["width"]) == (716, 596)
    assert (d["cut_length"], d["cut_width"]) == (712, 592)
    assert (d["finished_length"], d["finished_width"]) == (716, 596)
    assert d["edge_thickness"] == 2


def test_door_2mm_edge_not_deducted_uses_current_rules():
    # Reglas actuales de Emergent (holguras 1,5/3, sin descuento): el corte no cambia y la terminada crece 2 × 2 mm.
    d = part(v2(C1), "-door")
    assert (d["cut_length"], d["cut_width"]) == (717, 597)
    assert (d["finished_length"], d["finished_width"]) == (721, 601)


def test_body_edge_keeps_decimals():
    r = v2(C1, KIRO_LIKE)
    side = part(r, "-side")
    assert side["width"] == 557 and side["cut_width"] == 556.55 and side["finished_width"] == 557
    assert side["edge_thickness"] == 0.45


def test_half_millimetre_doors():
    m = {**C1, "params": {**C1["params"], "width": 801, "doors": 2}}
    d = part(v2(m, KIRO_LIKE), "-door")
    assert (d["width"], d["cut_width"], d["finished_width"]) == (397.5, 393.5, 397.5)
    assert "precision_rounded" not in codes(v2(m, KIRO_LIKE))


def test_repeating_decimal_rounded_to_micron_and_warned():
    m = {**C1, "params": {**C1["params"], "width": 761, "doors": 3}}
    r = v2(m)
    d = part(r, "-door")
    assert d["width"] == 250.667  # (761 - 2 × 1,5 - 2 × 3) / 3 = 250,666…
    assert "precision_rounded" in codes(r)
    assert all(b[3] == d["width"] for b in d["boxes"])  # 3D y despiece con la misma medida


def test_edge_thickness_fallback_is_reported():
    r = v2(C1, KIRO_LIKE, edges=None)
    assert "edge_thickness_default" in codes(r)
    assert part(r, "-door")["cut_width"] == 595.1  # 596 − 2 × 0,45


def test_finished_is_cut_plus_edges_for_every_template():
    for tpl in TEMPLATES:
        for rules in ({}, KIRO_LIKE):
            for pt in v2({"id": "m", "template": tpl, "params": {}}, rules)["parts"]:
                e, t = pt["edges"], pt["edge_thickness"]
                assert abs(pt["finished_length"] - (pt["cut_length"] + t * (e["W1"] + e["W2"]))) < 1e-9, (tpl, pt["id"])
                assert abs(pt["finished_width"] - (pt["cut_width"] + t * (e["L1"] + e["L2"]))) < 1e-9, (tpl, pt["id"])
                if rules.get("edge_deduct_cut"):
                    assert (pt["finished_length"], pt["finished_width"]) == (pt["length"], pt["width"]), (tpl, pt["id"])


def test_optimizer_accepts_v2_parts():
    parts = [p for p in v2(C1, KIRO_LIKE)["parts"] if p["role"] in ("front", "carcass")]
    res = optimize(parts, 2440, 1830)
    door = next(pc for b in res["boards"] for pc in b["pieces"] if pc["part_id"] == "m-door")
    assert sorted([door["l"], door["w"]]) == [592, 712]


# ---------------------------------------------------------------- fase 2: D04, D05, D06

OVERLAY = {"back_mount": "overlay"}


def test_overlay_shelf_depth_subtracts_back_once():  # D04
    for setback in (0, 20):
        r = v2({**C1, "params": {**C1["params"], "depth": 560}}, {**OVERLAY, "shelf_setback": setback})
        s = part(r, "-shelf")
        assert s["width"] == 560 - 3 - setback
        assert all(b[2] == 3 and b[2] + b[5] == 560 - setback for b in s["boxes"])  # del fondo hacia delante


def test_groove_and_no_back_shelf_depth_unchanged():  # D04 solo afecta al fondo clavado
    for rules in ({}, {"back_mount": "none"}):
        old = part(build_module(C1, TH, rules), "-shelf")
        new = part(v2(C1, rules), "-shelf")
        assert (new["width"], new["boxes"][0][2]) == (old["width"], old["boxes"][0][2])


def test_overlay_niche_and_slide_use_full_inner_depth():  # D04, misma fórmula en repisas y correderas
    tall = v2({"id": "m", "template": "tall", "params": {}}, OVERLAY)
    niche = part(tall, "-niche")
    assert niche["width"] == 560 - 3 and all(b[2] == 3 for b in niche["boxes"])
    m = {"id": "m", "template": "base_drawers", "params": {"depth": 460}}
    fits = {**OVERLAY, "slide_length": 457}
    assert "slide_depth" not in codes(v2(m, fits))  # útil 457 en v2 (v1 decía 454)
    assert "slide_depth" in codes(build_module(m, TH, fits))
    assert "slide_depth" in codes(v2(m, {**OVERLAY, "slide_length": 458}))


def test_shelves_have_equal_gaps():  # D05
    for tpl in TEMPLATES:
        for n in (1, 2, 3, 5):
            for rules in ({}, OVERLAY, {"assembly": "over"}):
                r = v2({"id": "m", "template": tpl, "params": {"shelves": n, "niche_height": 0}}, rules)
                if not r["parts"]:
                    continue
                prm, t = r["params"], TH["carcass"]
                y0, Hc = float(prm.get("plinth") or 0), float(prm["height"]) - float(prm.get("plinth") or 0)
                ys = sorted(b[1] for b in part(r, "-shelf")["boxes"])
                edges = [y0 + t] + [y for y in ys for _ in (0, 1)] + [y0 + Hc - t]
                # huecos: suelo→1.º, entre entrepaños (descontando su espesor) y último→techo
                gaps = [edges[1] - edges[0]] + [ys[i + 1] - ys[i] - t for i in range(len(ys) - 1)] + [edges[-1] - (ys[-1] + t)]
                assert max(gaps) - min(gaps) <= 0.002, (tpl, n, rules, gaps)


def test_overlay_carcass_sits_in_front_of_back():  # D06
    for tpl in ("base", "closet", "open", "floating", "wall", "tall"):
        r = v2({"id": "m", "template": tpl, "params": {}}, OVERLAY)
        D = float(r["params"]["depth"])
        back = part(r, "-back")["boxes"][0]
        assert back[2] == 0 and back[5] == 3
        for pt in r["parts"]:
            if pt["role"] == "carcass":
                for b in pt["boxes"]:
                    assert b[2] >= 3 and b[2] + b[5] <= D + 1e-9, (tpl, pt["id"], b)
        for suffix in ("-side", "-bottom"):
            assert all(b[2] + b[5] == D for b in part(r, suffix)["boxes"]), (tpl, suffix)


def test_groove_geometry_identical_to_v1_except_shelf_height():
    r1, r2 = build_module(C1, TH), v2(C1)
    for p1 in r1["parts"]:
        if p1["id"] == "m-rail":  # fase 5: v2 separa los travesaños en dos piezas (delantero, trasero)
            v2_boxes = part(r2, "-rail")["boxes"] + part(r2, "-railb")["boxes"]
        else:
            v2_boxes = part(r2, p1["id"][1:])["boxes"]
        assert len(v2_boxes) == len(p1["boxes"]), p1["id"]
        for b1, b2 in zip(p1["boxes"], v2_boxes):
            same = [abs(a - b) < 1e-3 for a, b in zip(b1, b2)]
            if p1["id"] == "m-shelf":
                same[1] = True  # la altura sí cambia (D05)
            assert all(same), (p1["id"], b1, b2)


def _catalog():
    mats = {"mc": {"id": "mc", "name": "Mel 18", "thickness": 18, "board_length": 2440, "board_width": 1830, "price_per_board": 100, "has_grain": True},
            "mb": {"id": "mb", "name": "HDF 3", "thickness": 3, "board_length": 2440, "board_width": 1830, "price_per_board": 30, "has_grain": False}}
    edges = {"e1": {"id": "e1", "name": "PVC 0.45", "thickness": 0.45, "price_per_m": 1}, "e2": {"id": "e2", "name": "PVC 2", "thickness": 2, "price_per_m": 2}}
    prefs = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc", "edge": "e1", "edge_front": "e2"},
             "rules": KIRO_LIKE}
    proj = {"engine_version": "v2", "spaces": [{"id": "s", "measurements_confirmed": True, "modules": [{**C1, "name": "C1"}]}]}
    return proj, mats, edges, prefs


def test_compute_project_v2_needs_server_flag():
    proj, mats, edges, prefs = _catalog()
    old = os.environ.pop(project_calc.V2_ENV_FLAG, None)
    try:
        off = project_calc.compute_project(proj, mats, edges, {}, prefs, {})
        assert "engine_version" not in off
        assert next(p for p in off["parts"] if p["id"] == "m-door")["cut_width"] == 595.1  # v1: 0,45 global
        os.environ[project_calc.V2_ENV_FLAG] = "1"
        on = project_calc.compute_project(proj, mats, edges, {}, prefs, {})
        assert on["engine_version"] == "v2"
        door = next(p for p in on["parts"] if p["id"] == "m-door")
        assert (door["cut_length"], door["cut_width"]) == (712, 592)  # canto e2 de 2 mm del catálogo
        assert {"pricing", "cutting", "edges", "parts", "stats"} <= set(on)
        no_req = project_calc.compute_project({**proj, "engine_version": None}, mats, edges, {}, prefs, {})
        assert "engine_version" not in no_req  # con la bandera, v2 solo si se pide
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
