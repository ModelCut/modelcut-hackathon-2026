"""Enlace público del cliente: no expone datos internos y guarda lo necesario para abrir puertas y cajones.

Usa las rutas reales de routes/quotes.py con los sustitutos en memoria de test_quote_commercial.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_quote_commercial import _load_routes, compute, project, quote_from  # noqa: E402
from engine.share_geometry import DRAWER_TRAVEL_RATIO, share_boxes  # noqa: E402

FORBIDDEN = {"cost", "unit", "price", "price_per_m", "price_per_board", "pricing", "internal_cost", "profit", "profit_pct_on_sale",
             "margin_pct", "margin_mode", "lines", "length_m", "ip", "user_agent", "part", "parts", "cut_length", "cut_width",
             "edge_m", "edges", "warnings", "price_confirmation", "history", "portal_token"}


def keys_deep(o, acc=None):
    acc = set() if acc is None else acc
    if isinstance(o, dict):
        for k, v in o.items():
            acc.add(k)
            keys_deep(v, acc)
    elif isinstance(o, list):
        for v in o:
            keys_deep(v, acc)
    return acc


def drawer_project():
    p = project(countertop={"mode": "included", "type": "granito", "length_m": 2.4, "price_per_m": 350000})
    p["spaces"][0]["modules"] = [{"id": "a", "template": "base", "name": "Base", "params": {}},
                                 {"id": "b", "template": "base_drawers", "name": "Cajonera", "x": 600, "params": {}}]
    return p


def public_for(p):
    R, _ = _load_routes()
    c = compute(proj=p)
    snap = {"pricing": c["pricing"], "spaces": p["spaces"], "geometry": R._geometry(c), "materials_used": ["Mel 18"]}
    for g in snap["geometry"]:
        g.pop("materials", None)
        g["colors"] = {"carcass": "#fff", "front": "#fff", "back": "#fff", "drawer": "#fff", "plinth": "#fff"}
    q = quote_from(c, snapshot=snap, response={"action": "approve", "name": "Cliente", "comment": "", "at": "2026-11-19", "revision": 1,
                                                "ip": "10.0.0.1", "user_agent": "Navegador"},
                   price_confirmation={"fingerprint": "x"}, portal_token="tok",
                   totals={k: c["pricing"][k] for k in ("sale_subtotal", "discount", "tax_pct", "tax", "total")},
                   visibility={"images": True, "drawing_2d": True, "model_3d": True, "materials": True, "item_detail": True})
    return R.public_view(q, {"name": "Taller", "phone": "1", "logo_file_id": None}, {"name": "Cliente"}, {"currency": "COP"}), c


def test_public_view_has_no_internal_data():
    pub, _ = public_for(drawer_project())
    leaked = keys_deep(pub) & FORBIDDEN
    assert not leaked, leaked
    assert not any("materials" in g for g in pub["geometry"])  # ids de material internos (la visibilidad «materials» es otra cosa)
    assert pub["spaces"][0]["countertop"] == {"type": "granito", "mode": "included"}
    assert pub["response"] == {"action": "approve", "name": "Cliente", "comment": "", "at": "2026-11-19", "revision": 1}
    assert set(pub["totals"]) == {"sale_subtotal", "discount", "tax_pct", "tax", "total"}


def test_new_quotes_store_doors_and_drawers():
    pub, c = public_for(drawer_project())
    geo = {g["id"]: g for g in pub["geometry"]}
    assert any(b["door"] for b in geo["a"]["boxes"]) and not geo["a"]["drawers"]
    dr = geo["b"]["drawers"]
    assert len(dr) == 3 and all(d["complete"] and d["travel"] > 0 for d in dr)
    fronts = [b for b in geo["b"]["boxes"] if b.get("drawerIndex") is not None and not b.get("illustrative")]
    boxes = [b for b in geo["b"]["boxes"] if b.get("illustrative")]
    assert sorted(b["drawerIndex"] for b in fronts) == [0, 1, 2] and not any(b["door"] for b in fronts)
    assert len(boxes) == 5 * 3  # dos laterales, frente y trasera interiores y fondo por cajón (como geometry.js)
    mod = next(m for m in c["modules"] if m["id"] == "b")
    sides = next(p for p in mod["parts"] if p["id"].endswith("-dbs"))
    assert dr[0]["travel"] == round(DRAWER_TRAVEL_RATIO * sides["length"])


def test_visible_boxes_unchanged_for_2d_and_pdf():
    # Las cajas que ya existían (2D y PDF) son las mismas y en el mismo orden; solo se añaden marcas y cajas de cajón.
    c = compute(proj=drawer_project())
    for m in c["modules"]:
        boxes, _ = share_boxes(m)
        before = [{"role": p["role"], "b": b} for p in m["parts"] if p["visible"] for b in p["boxes"]]
        assert [{"role": x["role"], "b": x["b"]} for x in boxes[:len(before)]] == before
        assert all(x.get("illustrative") for x in boxes[len(before):])
