"""Validación comercial de cotizaciones (fase 8C): reglas puras y rutas reales de routes/quotes.py.

Las rutas se cargan con sustitutos mínimos en memoria de fastapi, core.db, core.security, routes.projects,
routes.crm y pdf.quote_pdf (no hacen falta FastAPI, MongoDB ni ReportLab). El cálculo de precios es el real
(engine.project_calc). Precios de ensayo, no datos de producto.

Uso: pytest tests/test_quote_commercial.py   o   python tests/test_quote_commercial.py
"""
import asyncio
import copy
import importlib.util
import os
import sys
import types
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from engine import project_calc  # noqa: E402
from engine.quote_checks import check_quote, commercial_gate, fingerprint, portal_gate, price_issues  # noqa: E402

MATS = {"mc": {"id": "mc", "name": "Mel 18", "thickness": 18, "board_length": 2440, "board_width": 1830, "price_per_board": 100, "has_grain": False},
        "mb": {"id": "mb", "name": "HDF 3", "thickness": 3, "board_length": 2440, "board_width": 1830, "price_per_board": 30, "has_grain": False}}
EDGES = {"e1": {"id": "e1", "name": "PVC 0.45", "thickness": 0.45, "price_per_m": 1}}
HW = {"hg": {"id": "hg", "name": "Bisagra", "type": "hinge", "price": 3, "specs": {}},
      "hd": {"id": "hd", "name": "Manija", "type": "handle", "price": 2, "specs": {}},
      "lg": {"id": "lg", "name": "Pata", "type": "leg", "price": 1, "specs": {}}}
PREFS = {"default_materials": {"carcass": "mc", "back": "mb", "front": "mc", "drawer": "mc", "edge": "e1", "edge_front": "e1"},
         "default_hardware": {"hinge": "hg", "handle": "hd", "leg": "lg"}}
COMMERCIAL = {"margin_mode": "markup_on_cost", "margin_pct": 30, "tax_pct": 19,
              # Servicios con importe: desde la fase previa a los concursos, un servicio en 0 sin justificar es incompleto.
              "cutting_per_board": 5, "labor_per_module": 50, "assembly_cost": 20, "installation_cost": 30, "transport_cost": 10}
# Mecanizado y subcontrataciones no tienen valor por defecto: el proyecto de ensayo los marca como «no aplica».
NA = {"justification": "not_applicable"}
BASE_SETTINGS = {"machining": NA, "subcontracts": NA}


def project(pricing=None, countertop=None, settings=True):
    sp = {"id": "s", "name": "Cocina", "measurements_confirmed": True,
          "modules": [{"id": "a", "template": "base", "name": "Base", "params": {}}]}
    if countertop:
        sp["countertop"] = countertop
    p = {"id": "p1", "company_id": "co", "name": "P", "spaces": [sp]}
    pr = dict(pricing or {})
    if settings:
        pr["line_settings"] = {**BASE_SETTINGS, **(pr.get("line_settings") or {})}
    if pr:
        p["pricing"] = pr
    return p


def compute(mats=None, edges=None, hw=None, proj=None, version="v1"):
    prefs = dict(PREFS)
    old = os.environ.pop(project_calc.V2_ENV_FLAG, None)
    try:
        if version == "v2":
            prefs["engine_version"] = "v2"
            os.environ[project_calc.V2_ENV_FLAG] = "1"
        return project_calc.compute_project(proj or project(), mats or MATS, EDGES if edges is None else edges,
                                            HW if hw is None else hw, prefs, COMMERCIAL)
    finally:
        os.environ.pop(project_calc.V2_ENV_FLAG, None)
        if old is not None:
            os.environ[project_calc.V2_ENV_FLAG] = old


def with_price(table, key, price, field="price"):
    t = copy.deepcopy(table)
    t[key][field] = price
    return t


def quote_from(c, **extra):
    return {"id": "q1", "company_id": "co", "project_id": "p1", "status": "draft", "number": "COT-0001", "revision": 1,
            "snapshot": {"pricing": c["pricing"], "spaces": [], "geometry": []}, "totals": {}, "history": [], "items": [],
            "created_at": "2026-11-21T00:00:00+00:00", "visibility": {}, "title": "T", **extra}


def reasons(items):
    return sorted((i["key"], i["reason"]) for i in items)


# ---------------------------------------------------------------- reglas puras

def test_valid_prices_need_nothing():
    for v in ("v1", "v2"):
        c = check_quote(quote_from(compute(version=v)))
        assert not c["blocking"] and not c["incomplete"] and c["can_proceed"] and not c["confirmed"], v


