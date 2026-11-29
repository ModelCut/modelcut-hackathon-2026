"""DEV-029b: archivos (R1), aislamiento de clientes (R3) y límites de almacenamiento y tamaño (R2).

Sin MongoDB ni credenciales: rutas reales de FastAPI con una base de datos en memoria. Las rutas se cargan una vez y se
restaura sys.modules para no afectar a otras pruebas.
"""
import base64
import io
import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from core import files as F  # noqa: E402
from core.limits import BodySizeLimit, TOO_LARGE_MESSAGE  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 64
GIF = b"GIF89a" + b"\x00" * 64
PDF = b"%PDF-1.7\n" + b"\x00" * 64
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(document.cookie)"><script>alert(1)</script></svg>'
HTML = b"<!doctype html><html><script>alert(1)</script></html>"


# ---------------------------------------------------------------- core/files.py (puro)
@pytest.mark.parametrize("data,mime", [(PNG, "image/png"), (JPG, "image/jpeg"), (WEBP, "image/webp"), (GIF, "image/gif"), (PDF, "application/pdf")])
def test_tipo_por_los_bytes(data, mime):
    assert F.sniff(data) == mime


@pytest.mark.parametrize("data", [SVG, HTML, b"", b"abc", b"\x89PNG", b"GIF8", None, "texto", b"RIFF\x00\x00\x00\x00WAVEfmt " + b"\x00" * 10,
                                  b"  <svg>" + b"x" * 20, b"MZ\x90\x00" + b"\x00" * 20])
def test_formatos_no_permitidos(data):
    assert F.sniff(data) is None


def test_servir_imagen_en_linea_y_el_resto_como_descarga_con_cabeceras_seguras():
    for data, inline in ((PNG, True), (JPG, True), (PDF, False), (SVG, False), (HTML, False), (b"x" * 30, False)):
        mime, h = F.serve_headers(data, "foto.svg")
        assert h["X-Content-Type-Options"] == "nosniff" and "sandbox" in h["Content-Security-Policy"] and "default-src 'none'" in h["Content-Security-Policy"]
        assert h["Content-Disposition"].startswith("inline" if inline else "attachment"), data[:10]
        assert mime != "image/svg+xml" and "html" not in mime
    assert F.serve_headers(SVG)[0] == "application/octet-stream"  # un SVG antiguo ya guardado no se interpreta
    assert F.serve_headers(PDF)[0] == "application/pdf"


@pytest.mark.parametrize("name,mime,expected", [("foto.svg", "image/png", "foto.png"), ('a"b;c\r\n.png', "image/png", "a_b_c__.png"), ("../../etc/passwd", "image/jpeg", "passwd.jpg"),
                                                 ("C:\\x\\logo.PNG", "image/png", "logo.png"), (None, "application/pdf", "archivo.pdf"), ("", None, "archivo.bin"),
                                                 ("x" * 200 + ".gif", "image/gif", "x" * 80 + ".gif")])
def test_nombre_de_archivo_seguro(name, mime, expected):
    assert F.safe_filename(name, mime) == expected


# ---------------------------------------------------------------- base de datos en memoria y rutas reales
class Coll:
    def __init__(self):
        self.docs = []

    @staticmethod
    def _match(doc, flt):
        for k, v in (flt or {}).items():
            if isinstance(v, dict):  # solo los operadores que usan las rutas probadas; cualquier otro hace fallar la prueba
                if set(v) == {"$in"}:
                    if doc.get(k) not in v["$in"]:
                        return False
                    continue
                if set(v) == {"$ne"}:
                    if doc.get(k) == v["$ne"]:
                        return False
                    continue
                raise AssertionError(f"operador no esperado en la consulta: {k}={v!r}")
            if doc.get(k) != v:
                return False
        return True

    async def find_one(self, flt=None, projection=None, sort=None):
        for d in self.docs:
            if self._match(d, flt):
                return dict(d)
        return None

    def find(self, flt=None, projection=None):
        docs = [dict(d) for d in self.docs if self._match(d, flt)]

        class Cur:
            def sort(self, *a, **k):
                return self

            async def to_list(self, n):
                return docs[:n]
        return Cur()

    def aggregate(self, pipe):
        m = pipe[0]["$match"]
        total = sum(d.get("size", 0) for d in self.docs if self._match(d, m))
        rows = [{"_id": None, "total": total}] if any(self._match(d, m) for d in self.docs) else []

        class Cur:
            async def to_list(self, n):
                return rows
        return Cur()

    async def insert_one(self, doc):
        self.docs.append(dict(doc))

    async def update_one(self, flt, upd, upsert=False):
        for d in self.docs:
            if self._match(d, flt):
                d.update(upd.get("$set", {}))
                return type("R", (), {"matched_count": 1})()
        return type("R", (), {"matched_count": 0})()

    async def count_documents(self, flt):
        return sum(1 for d in self.docs if self._match(d, flt))


