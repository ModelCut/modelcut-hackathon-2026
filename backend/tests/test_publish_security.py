"""DEV-029b, publicación en internet: PDF (R5), CSV (R6), límite de peticiones, cabeceras de seguridad, documentación
de la API en producción y bloqueo de entrada por correo e IP. Sin MongoDB ni credenciales."""
import csv
import io
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.ratelimit import RATE_LIMIT_MESSAGE, RULES, RateLimiter  # noqa: E402
from core.headers import SecurityHeaders  # noqa: E402
from pdf import quote_pdf  # noqa: E402

EVIL = '<img src="C:/Windows/win.ini"/> <b>sin cerrar <font color=red>&amp; </para>'


# ---------------------------------------------------------------- R5: PDF
def test_texto_de_paragraph_escapado():
    assert quote_pdf.para_text("<b>x</b> & y\nz") == "&lt;b&gt;x&lt;/b&gt; &amp; y<br/>z"
    assert quote_pdf.para_text(None) == ""
    assert quote_pdf.para_text(12) == "12"
    assert "<img" not in quote_pdf.para_text(EVIL)


def _quote():
    return {"number": "COT-0001", "revision": 1, "created_at": "2026-11-01T00:00:00", "title": EVIL, "intro": EVIL + "\nlínea 2",
            "items": [{"description": EVIL, "detail": EVIL}], "totals": {"sale_subtotal": 100, "discount": 0, "tax_pct": 19, "tax": 19, "total": 119},
            "visibility": {"item_detail": True, "drawing_2d": False}, "snapshot": {"spaces": [], "geometry": []},
            "payment_terms": EVIL, "conditions": EVIL, "included": EVIL, "excluded": EVIL, "warranty": EVIL, "delivery_estimate": EVIL,
            "payment_methods": [EVIL], "deposit_pct": 50}


@pytest.mark.parametrize("lang", ["es", "en"])
def test_pdf_con_marcado_del_usuario_no_falla_ni_lo_interpreta(lang):
    pdf = quote_pdf.build_pdf(_quote(), {"name": EVIL, "address": EVIL}, {"name": EVIL, "phone": "1", "address": EVIL},
                              {"currency": "COP", "decimals": 0, "locale": "es-CO"}, None, lang=lang)
    assert pdf.startswith(b"%PDF-") and len(pdf) > 1000
    assert b"/Subtype /Image" not in pdf and b"/Subtype/Image" not in pdf  # el <img> del usuario no incrusta ningún archivo


def test_el_pdf_ya_no_inserta_texto_sin_escapar():
    src = (BACKEND / "pdf" / "quote_pdf.py").read_text(encoding="utf-8")
    assert 'q["intro"].replace' not in src and "str(val).replace(chr(10)" not in src
    assert src.count("para_text(") >= 6


# ---------------------------------------------------------------- R6: CSV
from test_calc_profile import _load_project_routes  # noqa: E402

ROUTES, _ = _load_project_routes()


def test_celdas_csv_que_empiezan_por_formula():
    for v in ("=HYPERLINK(\"http://x\")", "+1", "-1+2", "@SUM(A1)", "\tx", "\rx"):
        assert ROUTES.csv_cell(v) == "'" + v
    for v in ("Lateral", "Melamina 18 mm", "", 600, 18.5, -3, None, True):
        assert ROUTES.csv_cell(v) == v  # textos normales y números intactos


def test_el_csv_del_despiece_no_contiene_formulas():
    parts = [{"module_name": "=cmd|' /C calc'!A0", "name": "@SUM(1+1)", "qty": 2, "length": 700, "width": 560, "cut_length": 700, "cut_width": 560,
              "thickness": 18, "material_id": "m1", "grain": "length", "edges": {"L1": 1, "L2": 0, "W1": 0, "W2": 0}, "edgeband_id": "e1", "id": "+p1"}]
    txt = ROUTES.parts_csv(parts, {"m1": {"name": "-Melamina"}}, {"e1": {"name": "=Canto"}}, "es")
    row = list(csv.reader(io.StringIO(txt), delimiter=";"))[1]
    assert all(not cell.startswith(("=", "+", "-", "@")) for cell in row), row
    assert row[2] == "2" and row[3] == "700" and row[0].startswith("'=")


# ---------------------------------------------------------------- límite de peticiones
class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _app(clock, rules=RULES):
    a = FastAPI()

    @a.post("/api/auth/login")
    async def login():
        return {"ok": True}

    @a.post("/api/auth/register")
    async def register():
        return {"ok": True}

    @a.get("/api/portal/{t}")
    async def portal(t: str):
        return {"ok": True}

    @a.post("/api/portal/{t}/respond")
    async def respond(t: str):
        return {"ok": True}

    @a.get("/api/projects")
    async def projects():
        return []

    a.add_middleware(RateLimiter, rules=rules, clock=clock)
    return a


