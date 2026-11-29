# ModelCut API regression: auth, parametric engine via API, catalog, quotes/portal, CRM, isolation, admin
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
PWD = "Prueba123!"
ADMIN = (os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"])


def _register(prefix):
    s = requests.Session()
    email = f"TEST_{prefix}_{uuid.uuid4().hex[:6]}@example.com"
    r = s.post(f"{API}/auth/register", json={"email": email, "password": PWD, "name": f"TEST {prefix}", "business_name": f"TEST_{prefix} Co", "country": "CO"})
    assert r.status_code == 200, r.text
    s.email = email
    return s


@pytest.fixture(scope="module")
def ua():
    s = _register("carpA")
    yield s
    s.delete(f"{API}/account")


@pytest.fixture(scope="module")
def ub():
    s = _register("carpB")
    yield s
    s.delete(f"{API}/account")


def mats(s):
    return {m["name"]: m for m in s.get(f"{API}/catalog/materials").json()}


def new_module(s, tpl, x=0, width=None):
    m = s.post(f"{API}/modules/default", json={"template": tpl, "x": x}).json()
    if width:
        m["params"]["width"] = width
    return m


def make_project(s, modules, confirmed=True, width=3000, client_id=None):
    p = s.post(f"{API}/projects", json={"name": "TEST_proj", "category": "cocinas", "client_id": client_id}).json()
    sp = p["spaces"][0]
    sp.update({"width": width, "height": 2400, "depth": 600, "measurements_confirmed": confirmed, "modules": modules})
    r = s.put(f"{API}/projects/{p['id']}", json={"spaces": [sp]})
    assert r.status_code == 200, r.text
    return r.json()


def confirm_prices(s, qid):
    """Fase 8C: con el catálogo inicial (precios 0) hay que confirmar antes de enviar o exportar."""
    chk = s.get(f"{API}/quotes/{qid}/price-check").json()
    assert not chk["blocking"], chk
    if chk["incomplete"] and not chk["confirmed"]:
        r = s.post(f"{API}/quotes/{qid}/price-confirm", json={"fingerprint": chk["fingerprint"], "acknowledged": True})
        assert r.status_code == 200 and r.json()["confirmed"], r.text
    return chk


def part(compute, suffix, mod_idx=0):
    mid = compute["modules"][mod_idx]["id"]
    return next(p for p in compute["parts"] if p["id"].startswith(mid) and p["id"].endswith(suffix))


# ---------- Auth ----------
class TestAuth:
    def test_register_me_cookies(self, ua):
        assert "access_token" in ua.cookies and "refresh_token" in ua.cookies
        me = ua.get(f"{API}/auth/me").json()
        assert me["user"]["email"] == ua.email.lower()
        assert me["user"]["role"] == "carpenter"
        assert "password_hash" not in me["user"]
        assert me["company"]["country"] == "CO"

    def test_duplicate_register(self, ua):
        r = requests.post(f"{API}/auth/register", json={"email": ua.email, "password": PWD, "name": "x"})
        assert r.status_code == 400

    def test_login_ok_and_wrong(self, ua):
        r = requests.post(f"{API}/auth/login", json={"email": ua.email, "password": PWD})
        assert r.status_code == 200 and r.json()["email"] == ua.email.lower()
        assert requests.post(f"{API}/auth/login", json={"email": ua.email, "password": "bad"}).status_code == 401

    def test_lockout(self):
        email = f"TEST_lock_{uuid.uuid4().hex[:6]}@example.com"
        codes = [requests.post(f"{API}/auth/login", json={"email": email, "password": "x"}).status_code for _ in range(6)]
        assert codes[:5] == [401] * 5 and codes[5] == 429, codes

    def test_refresh_logout_forgot(self):
        s = _register("refresh")
        assert s.post(f"{API}/auth/refresh").json()["ok"] is True
        # DEV-029a: la recuperación está desactivada (503) hasta que exista un proveedor de correo (EMAIL_DELIVERY_ENABLED).
        forgot = s.post(f"{API}/auth/forgot-password", json={"email": s.email})
        assert forgot.status_code == 503 or forgot.json()["ok"] is True
        s.delete(f"{API}/account")
        r = requests.post(f"{API}/auth/logout")
        assert r.status_code == 200
        assert requests.get(f"{API}/auth/me").status_code == 401


# ---------- Engine via API ----------
class TestEngine:
    def test_bottom_between_15mm_and_over(self, ua):
        d = make_project(ua, [new_module(ua, "base", 0, 800)])
        assert part(d["compute"], "-bottom")["length"] == 764
        p = d["project"]
        m15 = mats(ua)["Melamina Blanco 15 mm"]["id"]
        p["spaces"][0]["modules"][0].setdefault("materials", {})["carcass"] = m15
        d2 = ua.put(f"{API}/projects/{p['id']}", json={"spaces": p["spaces"]}).json()
        assert part(d2["compute"], "-bottom")["length"] == 770
        # assembly over via company prefs
        comp = ua.get(f"{API}/auth/me").json()["company"]
        prefs = comp.get("prefs", {})
        prefs.setdefault("rules", {})["assembly"] = "over"
        ua.put(f"{API}/company", json={"prefs": prefs})
        d3 = ua.get(f"{API}/projects/{p['id']}").json()
        prefs["rules"]["assembly"] = "between"
        ua.put(f"{API}/company", json={"prefs": prefs})
        assert part(d3["compute"], "-bottom")["length"] == 800

    def test_catalog_price_updates_cost(self, ua):
        d = make_project(ua, [new_module(ua, "base", 0, 800)])
        mb = mats(ua)["Melamina Blanco 18 mm"]
        r = ua.put(f"{API}/catalog/materials/{mb['id']}", json={"price_per_board": 250000})
        assert r.status_code == 200
        new = r.json()
        assert new["company_id"] and new["overrides"] == mb["id"]
        c = ua.get(f"{API}/projects/{d['project']['id']}").json()["compute"]
        line = next(l for l in c["pricing"]["lines"] if l["key"] == f"board:{new['id']}")
        assert line["cost"] == line["qty"] * 250000 and line["qty"] >= 1
        assert c["pricing"]["internal_cost"] > 0

    def test_slide_specs_change_drawer(self, ua):
        d = make_project(ua, [new_module(ua, "base_drawers", 0, 600)])
        w0 = part(d["compute"], "-dbf")["length"]
        hw = ua.post(f"{API}/catalog/hardware", json={"name": "TEST_slide", "type": "slide", "price": 0,
                                                     "specs": {"clearance_total": 40, "lengths": [300, 400, 500]}}).json()
        p = d["project"]
        p["spaces"][0]["modules"][0]["hardware"] = {"slide": hw["id"]}
        d2 = ua.put(f"{API}/projects/{p['id']}", json={"spaces": p["spaces"]}).json()
        w1 = part(d2["compute"], "-dbf")["length"]
        assert w1 == w0 - 14, (w0, w1)

    def test_grain_group(self, ua):
        m = new_module(ua, "base_drawers", 0, 600)
        m["materials"] = {"front": mats(ua)["Melamina Roble Claro 18 mm"]["id"]}
        d = make_project(ua, [m])
        cut = next(c for c in d["compute"]["cutting"] if "Roble" in c["material_name"])
        groups = [pc for b in cut["boards"] for pc in b["pieces"] if pc.get("group")]
        assert len(groups) == 3, cut["boards"][0]["pieces"]

    def test_warnings(self, ua):
        d = make_project(ua, [new_module(ua, "base", 0, 800), new_module(ua, "base", 500, 800), new_module(ua, "base", 2500, 800)], confirmed=False)
        msgs = " | ".join(w["msg"] for w in d["compute"]["warnings"])
        assert "supera el ancho disponible" in msgs and "Colisión" in msgs
        assert d["compute"]["fabricable"] is False and d["compute"]["measurements_confirmed"] is False


# ---------- Quotes & portal ----------
class TestQuotes:
    def test_full_flow(self, ua):
        cl = ua.post(f"{API}/clients", json={"name": "TEST_Client Q", "phone": "3000000000"}).json()
        d = make_project(ua, [new_module(ua, "base", 0, 800)], client_id=cl["id"])
        pid = d["project"]["id"]
        q = ua.post(f"{API}/projects/{pid}/quotes").json()
        assert q["status"] == "draft" and q["revision"] == 1 and q["number"].startswith("COT-")
        r = ua.put(f"{API}/quotes/{q['id']}", json={"title": "TEST_Title"})
        assert r.status_code == 200 and r.json()["title"] == "TEST_Title"
        chk = ua.get(f"{API}/quotes/{q['id']}/price-check").json()
        if chk["incomplete"]:  # catálogo inicial con precios 0: sin confirmar no se exporta ni se comparte
            assert ua.get(f"{API}/quotes/{q['id']}/pdf").status_code == 409
            assert ua.post(f"{API}/quotes/{q['id']}/share").status_code == 409
        confirm_prices(ua, q["id"])
        pdf = ua.get(f"{API}/quotes/{q['id']}/pdf")
        assert pdf.status_code == 200 and pdf.headers["content-type"].startswith("application/pdf") and pdf.content[:4] == b"%PDF"
        sh = ua.post(f"{API}/quotes/{q['id']}/share").json()
        assert sh["status"] == "shared" and sh["portal_token"]
        assert ua.put(f"{API}/quotes/{q['id']}", json={"title": "x"}).status_code == 409
        assert ua.post(f"{API}/quotes/{q['id']}/mark-sent", json={"channel": "whatsapp"}).json()["status"] == "sent"
        tok = sh["portal_token"]
        pr = requests.get(f"{API}/portal/{tok}")
        assert pr.status_code == 200
        txt = pr.text
        for bad in ("internal_cost", "profit", '"lines"', '"parts"'):
            assert bad not in txt, bad
        assert pr.json()["totals"]["total"] >= 0 and pr.json()["status"] == "viewed"
        assert requests.get(f"{API}/portal/{tok}/pdf").status_code == 200
        assert requests.post(f"{API}/portal/{tok}/respond", json={"action": "approve", "name": ""}).status_code == 400
        assert requests.post(f"{API}/portal/{tok}/respond", json={"action": "approve", "name": "TEST Cliente"}).json()["status"] == "approved"
        assert requests.post(f"{API}/portal/{tok}/respond", json={"action": "approve", "name": "TEST Cliente"}).status_code == 409
        qa = ua.get(f"{API}/quotes/{q['id']}").json()
        assert qa["status"] == "approved" and qa["response"]["name"] == "TEST Cliente"
        mo = ua.post(f"{API}/projects/{pid}/manufacturing", json={"quote_id": q["id"]})
        assert mo.status_code == 200, mo.text
        assert mo.json()["quote_number"] == q["number"]
        r2 = ua.post(f"{API}/quotes/{q['id']}/revise").json()
        assert r2["revision"] == 2 and r2["number"] == q["number"] and r2["status"] == "draft"
        old = ua.get(f"{API}/quotes/{q['id']}").json()
        assert old["status"] == "approved" and old["revision"] == 1
        assert requests.get(f"{API}/portal/{tok}").status_code == 404
        # activities logged on client
        acts = ua.get(f"{API}/clients/{cl['id']}").json()["activities"]
        assert any("aprob" in a["text"] for a in acts)

    def test_mo_requires_fabricable(self, ua):
        d = make_project(ua, [new_module(ua, "base", 0, 800)], confirmed=False)
        pid = d["project"]["id"]
        q = ua.post(f"{API}/projects/{pid}/quotes").json()
        confirm_prices(ua, q["id"])
        tok = ua.post(f"{API}/quotes/{q['id']}/share").json()["portal_token"]
        requests.post(f"{API}/portal/{tok}/respond", json={"action": "approve", "name": "TEST"})
        r = ua.post(f"{API}/projects/{pid}/manufacturing", json={"quote_id": q["id"]})
        assert r.status_code == 400

    def test_revoke(self, ua):
        d = make_project(ua, [new_module(ua, "base", 0, 800)])
        q = ua.post(f"{API}/projects/{d['project']['id']}/quotes").json()
        confirm_prices(ua, q["id"])
        tok = ua.post(f"{API}/quotes/{q['id']}/share").json()["portal_token"]
        ua.post(f"{API}/quotes/{q['id']}/revoke")
        assert requests.get(f"{API}/portal/{tok}").status_code == 404


# ---------- Works ----------
class TestWorks:
    def test_search_duplicate_archive(self, ua):
        d = make_project(ua, [new_module(ua, "base", 0, 600)])
        pid = d["project"]["id"]
        dup = ua.post(f"{API}/projects/{pid}/duplicate").json()
        assert dup["name"].endswith("(copia)") and dup["id"] != pid
        ua.put(f"{API}/projects/{dup['id']}", json={"status": "archivado"})
        lst = ua.get(f"{API}/projects", params={"q": "copia"}).json()
        assert all(p["id"] != dup["id"] for p in lst)
        arch = ua.get(f"{API}/projects", params={"status": "archivado"}).json()
        assert any(p["id"] == dup["id"] for p in arch)


# ---------- CRM ----------
class TestCRM:
    def test_client_crud_tasks_payments(self, ua):
        c = ua.post(f"{API}/clients", json={"name": "TEST_CRM Cliente", "phone": "3001112233"}).json()
        assert ua.post(f"{API}/clients", json={"name": ""}).status_code == 400
        assert any(x["id"] == c["id"] for x in ua.get(f"{API}/clients", params={"q": "TEST_CRM"}).json())
        stages = ua.get(f"{API}/auth/me").json()["company"]["pipeline_stages"]
        ua.put(f"{API}/clients/{c['id']}", json={"stage": stages[1]})
        ua.post(f"{API}/clients/{c['id']}/activities", json={"kind": "note", "text": "TEST nota"})
        t = ua.post(f"{API}/tasks", json={"client_id": c["id"], "title": "TEST tarea", "due_at": "2026-02-01"}).json()
        ua.post(f"{API}/clients/{c['id']}/payments", json={"amount": 100000, "kind": "anticipo"})
        det = ua.get(f"{API}/clients/{c['id']}").json()
        assert det["stage"] == stages[1]
        assert len(det["tasks"]) == 1 and det["tasks"][0]["id"] == t["id"]
        assert det["payments"][0]["amount"] == 100000
        kinds = {a["kind"] for a in det["activities"]}
        assert {"created", "stage", "note", "payment"} <= kinds
        assert ua.put(f"{API}/tasks/{t['id']}", json={"done": True}).status_code == 200


# ---------- Isolation & admin ----------
class TestIsolation:
    def test_cross_tenant(self, ua, ub):
        c = ua.post(f"{API}/clients", json={"name": "TEST_iso"}).json()
        d = make_project(ua, [new_module(ua, "base", 0, 600)])
        q = ua.post(f"{API}/projects/{d['project']['id']}/quotes").json()
        assert ub.get(f"{API}/projects/{d['project']['id']}").status_code == 404
        assert ub.get(f"{API}/clients/{c['id']}").status_code == 404
        assert ub.get(f"{API}/quotes/{q['id']}").status_code == 404
        assert ub.put(f"{API}/quotes/{q['id']}", json={"title": "hack"}).status_code == 404
        assert ub.post(f"{API}/projects", json={"client_id": c["id"]}).status_code == 400

    def test_admin(self, ua):
        assert ua.get(f"{API}/admin/stats").status_code == 403
        s = requests.Session()
        r = s.post(f"{API}/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]})
        assert r.status_code == 200 and r.json()["role"] == "admin"
        st = s.get(f"{API}/admin/stats").json()
        assert "users" in st and "ai_usage_month" in st
        plans = s.get(f"{API}/admin/plans").json()
        assert len(plans) >= 1
        p = plans[0]
        r = s.put(f"{API}/admin/plans/{p['id']}", json={"limits": p.get("limits", {})})
        assert r.status_code == 200 and r.json()["id"] == p["id"]