class FakeDb:
    def __init__(self):
        self._c = {}

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self._c.setdefault(name, Coll())

    __getitem__ = __getattr__

    def reset(self):
        self._c.clear()


FDB = FakeDb()
STRONG = "Zq7-vN3pL9xT2mKd8RfB5wYc1HjG6uSe4AaQo0iXr_ZtWb"


def _load():
    env = {"MONGO_URL": "mongodb://127.0.0.1:1", "DB_NAME": "test", "ADMIN_EMAIL": "admin@example.com", "ADMIN_PASSWORD": "x" * 12, "JWT_SECRET": STRONG}
    old_env = {k: os.environ.get(k) for k in env}
    os.environ.update({k: v for k, v in env.items() if old_env[k] is None})
    names = ["core", "core.db", "core.security", "core.csrf", "core.files", "seed", "routes", "routes.core_routes", "routes.projects", "routes.quotes", "routes.crm"]
    saved = {n: sys.modules.get(n) for n in names}
    for n in names:
        sys.modules.pop(n, None)
    try:
        import core.db as cdb
        cdb.db = FDB
        import core.security as sec
        import routes.core_routes as core_routes
        import routes.projects as projects
        import routes.quotes as quotes
        return sec, core_routes, projects, quotes
    finally:
        for n in names:
            sys.modules.pop(n, None)
            if saved[n] is not None:
                sys.modules[n] = saved[n]
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


SEC, CORE, PROJ, QUOTES = _load()

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

APP = FastAPI()
APP.include_router(CORE.router)
APP.include_router(PROJ.router)
APP.include_router(QUOTES.router)


@pytest.fixture(autouse=True)
def entorno(monkeypatch):
    FDB.reset()
    monkeypatch.setenv("JWT_SECRET", STRONG)
    monkeypatch.setenv("COOKIE_SECURE", "false")
    for co, plan in (("co_a", "free"), ("co_b", "free")):
        FDB.companies.docs.append({"id": co, "name": co, "country": "CO", "plan_id": plan, "prefs": {}, "commercial": {}})
        FDB.users.docs.append({"id": f"u_{co}", "email": f"{co}@example.com", "name": co, "role": "carpenter", "company_id": co})
    FDB.plans.docs.append({"id": "free", "name": "Gratuito", "limits": {"storage_mb": 1}})


def as_user(co="co_a"):
    tok = SEC.create_token(f"u_{co}", "access", 0, "sid1")
    return TestClient(APP, headers={"Authorization": f"Bearer {tok}"})


def upload(c, data, name="foto.png", ctype="image/png"):
    return c.post("/api/files", files={"file": (name, io.BytesIO(data), ctype)})


# ---------------------------------------------------------------- R1: subida y descarga
@pytest.mark.parametrize("data,ctype", [(SVG, "image/svg+xml"), (SVG, "image/png"), (HTML, "image/jpeg"), (HTML, "text/html"), (b"x" * 50, "application/pdf")])
def test_subida_rechaza_svg_html_y_tipos_falsos(data, ctype):
    r = upload(as_user(), data, "x.png", ctype)
    assert r.status_code == 400 and FDB.files.docs == []