def test_limite_de_entrada_por_ip_con_reintento(monkeypatch):
    monkeypatch.delenv("RATE_LIMIT_ENABLED", raising=False)
    clock = Clock()
    c = TestClient(_app(clock))
    codes = [c.post("/api/auth/login").status_code for _ in range(11)]
    assert codes[:10] == [200] * 10 and codes[10] == 429
    r = c.post("/api/auth/login")
    assert r.json()["detail"] == RATE_LIMIT_MESSAGE and 1 <= int(r.headers["retry-after"]) <= 301
    assert c.post("/api/auth/register").status_code == 200  # otra ruta de auth: su propio límite (30)
    assert c.get("/api/projects").status_code == 200  # rutas con sesión normales: sin límite
    clock.t += 301
    assert c.post("/api/auth/login").status_code == 200  # nueva ventana


def test_limite_por_ip_independiente():
    clock = Clock()
    limiter = RateLimiter(None, clock=clock)
    for _ in range(10):
        assert limiter.check("POST", "/api/auth/login", "1.1.1.1") is None
    assert limiter.check("POST", "/api/auth/login", "1.1.1.1") is not None
    assert limiter.check("POST", "/api/auth/login", "2.2.2.2") is None  # otra IP no se ve afectada
    assert limiter.check("GET", "/api/auth/login", "1.1.1.1") is None  # solo POST


def test_portal_publico_limitado_en_escritura_y_lectura():
    clock = Clock()
    c = TestClient(_app(clock))
    assert [c.post("/api/portal/abc/respond").status_code for _ in range(11)][-1] == 429
    assert c.get("/api/portal/abc").status_code == 200  # lectura: límite propio, más amplio
    limiter = RateLimiter(None, clock=clock)
    assert all(limiter.check("GET", "/api/portal/x", "9.9.9.9") is None for _ in range(240))
    assert limiter.check("GET", "/api/portal/x", "9.9.9.9") is not None


def test_limpieza_de_ventanas_antiguas():
    clock = Clock()
    limiter = RateLimiter(None, clock=clock)
    for i in range(50):
        limiter.check("POST", "/api/auth/login", f"10.0.0.{i}")
    assert len(limiter.hits) >= 50
    clock.t += 3600
    limiter.check("POST", "/api/auth/login", "10.0.1.1")
    assert len(limiter.hits) <= 3


def test_se_puede_desactivar_solo_expresamente(monkeypatch):
    clock = Clock()
    c = TestClient(_app(clock))
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    assert all(c.post("/api/auth/login").status_code == 200 for _ in range(15))
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "0")  # cualquier otro valor: activo
    assert [c.post("/api/auth/login").status_code for _ in range(12)][-1] == 429


# ---------------------------------------------------------------- cabeceras de seguridad
def _headers_app():
    a = FastAPI()

    @a.get("/json")
    async def j():
        return {"a": 1}

    @a.get("/archivo")
    async def f():
        return Response(b"x", media_type="image/png", headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=300"})

    @a.get("/fijo")
    async def fijo():
        return JSONResponse({"a": 1}, headers={"Cache-Control": "max-age=60"})

    a.add_middleware(SecurityHeaders)
    return TestClient(a)


def test_cabeceras_de_seguridad(monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "false")
    c = _headers_app()
    r = c.get("/json")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "same-origin" and r.headers["cache-control"] == "no-store"
    assert "strict-transport-security" not in r.headers  # local (http)
    r = c.get("/archivo")
    assert r.headers["cache-control"] == "private, max-age=300" and r.headers.get_list("x-content-type-options") == ["nosniff"]
    assert c.get("/fijo").headers["cache-control"] == "max-age=60"
    monkeypatch.setenv("COOKIE_SECURE", "true")
    assert c.get("/json").headers["strict-transport-security"].startswith("max-age=31536000")


def test_servidor_monta_limite_y_cabeceras_por_fuera_y_oculta_la_documentacion_en_produccion():
    src = (BACKEND / "server.py").read_text(encoding="utf-8")
    order = [src.index(s) for s in ("app.add_middleware(OriginGuard", "CORSMiddleware,", "app.add_middleware(BodySizeLimit)",
                                    "app.add_middleware(RateLimiter)", "app.add_middleware(SecurityHeaders)")]
    assert order == sorted(order)  # el último añadido queda por fuera: cabeceras > límite > tamaño > CORS > CSRF
    assert '{"docs_url": None, "redoc_url": None, "openapi_url": None}' in src and "not is_production()" in src


# ---------------------------------------------------------------- bloqueo de entrada por correo e IP
def test_bloqueo_de_entrada_por_correo_e_ip(monkeypatch):
    import test_auth_security as A
    A.FDB.reset()
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("JWT_SECRET", A.STRONG)
    A.add_user()
    attacker = A.client()  # misma IP «testclient» que el resto de clientes de prueba
    for _ in range(5):
        A.login(attacker, password="mala")
    assert A.login(A.client()).status_code == 429  # desde esa IP: bloqueado
    doc = A.FDB.login_attempts.docs[0]
    assert doc["identifier"] == "login:ana@example.com|testclient" and doc["email"] == "ana@example.com"
    # Desde otra IP (otro identificador) la cuenta sigue entrando: el atacante no bloquea a la víctima.
    A.FDB.login_attempts.docs[0]["identifier"] = "login:ana@example.com|203.0.113.9"
    assert A.login(A.client()).status_code == 200
    src = (BACKEND / "routes" / "auth.py").read_text(encoding="utf-8")
    assert 'ident = f"login:{email}|{ip}"' in src and 'delete_many({"email": u["email"]})' in src
