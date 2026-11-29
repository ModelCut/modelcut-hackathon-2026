# Hybrid AI (Firebase AI Logic) backend support: /api/ai/hybrid-log + admin metrics
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
ADMIN = {"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]}


@pytest.fixture(scope="module")
def carpenter():
    s = requests.Session()
    email = f"TEST_hyb_{uuid.uuid4().hex[:6]}@example.com"
    r = s.post(f"{BASE_URL}/api/auth/register", json={"email": email, "password": "Prueba123!", "name": "TEST Hyb", "business_name": "TEST_Hyb Co", "country": "CO"})
    assert r.status_code in (200, 201), r.text
    yield s
    s.delete(f"{BASE_URL}/api/account")


@pytest.fixture(scope="module")
def admin():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json=ADMIN)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return s


# hybrid-log requires auth
def test_hybrid_log_unauth():
    r = requests.post(f"{BASE_URL}/api/ai/hybrid-log", json={"task": "interpret", "source": "firebase_error", "ok": False})
    assert r.status_code in (401, 403)


# hybrid-log stores record visible in admin metrics
def test_hybrid_log_stored_and_in_admin(carpenter, admin):
    r = carpenter.post(f"{BASE_URL}/api/ai/hybrid-log", json={"task": "interpret", "source": "firebase_error", "ok": False, "model": "gemini-3.5-flash-lite", "error": "TEST_err appcheck 403"})
    assert r.status_code == 200 and r.json() == {"ok": True}
    st = admin.get(f"{BASE_URL}/api/admin/stats")
    assert st.status_code == 200
    d = st.json()
    rows = [x for x in d["ai_usage_month"] if x["task"] == "hybrid:interpret"]
    assert rows, d["ai_usage_month"]
    errs = [e for e in d["ai_errors"] if e.get("error") == "TEST_err appcheck 403"]
    assert errs and errs[0]["provider"] == "firebase:firebase_error" and errs[0]["ok"] is False
    assert "_id" not in errs[0]


# invalid task/source rejected; error text truncated server-side
def test_hybrid_log_validation(carpenter, admin):
    r = carpenter.post(f"{BASE_URL}/api/ai/hybrid-log", json={"task": "x" * 100, "source": "y" * 100, "ok": True})
    assert r.status_code == 400
    r = carpenter.post(f"{BASE_URL}/api/ai/hybrid-log", json={"task": "space", "source": "firebase_error", "ok": True, "error": "TEST_trunc" + "z" * 500})
    assert r.status_code == 200
    errs = admin.get(f"{BASE_URL}/api/admin/stats").json()["ai_errors"]
    mine = [e for e in errs if (e.get("error") or "").startswith("TEST_trunc")]
    assert mine and len(mine[0]["error"]) == 300 and mine[0]["ok"] is False