def test_subida_guarda_el_tipo_real_y_un_nombre_seguro():
    r = upload(as_user(), PNG, '../../x".svg', "image/svg+xml")  # el navegador miente: los bytes son PNG
    name = r.json()["name"]
    assert r.status_code == 200 and r.json()["mime"] == "image/png" and name.endswith(".png") and not set('/\\"') & set(name) and ".svg" not in name
    doc, = FDB.files.docs
    assert doc["mime"] == "image/png" and doc["size"] == len(PNG) and doc["company_id"] == "co_a"


def test_archivo_demasiado_grande():
    r = upload(as_user(), PNG + b"\x00" * (F.MAX_UPLOAD_BYTES), "a.png")
    assert r.status_code == 413 and FDB.files.docs == []


def test_descarga_sin_confiar_en_el_tipo_guardado_y_sin_cruzar_empresas():
    FDB.files.docs.append({"id": "f_svg", "company_id": "co_a", "name": "logo.svg", "mime": "image/svg+xml", "data": base64.b64encode(SVG).decode(), "size": len(SVG)})
    FDB.files.docs.append({"id": "f_png", "company_id": "co_a", "name": "a.png", "mime": "image/png", "data": base64.b64encode(PNG).decode(), "size": len(PNG)})
    c = as_user()
    r = c.get("/api/files/f_svg")  # archivo antiguo con SVG: se descarga como binario, nunca se interpreta
    assert r.status_code == 200 and r.headers["content-type"] == "application/octet-stream" and r.headers["content-disposition"].startswith("attachment")
    assert r.headers["x-content-type-options"] == "nosniff" and "sandbox" in r.headers["content-security-policy"]
    r = c.get("/api/files/f_png")
    assert r.headers["content-type"] == "image/png" and r.headers["content-disposition"].startswith("inline")
    assert as_user("co_b").get("/api/files/f_png").status_code == 404


def test_logo_publico_del_portal_solo_si_es_imagen():
    FDB.quotes.docs.append({"id": "q1", "company_id": "co_a", "portal_token": "t" * 32, "status": "shared", "created_at": "2026-01-01", "number": "C1", "revision": 1,
                            "items": [], "totals": {}, "snapshot": {"spaces": [], "geometry": []}, "history": []})
    FDB.files.docs.append({"id": "f_svg", "company_id": "co_a", "name": "logo.svg", "mime": "image/svg+xml", "data": base64.b64encode(SVG).decode(), "size": 1})
    FDB.companies.docs[0]["logo_file_id"] = "f_svg"
    anon = TestClient(APP)
    assert anon.get(f"/api/portal/{'t' * 32}/logo").status_code == 404  # un SVG no se sirve por el enlace público
    FDB.files.docs.append({"id": "f_png", "company_id": "co_a", "name": "logo.png", "mime": "image/svg+xml", "data": base64.b64encode(PNG).decode(), "size": 1})
    FDB.companies.docs[0]["logo_file_id"] = "f_png"
    r = anon.get(f"/api/portal/{'t' * 32}/logo")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.headers["x-content-type-options"] == "nosniff"


def test_el_logo_de_empresa_debe_ser_una_imagen_propia():
    FDB.files.docs.append({"id": "f_pdf", "company_id": "co_a", "name": "a.pdf", "mime": "application/pdf", "data": base64.b64encode(PDF).decode(), "size": 1})
    FDB.files.docs.append({"id": "f_b", "company_id": "co_b", "name": "b.png", "mime": "image/png", "data": base64.b64encode(PNG).decode(), "size": 1})
    c = as_user()
    for fid in ("f_pdf", "f_b", "no-existe", {"$ne": None}):
        assert c.put("/api/company", json={"logo_file_id": fid}).status_code == 400, fid


# ---------------------------------------------------------------- R2: cuota de almacenamiento
def test_cuota_de_almacenamiento_por_empresa():
    FDB.files.docs.append({"id": "f_big", "company_id": "co_a", "data": "", "size": 1024 * 1024 - 10})  # casi 1 MB del plan
    r = upload(as_user(), PNG, "a.png")
    assert r.status_code == 413 and "almacenamiento" in r.json()["detail"]
    assert upload(as_user("co_b"), PNG, "b.png").status_code == 200  # la otra empresa no se ve afectada
    FDB.plans.docs[0]["limits"]["storage_mb"] = None  # sin límite en el plan
    assert upload(as_user(), PNG, "a.png").status_code == 200