def test_zero_missing_invalid_are_incomplete_per_category():
    cases = [
        (dict(hw=with_price(HW, "hg", 0)), ("hw:hg", "zero")),
        (dict(hw=with_price(HW, "hg", None)), ("hw:hg", "missing")),
        (dict(hw=with_price(HW, "hg", "abc")), ("hw:hg", "invalid")),
        (dict(mats=with_price(MATS, "mc", 0, "price_per_board")), ("board:mc", "zero")),
        (dict(mats=with_price(MATS, "mc", "abc", "price_per_board")), ("board:mc", "invalid")),  # antes: ValueError
        (dict(edges=with_price(EDGES, "e1", None, "price_per_m")), ("edge:e1", "missing")),
        (dict(proj=project(countertop={"mode": "included", "length_m": 2, "type": "granito"})), ("ct:s", "missing")),
    ]
    for kw, expected in cases:
        c = price_issues(compute(**kw)["pricing"])
        assert not c["blocking"] and expected in reasons(c["incomplete"]), (kw, c)


def test_negative_prices_block_everywhere():
    cases = [
        (dict(hw=with_price(HW, "hd", -2)), ("hw:hd", "negative")),
        (dict(mats=with_price(MATS, "mb", -30, "price_per_board")), ("board:mb", "negative")),
        (dict(edges=with_price(EDGES, "e1", -1, "price_per_m")), ("edge:e1", "negative")),
        (dict(proj=project(countertop={"mode": "included", "length_m": 2, "price_per_m": -10})), ("ct:s", "negative")),
        (dict(proj=project(pricing={"labor": -50})), ("labor", "negative_cost")),  # otro concepto
        (dict(proj=project(pricing={"overrides": {"hw:hg": -5}})), ("hw:hg", "negative_cost")),  # ajuste manual
    ]
    for kw, expected in cases:
        c = price_issues(compute(**kw)["pricing"])
        assert expected in reasons(c["blocking"]), (kw, c["blocking"])


def test_negative_total_blocks():
    c = price_issues(compute(proj=project(pricing={"overrides": {"sale_subtotal": -100}}))["pricing"])
    assert ("sale_subtotal", "negative_total") in reasons(c["blocking"]) and ("total", "negative_total") in reasons(c["blocking"])


def test_zero_services_are_incomplete_unless_justified():
    # Decisión 2 (fase previa a los concursos): antes no se avisaba de los servicios en 0.
    c = price_issues(compute(proj=project(pricing={"labor": 0, "transport": 0}))["pricing"])
    assert not c["blocking"] and reasons(c["incomplete"]) == [("labor", "zero"), ("transport", "zero")]
    c = price_issues(compute(proj=project(settings=False))["pricing"])
    assert reasons(c["incomplete"]) == [("machining", "zero"), ("subcontracts", "zero")]
    ls = {"labor": {"justification": "included"}, "transport": {"justification": "not_applicable"}}
    c = price_issues(compute(proj=project(pricing={"labor": 0, "transport": 0, "line_settings": ls}))["pricing"])
    assert not c["incomplete"] and not c["blocking"]


def test_project_zero_on_priced_catalog_line_is_incomplete():
    # Antes no se detectaba: el precio unitario de la línea seguía siendo el del catálogo.
    for pricing in ({"overrides": {"hw:hg": 0}}, {"line_settings": {"hw:hg": {"unit": 0}}}):
        c = price_issues(compute(proj=project(pricing=pricing))["pricing"])
        assert ("hw:hg", "zero") in reasons(c["incomplete"]), pricing


def test_client_supplied_and_pending():
    ls = {"board:mc": {"justification": "client_supplied"}}
    c = compute(proj=project(pricing={"line_settings": ls}))
    ln = next(l for l in c["pricing"]["lines"] if l["key"] == "board:mc")
    assert ln["cost"] == 0 and ln["unit"] == 0 and ln["catalog_unit"] == 100 and ln["justification"] == "client_supplied"
    assert not price_issues(c["pricing"])["incomplete"]
    c = price_issues(compute(proj=project(pricing={"line_settings": {"hw:hg": {"justification": "pending"}}}))["pricing"])
    assert ("hw:hg", "pending") in reasons(c["incomplete"])


def test_zero_total_is_incomplete_and_negative_still_blocks_with_justification():
    c = price_issues(compute(proj=project(pricing={"overrides": {"sale_subtotal": 0}}))["pricing"])
    assert ("total", "zero_total") in reasons(c["incomplete"])
    ls = {"hw:hd": {"justification": "pending"}}
    c = price_issues(compute(hw=with_price(HW, "hd", -2), proj=project(pricing={"line_settings": ls}))["pricing"])
    assert ("hw:hd", "negative") in reasons(c["blocking"])


