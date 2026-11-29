# AI endpoints (real Gemini) - minimal calls: interpret, parse-space, assistant
import os
import uuid
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"


def test_ai_endpoints():
    s = requests.Session()
    r = s.post(f"{API}/auth/register", json={"email": f"TEST_ai_{uuid.uuid4().hex[:6]}@example.com", "password": "Prueba123!", "name": "TEST AI"})
    assert r.status_code == 200
    try:
        r = s.post(f"{API}/ai/interpret", json={"text": "Cocina lineal de 3 metros con 3 bajos y 2 altos", "category": "cocinas"}, timeout=90)
        print("interpret", r.status_code, r.text[:300])
        assert r.status_code == 200 and "modules" in r.json()
        r = s.post(f"{API}/ai/parse-space", json={"text": "La pared mide 3,20 m de ancho y 2,40 de alto, hay una columna de 25 cm a 80 cm de la esquina"}, timeout=90)
        print("parse-space", r.status_code, r.text[:300])
        assert r.status_code == 200 and r.json().get("width") == 3200
        p = s.post(f"{API}/projects", json={"name": "TEST_ai"}).json()
        m = s.post(f"{API}/modules/default", json={"template": "base"}).json()
        sp = p["spaces"][0]
        sp["modules"] = [m]
        s.put(f"{API}/projects/{p['id']}", json={"spaces": [sp]})
        r = s.post(f"{API}/ai/assistant", json={"project_id": p["id"], "message": "hazlo 20 cm más ancho"}, timeout=90)
        print("assistant", r.status_code, r.text[:400])
        assert r.status_code == 200 and isinstance(r.json().get("actions"), list)
        # assistant must NOT have modified the project by itself
        pp = s.get(f"{API}/projects/{p['id']}").json()["project"]
        assert pp["spaces"][0]["modules"][0]["params"]["width"] == 600
    finally:
        s.delete(f"{API}/account")