# ---------------------------------------------------------------- R2: tamaño del cuerpo
def _limited_app(limit):
    a = FastAPI()

    @a.post("/echo")
    async def echo(body: dict):
        return {"n": len(str(body))}

    a.add_middleware(BodySizeLimit, limit=limit)
    return TestClient(a)


def test_tope_de_tamano_del_cuerpo():
    c = _limited_app(200)
    assert c.post("/echo", json={"a": "x" * 50}).status_code == 200
    r = c.post("/echo", json={"a": "x" * 500})
    assert r.status_code == 413 and r.json()["detail"] == TOO_LARGE_MESSAGE
    r = c.post("/echo", content=iter([b'{"a": "', b"x" * 300, b'"}']), headers={"content-type": "application/json"})  # por partes, sin Content-Length
    assert r.status_code == 413
    assert c.post("/echo", content=iter([b'{"a": ', b'"ok"}']), headers={"content-type": "application/json"}).status_code == 200  # por partes, dentro del tope
    assert c.get("/echo").status_code == 405  # las lecturas no pasan por el tope


def test_tope_por_defecto_y_configurable(monkeypatch):
    from core import limits
    assert limits.max_body_bytes() == 6 * 1024 * 1024
    monkeypatch.setenv("MAX_BODY_BYTES", "1000")
    assert limits.max_body_bytes() == 1000
    for bad in ("x", "-5", "0"):
        monkeypatch.setenv("MAX_BODY_BYTES", bad)
        assert limits.max_body_bytes() == 6 * 1024 * 1024


# ---------------------------------------------------------------- R3: clientes de otra empresa
def test_no_se_puede_asignar_un_cliente_de_otra_empresa():
    FDB.projects.docs.append({"id": "p1", "company_id": "co_a", "name": "P", "version": 1, "spaces": []})
    FDB.clients.docs.append({"id": "cli_b", "company_id": "co_b", "name": "Cliente ajeno", "phone": "300", "address": "Calle"})
    c = as_user()
    for cid in ("cli_b", "no-existe", 123, {"$ne": None}, ["cli_b"]):
        r = c.put("/api/projects/p1", json={"client_id": cid})
        assert r.status_code == 400 and r.json()["detail"] == "Cliente no válido", cid
    assert FDB.projects.docs[0].get("client_id") is None and FDB.projects.docs[0]["version"] == 1


def test_lista_de_proyectos_no_muestra_clientes_ajenos():
    FDB.projects.docs.append({"id": "p1", "company_id": "co_a", "name": "P", "status": "borrador", "client_id": "cli_b", "spaces": []})  # dato antiguo
    FDB.clients.docs.append({"id": "cli_b", "company_id": "co_b", "name": "Cliente ajeno"})
    r = as_user().get("/api/projects")
    assert r.status_code == 200 and r.json()[0]["client_name"] is None


def test_pdf_y_portal_filtran_el_cliente_por_empresa():
    src = (BACKEND / "routes" / "quotes.py").read_text(encoding="utf-8")
    assert src.count('db.clients.find_one({"id": q.get("client_id"), "company_id": q["company_id"]})') == 2
    assert 'db.clients.find_one({"id": q.get("client_id")})' not in src
    proj = (BACKEND / "routes" / "projects.py").read_text(encoding="utf-8")
    assert '"company_id": user["company_id"]}, {"_id": 0, "id": 1, "name": 1}' in proj


def test_el_servidor_aplica_el_tope_de_tamano():
    src = (BACKEND / "server.py").read_text(encoding="utf-8")
    assert "app.add_middleware(BodySizeLimit)" in src
    assert src.index("app.add_middleware(BodySizeLimit)") > src.index("CORSMiddleware,")  # el último añadido queda por fuera de todo