def test_confirmation_does_not_cover_new_concepts():
    c = compute(hw=with_price(HW, "hg", 0))
    q = quote_from(c)
    fp = check_quote(q)["fingerprint"]
    q["price_confirmation"] = {"fingerprint": fp, "concepts": ["hw:hg"]}
    assert check_quote(q)["confirmed"]
    q["price_confirmation"] = {"fingerprint": fp, "concepts": []}  # confirmada con otra regla: faltan conceptos
    assert not check_quote(q)["confirmed"]


def test_manual_override_with_positive_cost_has_a_price():
    hw = with_price(HW, "hg", 0)
    assert ("hw:hg", "zero") in reasons(price_issues(compute(hw=hw)["pricing"])["incomplete"])
    c = price_issues(compute(hw=hw, proj=project(pricing={"overrides": {"hw:hg": 12}}))["pricing"])
    assert not c["incomplete"]


def test_combination_negative_wins_over_confirmation():
    c = compute(hw={**with_price(HW, "hd", -2), "hg": {**HW["hg"], "price": 0}})
    q = quote_from(c)
    q["price_confirmation"] = {"fingerprint": fingerprint(c["pricing"])}
    d = commercial_gate(q, "compartir")
    assert d["code"] == "price_blocked" and reasons(d["blocking"]) == [("hw:hd", "negative")]
    assert ("hw:hg", "zero") in reasons(d["incomplete"])


def test_confirmation_is_tied_to_content():
    c1 = compute(hw=with_price(HW, "hg", 0))
    q = quote_from(c1)
    assert commercial_gate(q, "x")["code"] == "price_confirmation_required"
    q["price_confirmation"] = {"fingerprint": check_quote(q)["fingerprint"]}
    assert commercial_gate(q, "x") is None and check_quote(q)["confirmed"]
    assert commercial_gate(q, "y") is None  # sin repetir mientras no cambie
    c2 = compute(hw={**with_price(HW, "hg", 0), "hd": {**HW["hd"], "price": 5}})  # cambia otro precio
    q2 = {**q, "snapshot": {"pricing": c2["pricing"]}}
    assert commercial_gate(q2, "x")["code"] == "price_confirmation_required"


def test_fingerprint_stable_and_sensitive():
    a, b = compute(), compute()
    assert fingerprint(a["pricing"]) == fingerprint(b["pricing"])
    c = compute(hw=with_price(HW, "hg", 4))
    assert fingerprint(a["pricing"]) != fingerprint(c["pricing"])


def test_legacy_snapshot_without_status():
    c = compute(hw=with_price(HW, "hg", 0))
    for ln in c["pricing"]["lines"]:
        ln.pop("price_status", None)
    assert ("hw:hg", "zero") in reasons(price_issues(c["pricing"])["incomplete"])


def test_calculations_and_quantities_unchanged_by_status():
    ok, bad = compute(), compute(hw=with_price(HW, "hg", 0))
    assert [p["length"] for p in ok["parts"]] == [p["length"] for p in bad["parts"]]
    assert [(h["hardware_id"], h["qty"]) for h in ok["hardware"]] == [(h["hardware_id"], h["qty"]) for h in bad["hardware"]]
    assert all("price_status" not in ln for ln in ok["pricing"]["lines"])  # líneas correctas sin campo nuevo


def test_v2_same_rules():
    c = price_issues(compute(hw=with_price(HW, "hd", -2), version="v2")["pricing"])
    assert ("hw:hd", "negative") in reasons(c["blocking"])


# ---------------------------------------------------------------- rutas reales con sustitutos en memoria

class _HTTPException(Exception):
    def __init__(self, status_code, detail=None):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail


class _Router:
    def __init__(self, **kw):
        pass

    def _deco(self, *a, **kw):
        return lambda f: f
    get = post = put = delete = _deco


class _Response:
    def __init__(self, content=None, media_type=None, headers=None):
        self.body, self.media_type = content, media_type


def _match(doc, flt):
    return all(doc.get(k) == v for k, v in flt.items())


class _Cursor:
    def __init__(self, docs):
        self.docs = docs

    def sort(self, *a, **k):
        return self

    async def to_list(self, n):
        return [copy.deepcopy(d) for d in self.docs]


class _Coll:
    def __init__(self):
        self.docs = []

    async def find_one(self, flt=None, *a, sort=None, **k):
        hits = [d for d in self.docs if _match(d, flt or {})]
        if sort:
            key, direction = sort[0]
            hits.sort(key=lambda d: d.get(key, 0), reverse=direction < 0)
        return copy.deepcopy(hits[0]) if hits else None

    def find(self, flt=None, *a, **k):
        return _Cursor([d for d in self.docs if _match(d, {kk: vv for kk, vv in (flt or {}).items() if not isinstance(vv, dict)})])

    async def insert_one(self, doc):
        self.docs.append(copy.deepcopy(doc))

    async def update_one(self, flt, upd, upsert=False):
        for d in self.docs:
            if _match(d, flt):
                d.update(copy.deepcopy(upd.get("$set", {})))
                for k, v in upd.get("$push", {}).items():
                    d.setdefault(k, []).append(copy.deepcopy(v))
                return

    async def find_one_and_update(self, flt, upd, upsert=False, return_document=True):
        d = await self.find_one(flt)
        if not d:
            d = {**flt, "n": 0}
            self.docs.append(d)
        for x in self.docs:
            if _match(x, flt):
                x["n"] = x.get("n", 0) + upd.get("$inc", {}).get("n", 0)
                return copy.deepcopy(x)


class _DB:
    def __init__(self):
        self._c = {}

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self._c.setdefault(name, _Coll())


STATE = {"compute_kw": {}}


def _load_routes():
    db = _DB()
    stubs = {
        "fastapi": types.SimpleNamespace(APIRouter=_Router, Depends=lambda *a, **k: None, HTTPException=_HTTPException, Request=object),
        "fastapi.responses": types.SimpleNamespace(Response=_Response),
        "core": types.ModuleType("core"),
        "core.db": types.SimpleNamespace(db=db, now_iso=lambda: "2026-11-21T00:00:00+00:00", new_id=lambda p="": p + "x" + str(len(db.quotes.docs)),
                                         clean=lambda d: {k: v for k, v in d.items() if k != "_id"} if d else d,
                                         audit=lambda *a, **k: None),
        "core.security": types.SimpleNamespace(require_member=None, decode_token=lambda *a: None),
        "routes": types.ModuleType("routes"),
        "routes.projects": types.SimpleNamespace(_get=None, compute_for=None),
        "routes.crm": types.SimpleNamespace(log_activity=None),
        "pdf": types.ModuleType("pdf"),
        "pdf.quote_pdf": types.SimpleNamespace(build_pdf=lambda *a, **k: b"%PDF-stub"),
    }

    async def _get(user, pid):
        return await db.projects.find_one({"id": pid})

    async def compute_for(p, company):
        return compute(proj=p, **STATE["compute_kw"])

    async def log_activity(*a, **k):
        return None
    stubs["routes.projects"]._get, stubs["routes.projects"].compute_for = _get, compute_for
    stubs["routes.crm"].log_activity = log_activity
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location("quotes_under_test", BACKEND / "routes" / "quotes.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        async def not_owner(request, company_id):  # importa core.security en tiempo de llamada; no es parte de la regla
            return False
        mod._is_owner = not_owner
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return mod, db


USER = {"id": "u1", "company_id": "co"}
REQ = types.SimpleNamespace(cookies={}, client=types.SimpleNamespace(host="127.0.0.1"), headers={})


def run(coro):
    return asyncio.run(coro)


def setup(compute_kw=None, status="draft", token=None):
    R, db = _load_routes()
    STATE["compute_kw"] = compute_kw or {}
    c = compute(**STATE["compute_kw"])
    run(db.quotes.insert_one(quote_from(c, status=status, portal_token=token)))
    run(db.projects.insert_one(project()))
    run(db.companies.insert_one({"id": "co", "name": "Taller", "country": "CO"}))
    run(db.countries.insert_one({"code": "CO", "currency": "COP"}))
    return R, db


def expect_409(coro, code=None):
    try:
        run(coro)
    except _HTTPException as e:
        assert e.status_code == 409, e.status_code
        if code:
            assert isinstance(e.detail, dict) and e.detail["code"] == code, e.detail
        return e.detail
    raise AssertionError("se esperaba 409")


def test_routes_valid_prices_flow_without_confirmation():
    R, db = setup()
    chk = run(R.price_check("q1", user=USER))
    assert chk["can_proceed"] and not chk["incomplete"] and not chk["confirmed"]
    assert run(R.share("q1", user=USER))["status"] == "shared"
    assert run(R.mark_sent("q1", {"channel": "otro"}, user=USER))["status"] == "sent"
    assert run(R.quote_pdf("q1", user=USER)).body == b"%PDF-stub"


def test_routes_negative_blocks_share_send_pdf_and_confirm():
    R, db = setup({"hw": with_price(HW, "hd", -2)})
    expect_409(R.share("q1", user=USER), "price_blocked")
    expect_409(R.mark_sent("q1", {"channel": "otro"}, user=USER), "price_blocked")
    expect_409(R.quote_pdf("q1", user=USER), "price_blocked")
    fp = run(R.price_check("q1", user=USER))["fingerprint"]
    expect_409(R.price_confirm("q1", {"fingerprint": fp, "acknowledged": True}, user=USER), "price_blocked")
    q = run(db.quotes.find_one({"id": "q1"}))
    assert q["status"] == "draft" and not q.get("portal_token") and "price_confirmation" not in q
    assert q["snapshot"]["pricing"] == compute(hw=with_price(HW, "hd", -2))["pricing"]  # precios intactos


def test_routes_incomplete_requires_explicit_confirmation_once():
    R, db = setup({"hw": with_price(HW, "hg", 0)})
    d = expect_409(R.share("q1", user=USER), "price_confirmation_required")
    assert reasons(d["incomplete"]) == [("hw:hg", "zero")]
    expect_409(R.quote_pdf("q1", user=USER), "price_confirmation_required")
    fp = run(R.price_check("q1", user=USER))["fingerprint"]
    try:
        run(R.price_confirm("q1", {"fingerprint": fp}, user=USER))
        raise AssertionError("sin aceptar expresamente no debe confirmar")
    except _HTTPException as e:
        assert e.status_code == 400
    expect_409(R.price_confirm("q1", {"fingerprint": "otra", "acknowledged": True}, user=USER), "price_changed")
    res = run(R.price_confirm("q1", {"fingerprint": fp, "acknowledged": True}, user=USER))
    assert res["confirmed"] and res["can_proceed"]
    assert run(R.quote_pdf("q1", user=USER)).body == b"%PDF-stub"  # sin volver a preguntar
    assert run(R.share("q1", user=USER))["status"] == "shared"
    assert run(R.mark_sent("q1", {"channel": "otro"}, user=USER))["status"] == "sent"
    hist = [h["event"] for h in run(db.quotes.find_one({"id": "q1"}))["history"]]
    assert "price_incomplete_confirmed" in hist


def test_routes_refresh_with_new_prices_invalidates_confirmation():
    R, db = setup({"hw": with_price(HW, "hg", 0)})
    fp = run(R.price_check("q1", user=USER))["fingerprint"]
    run(R.price_confirm("q1", {"fingerprint": fp, "acknowledged": True}, user=USER))
    STATE["compute_kw"] = {"hw": {**with_price(HW, "hg", 0), "lg": {**HW["lg"], "price": 0}}}  # otro precio en 0
    run(R.refresh_quote("q1", user=USER))  # actualizar desde el diseño sigue disponible
    expect_409(R.share("q1", user=USER), "price_confirmation_required")


def test_routes_refresh_and_edit_still_available_with_negatives():
    R, db = setup({"hw": with_price(HW, "hd", -2)})
    assert run(R.update_quote("q1", {"title": "Nuevo"}, user=USER))["title"] == "Nuevo"
    STATE["compute_kw"] = {}  # el carpintero corrige el precio
    run(R.refresh_quote("q1", user=USER))
    assert run(R.share("q1", user=USER))["status"] == "shared"


def test_routes_revision_does_not_inherit_confirmation():
    R, db = setup({"hw": with_price(HW, "hg", 0)})
    fp = run(R.price_check("q1", user=USER))["fingerprint"]
    run(R.price_confirm("q1", {"fingerprint": fp, "acknowledged": True}, user=USER))
    run(R.share("q1", user=USER))
    nq = run(R.revise("q1", user=USER))
    assert "price_confirmation" not in nq
    expect_409(R.share(nq["id"], user=USER), "price_confirmation_required")


def test_portal_blocks_legacy_negative_quotes_only():
    R, db = setup({"hw": with_price(HW, "hd", -2)}, status="shared", token="tok")
    for coro in (R.portal("tok", REQ), R.portal_pdf("tok"), R.portal_respond("tok", {"action": "approve", "name": "C"}, REQ)):
        d = expect_409(coro)
        assert isinstance(d, str) and "precio" not in d.lower()  # sin detalles internos para el cliente
    R2, _ = setup({"hw": with_price(HW, "hg", 0)}, status="shared", token="tok")
    assert run(R2.portal("tok", REQ))["number"] == "COT-0001"  # incompleto ya compartido: sigue visible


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
