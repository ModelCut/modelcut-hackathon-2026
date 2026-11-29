"""DEV-029a: seguridad de la autenticación.

- Tokens de recuperación y verificación: no se escriben en ningún log, se guardan con hash y de un solo uso.
- Recuperación de contraseña y login con Google desactivados temporalmente (sin borrar la integración ni las cuentas).
- JWT_SECRET: validación de fortaleza al arrancar. Cookies (SameSite, Secure) y guardián de origen (CSRF).
- Revocación de sesiones: logout, logout-all, cambio de contraseña, cambio de rol y desactivación.
- Tipos estrictos de tokens (objetos de MongoDB, números, listas, tamaños) y de las reclamaciones del JWT.
- Regresión: registro, login, bloqueo por intentos, refresh y /me con correo y contraseña.
Sin MongoDB ni credenciales: rutas reales de FastAPI con una base de datos en memoria (cualquier operador de MongoDB que llegue
a una consulta hace fallar la prueba). Las rutas se cargan una vez y se restaura sys.modules para no afectar a otras pruebas.
"""
import hashlib
import logging
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

STRONG = "Zq7-vN3pL9xT2mKd8RfB5wYc1HjG6uSe4AaQo0iXr_ZtWb"  # solo para las pruebas
PW = "Clave-1234-ok"


# ---------------------------------------------------------------- base de datos en memoria
class Coll:
    def __init__(self):
        self.docs = []

    @staticmethod
    def _match(doc, flt):
        for k, v in (flt or {}).items():
            if isinstance(v, dict):
                raise AssertionError(f"un operador de MongoDB llegó a la consulta: {k}={v!r}")
            if doc.get(k) != v:
                return False
        return True

    async def find_one(self, flt=None, projection=None, sort=None):
        for d in self.docs:
            if self._match(d, flt):
                return dict(d)
        return None

    async def insert_one(self, doc):
        self.docs.append(dict(doc))

    async def update_one(self, flt, upd, upsert=False):
        for d in self.docs:
            if self._match(d, flt):
                self._apply(d, upd)
                return type("R", (), {"matched_count": 1})()
        if upsert:
            d = {k: v for k, v in flt.items() if not isinstance(v, dict)}
            self._apply(d, upd, inserting=True)
            self.docs.append(d)
        return type("R", (), {"matched_count": 0})()

    @staticmethod
    def _apply(d, upd, inserting=False):
        for k, v in upd.get("$set", {}).items():
            d[k] = v
        for k, v in upd.get("$inc", {}).items():
            d[k] = d.get(k, 0) + v
        for k, v in upd.get("$addToSet", {}).items():
            d.setdefault(k, [])
            if v not in d[k]:
                d[k].append(v)
        if inserting:
            for k, v in upd.get("$setOnInsert", {}).items():
                d[k] = v

    async def delete_one(self, flt):
        for i, d in enumerate(self.docs):
            if self._match(d, flt):
                del self.docs[i]
                return

    async def delete_many(self, flt):
        self.docs[:] = [d for d in self.docs if not self._match(d, flt)]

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


def _load():
    env = {"MONGO_URL": "mongodb://127.0.0.1:1", "DB_NAME": "test", "ADMIN_EMAIL": "admin@example.com", "ADMIN_PASSWORD": "x" * 12,
           "JWT_SECRET": STRONG}
    old_env = {k: os.environ.get(k) for k in env}
    os.environ.update({k: v for k, v in env.items() if old_env[k] is None})  # solo las que faltan
    names = ["core", "core.db", "core.security", "core.csrf", "seed", "routes", "routes.auth", "routes.admin"]
    saved = {n: sys.modules.get(n) for n in names}
    for n in names:
        sys.modules.pop(n, None)
    try:
        import core.db as cdb
        cdb.db = FDB  # antes de importar security/auth/admin, que enlazan `db` al importarse
        import core.csrf as csrf
        import core.security as sec
        import routes.admin as admin
        import routes.auth as auth
        return cdb, csrf, sec, auth, admin
    finally:
        for n in names:
            sys.modules.pop(n, None)
            if saved[n] is not None:
                sys.modules[n] = saved[n]
        for k, v in old_env.items():  # el entorno queda como estaba (solo se necesitaba al importar core.db)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


CDB, CSRF, SEC, AUTH, ADMIN = _load()

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

APP = FastAPI()
APP.include_router(AUTH.router)
APP.include_router(ADMIN.router)
ORIGINS = ["http://localhost:3000"]
APP.add_middleware(CSRF.OriginGuard, allowed_origins=ORIGINS)
_HASH = SEC.hash_password(PW)


@pytest.fixture(autouse=True)
def entorno(monkeypatch):
    FDB.reset()
    monkeypatch.setenv("JWT_SECRET", STRONG)
    monkeypatch.setenv("COOKIE_SECURE", "false")  # local: las cookies viajan por http en TestClient
    monkeypatch.setenv("EMERGENT_AUTH_SESSION_URL", "https://auth.invalid/session")
    for k in ("EMAIL_DELIVERY_ENABLED", "GOOGLE_LOGIN_ENABLED", "COOKIE_SAMESITE", "REGISTRATION_ENABLED", "CSRF_TRUST_FORWARDED_HOST"):
        monkeypatch.delenv(k, raising=False)


def add_user(uid="usr_a", email="ana@example.com", role="carpenter", **extra):
    FDB.users.docs.append({"id": uid, "email": email, "name": uid, "role": role, "company_id": f"co_{uid}", "password_hash": _HASH, "email_verified": True,
                           "auth_providers": ["password"], "onboarded": True, "created_at": "2026-01-01", **extra})
    FDB.companies.docs.append({"id": f"co_{uid}", "name": uid, "country": "CO", "plan_id": "free"})
    return uid


def client(**kw):
    return TestClient(APP, **kw)


def login(c, email="ana@example.com", password=PW):
    return c.post("/api/auth/login", json={"email": email, "password": password})


def user_doc(uid):
    return next(u for u in FDB.users.docs if u["id"] == uid)


def tok(kind="access", uid="usr_a", tv=0, sid=None, **over):
    payload = {"sub": uid, "type": kind, "tv": tv, "exp": datetime.now(timezone.utc) + timedelta(minutes=5), **over}
    if sid:
        payload["sid"] = sid
    payload = {k: v for k, v in payload.items() if v is not ...}
    return jwt.encode(payload, STRONG, algorithm="HS256")


# ================================================================ 1. tokens fuera de los logs, hash y un solo uso
def test_recuperacion_desactivada_no_genera_tokens_ni_logs(caplog):
    add_user()
    c = client()
    with caplog.at_level(logging.DEBUG):
        r = c.post("/api/auth/forgot-password", json={"email": "ana@example.com"})
        r2 = c.post("/api/auth/forgot-password", json={"email": "no-existe@example.com"})
    assert r.status_code == r2.status_code == 503  # mismo resultado exista o no el correo: sin enumeración
    assert r.json()["detail"] == AUTH.RECOVERY_OFF_MSG == "La recuperación de contraseña está desactivada temporalmente. Contacta con el administrador de ModelCut para recuperar tu acceso."
    assert FDB.password_reset_tokens.docs == []
    assert not [x for x in caplog.records if "token" in x.getMessage().lower() or "restablecer" in x.getMessage()]


def test_restablecer_desactivado_no_cambia_nada():
    add_user()
    before = dict(user_doc("usr_a"))
    r = client().post("/api/auth/reset-password", json={"token": "A" * 43, "password": "Otra-clave-99"})
    assert r.status_code == 503 and r.json()["detail"] == AUTH.RECOVERY_OFF_MSG
    assert user_doc("usr_a") == before


def test_registro_no_emite_ni_registra_enlace_de_verificacion(caplog, monkeypatch):
    monkeypatch.setenv("REGISTRATION_ENABLED", "true")
    with caplog.at_level(logging.DEBUG):
        r = client().post("/api/auth/register", json={"email": "nuevo@example.com", "password": PW, "name": "Nuevo"})
    assert r.status_code == 200 and FDB.email_tokens.docs == []
    assert not [x for x in caplog.records if "verificar" in x.getMessage() or "token" in x.getMessage().lower()]
    r = client().post("/api/auth/resend-verification")  # sin sesión
    assert r.status_code == 401


def test_reenviar_verificacion_desactivado():
    add_user()
    c = client()
    assert login(c).status_code == 200
    r = c.post("/api/auth/resend-verification")
    assert r.status_code == 503 and r.json()["detail"] == AUTH.EMAIL_OFF_MSG and FDB.email_tokens.docs == []


def test_con_correo_activo_el_token_se_guarda_con_hash_no_se_registra_y_es_de_un_solo_uso(monkeypatch, caplog):
    monkeypatch.setenv("EMAIL_DELIVERY_ENABLED", "true")
    add_user()
    sent = []

    async def deliver(kind, user, token):
        sent.append((kind, token))

    monkeypatch.setattr(AUTH, "_deliver_token", deliver)
    c = client()
    with caplog.at_level(logging.DEBUG):
        r = c.post("/api/auth/forgot-password", json={"email": "ana@example.com"})
    assert r.status_code == 200 and r.json()["ok"] is True
    (kind, token), = sent
    doc, = FDB.password_reset_tokens.docs
    assert kind == "reset" and doc["token_hash"] == hashlib.sha256(token.encode()).hexdigest() and "token" not in doc
    assert token not in str(FDB.password_reset_tokens.docs) and not [x for x in caplog.records if token in x.getMessage()]
    assert c.post("/api/auth/reset-password", json={"token": token, "password": "Otra-clave-99"}).status_code == 200
    assert c.post("/api/auth/reset-password", json={"token": token, "password": "Una-mas-1234"}).status_code == 400  # un solo uso
    assert login(client(), password="Otra-clave-99").status_code == 200 and login(client()).status_code == 401


def test_token_de_recuperacion_caducado_no_sirve(monkeypatch):
    monkeypatch.setenv("EMAIL_DELIVERY_ENABLED", "true")
    add_user()
    token = "B" * 43
    FDB.password_reset_tokens.docs.append({"token_hash": AUTH.hash_token(token), "user_id": "usr_a", "used": False,
                                           "expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)})
    assert client().post("/api/auth/reset-password", json={"token": token, "password": "Otra-clave-99"}).status_code == 400
    assert login(client()).status_code == 200  # la contraseña no cambió


def test_cambiar_la_contrasena_cierra_las_sesiones_y_levanta_el_bloqueo(monkeypatch):
    monkeypatch.setenv("EMAIL_DELIVERY_ENABLED", "true")
    add_user()
    old = client()
    assert login(old).status_code == 200 and old.get("/api/auth/me").status_code == 200
    for _ in range(5):
        login(client(), password="mala")
    assert login(client()).status_code == 429
    token = "C" * 43
    FDB.password_reset_tokens.docs.append({"token_hash": AUTH.hash_token(token), "user_id": "usr_a", "used": False,
                                           "expires_at": datetime.now(timezone.utc) + timedelta(hours=1)})
    assert client().post("/api/auth/reset-password", json={"token": token, "password": "Otra-clave-99"}).status_code == 200
    r = old.get("/api/auth/me")
    assert r.status_code == 401 and r.json()["detail"] == "Sesión revocada. Inicia sesión de nuevo."
    assert old.post("/api/auth/refresh").status_code == 401
    assert login(client(), password="Otra-clave-99").status_code == 200  # sin bloqueo


def test_verificar_correo_con_hash_y_un_solo_uso():
    add_user(email_verified=False)
    token = "D" * 43
    FDB.email_tokens.docs.append({"token_hash": AUTH.hash_token(token), "user_id": "usr_a", "expires_at": datetime.now(timezone.utc) + timedelta(days=1)})
    c = client()
    assert c.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    assert user_doc("usr_a")["email_verified"] is True and FDB.email_tokens.docs == []
    assert c.post("/api/auth/verify-email", json={"token": token}).status_code == 400


# ================================================================ 2. tipos estrictos
BAD_TOKENS = [{"$ne": None}, {"$gt": ""}, 12345, True, ["a" * 30], None, "", "corto", "a" * 129, "a" * 5000, "con espacios y más " * 3,
              "<script>alert(1)</script>" + "a" * 20, "a" * 20 + "\n" + "b" * 20, "ñ" * 30, "a" * 20 + "{$ne:1}"]


@pytest.mark.parametrize("bad", BAD_TOKENS, ids=lambda v: repr(v)[:30])
def test_tokens_de_enlace_con_tipo_o_forma_invalidos_se_rechazan_antes_de_la_base_de_datos(bad, monkeypatch):
    add_user()
    FDB.email_tokens.docs.append({"token_hash": "x", "user_id": "usr_a", "expires_at": datetime.now(timezone.utc) + timedelta(days=1)})
    before = [dict(u) for u in FDB.users.docs]
    c = client()
    assert c.post("/api/auth/verify-email", json={"token": bad}).status_code == 422
    assert c.post("/api/auth/reset-password", json={"token": bad, "password": "Otra-clave-99"}).status_code == 422
    monkeypatch.setenv("EMAIL_DELIVERY_ENABLED", "true")
    assert c.post("/api/auth/reset-password", json={"token": bad, "password": "Otra-clave-99"}).status_code == 422
    assert [dict(u) for u in FDB.users.docs] == before and len(FDB.email_tokens.docs) == 1  # nada consumido ni verificado


def test_verificar_correo_sin_cuerpo_o_con_cuerpo_no_objeto():
    c = client()
    assert c.post("/api/auth/verify-email").status_code == 422
    assert c.post("/api/auth/verify-email", json=["a" * 30]).status_code == 422
    assert c.post("/api/auth/verify-email", content=b"no es json", headers={"content-type": "application/json"}).status_code == 422


@pytest.mark.parametrize("bad", [{"$ne": None}, 7, ["x"], None, "", "a" * 513])
def test_session_id_de_google_con_tipo_invalido(bad, monkeypatch):
    called = []
    monkeypatch.setattr(AUTH.httpx, "AsyncClient", lambda *a, **k: called.append(1))
    assert client().post("/api/auth/google/session", json={"session_id": bad}).status_code == 422 and not called


def test_credenciales_con_tipos_y_tamanos_invalidos():
    c = client()
    for body in ({"email": {"$ne": None}, "password": PW}, {"email": "ana@example.com", "password": {"$ne": None}}, {"email": "ana@example.com", "password": "x" * 129},
                 {"email": ["a@b.co"], "password": PW}, {"email": "ana@example.com"}):
        assert c.post("/api/auth/login", json=body).status_code == 422, body
    for body in ({"email": "n@example.com", "password": "x" * 129, "name": "N"}, {"email": "n@example.com", "password": PW, "name": "N" * 121},
                 {"email": "n@example.com", "password": PW, "name": {"a": 1}}, {"email": "n@example.com", "password": PW, "name": "N", "country": "COL"},
                 {"email": "n@example.com", "password": "corta", "name": "N"}):
        assert c.post("/api/auth/register", json=body).status_code == 422, body
    assert FDB.users.docs == []


def _expired():
    return jwt.encode({"sub": "usr_a", "type": "access", "tv": 0, "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}, STRONG, algorithm="HS256")


TOKENS_INVALIDOS = {
    "caducado": (_expired, "Sesión expirada"),
    "firma_ajena": (lambda: jwt.encode({"sub": "usr_a", "type": "access", "tv": 0, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, "otra-clave-" * 5, algorithm="HS256"), "Token inválido"),
    "sin_algoritmo": (lambda: jwt.encode({"sub": "usr_a", "type": "access", "tv": 0, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, None, algorithm="none"), "Token inválido"),
    "es_refresh": (lambda: tok("refresh"), "Token inválido"),
    "sin_exp": (lambda: tok(exp=...), "Token inválido"),
    "sub_numero": (lambda: tok(sub=5), "Token inválido"),
    "sub_vacio": (lambda: tok(sub=""), "Token inválido"),
    "sin_sub": (lambda: tok(sub=...), "Token inválido"),
    "tv_texto": (lambda: tok(tv="0"), "Token inválido"),
    "tv_booleano": (lambda: tok(tv=True), "Token inválido"),
    "tv_negativo": (lambda: tok(tv=-1), "Token inválido"),
    "tv_decimal": (lambda: tok(tv=0.5), "Token inválido"),
    "sid_numero": (lambda: jwt.encode({"sub": "usr_a", "type": "access", "tv": 0, "sid": 9, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, STRONG, algorithm="HS256"), "Token inválido"),
    "sid_objeto": (lambda: jwt.encode({"sub": "usr_a", "type": "access", "tv": 0, "sid": {"$ne": 1}, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, STRONG, algorithm="HS256"), "Token inválido"),
    "tipo_ausente": (lambda: tok(type=...), "Token inválido"),
    "gigante": (lambda: "a" * 3000, "Token inválido"),
}


@pytest.mark.parametrize("name", list(TOKENS_INVALIDOS))
def test_reclamaciones_del_jwt_estrictas(name):
    make, msg = TOKENS_INVALIDOS[name]
    add_user()
    r = client().get("/api/auth/me", headers={"Authorization": f"Bearer {make()}"})
    assert r.status_code == 401 and r.json()["detail"] == msg


def test_un_token_valido_si_pasa_y_no_hay_secretos_en_la_respuesta():
    add_user()
    r = client().get("/api/auth/me", headers={"Authorization": f"Bearer {tok(tv=0, sid='s1')}"})
    assert r.status_code == 200 and "password_hash" not in str(r.json()) and "token_version" not in str(r.json())


def test_refresh_con_un_token_de_acceso_o_sin_cookie():
    add_user()
    c = client()
    assert c.post("/api/auth/refresh").status_code == 401
    c.cookies.set("refresh_token", tok("access"))
    assert c.post("/api/auth/refresh").status_code == 401


# ================================================================ 3. Google desactivado
def test_google_desactivado_no_llama_al_servicio_ni_crea_cuentas(monkeypatch):
    called = []
    monkeypatch.setattr(AUTH.httpx, "AsyncClient", lambda *a, **k: called.append(1))
    r = client().post("/api/auth/google/session", json={"session_id": "abc123-sesion-de-google"})
    assert r.status_code == 503 and r.json()["detail"] == AUTH.GOOGLE_OFF_MSG and not called
    assert FDB.users.docs == [] and FDB.companies.docs == [] and "set-cookie" not in r.headers


def test_cuentas_solo_google_siguen_intactas_y_no_entran_con_contrasena():
    FDB.users.docs.append({"id": "usr_g", "email": "gina@example.com", "name": "Gina", "role": "carpenter", "company_id": "co_usr_g", "picture": "p.png",
                           "password_hash": None, "email_verified": True, "auth_providers": ["google"], "onboarded": True, "created_at": "2026-01-01"})
    before = dict(user_doc("usr_g"))
    for pw in ("", "x", PW):
        r = login(client(), "gina@example.com", pw or "x")
        assert r.status_code == 401 and r.json()["detail"] == "Correo o contraseña incorrectos"  # sin revelar que es cuenta de Google
    assert client().post("/api/auth/google/session", json={"session_id": "abc123-sesion-de-google"}).status_code == 503
    assert user_doc("usr_g") == before  # ni se modifica ni se elimina


def test_la_integracion_de_google_se_conserva_activable(monkeypatch):
    monkeypatch.setenv("GOOGLE_LOGIN_ENABLED", "true")
    monkeypatch.setenv("REGISTRATION_ENABLED", "true")  # crea una cuenta nueva

    class R:
        status_code = 200

        def json(self):
            return {"email": "Gina@Example.com", "name": "Gina", "picture": "p.png"}

    class C:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, headers=None):
            assert headers == {"X-Session-ID": "abc123-sesion-de-google"}
            return R()

    monkeypatch.setattr(AUTH.httpx, "AsyncClient", lambda *a, **k: C())
    c = client()
    r = c.post("/api/auth/google/session", json={"session_id": "abc123-sesion-de-google"})
    assert r.status_code == 200 and r.json()["email"] == "gina@example.com" and c.get("/api/auth/me").status_code == 200


def test_config_publica_de_accesos(monkeypatch):
    c = client()
    assert c.get("/api/auth/config").json() == {"google_login": False, "password_recovery": False, "registration": False}
    monkeypatch.setenv("GOOGLE_LOGIN_ENABLED", "true")
    monkeypatch.setenv("EMAIL_DELIVERY_ENABLED", "true")
    monkeypatch.setenv("REGISTRATION_ENABLED", "true")
    assert c.get("/api/auth/config").json() == {"google_login": True, "password_recovery": True, "registration": True}
    monkeypatch.setenv("GOOGLE_LOGIN_ENABLED", "TRUE ")
    monkeypatch.setenv("EMAIL_DELIVERY_ENABLED", "1")  # solo «true» activa
    monkeypatch.setenv("REGISTRATION_ENABLED", "1")
    assert c.get("/api/auth/config").json() == {"google_login": True, "password_recovery": False, "registration": False}


# ================================================================ 4. regresión: correo y contraseña
def test_registro_cerrado_por_defecto_y_cuentas_existentes_siguen_entrando(monkeypatch):
    """DEV-029b (R2): sin REGISTRATION_ENABLED=true no se crean cuentas (ni por formulario ni por Google)."""
    add_user()
    r = client().post("/api/auth/register", json={"email": "nuevo@example.com", "password": PW, "name": "Nuevo"})
    assert r.status_code == 403 and r.json()["detail"] == AUTH.REGISTRATION_OFF_MSG and len(FDB.users.docs) == 1 and len(FDB.companies.docs) == 1
    assert login(client()).status_code == 200  # las cuentas existentes siguen entrando
    for v in ("", "1", "yes", "TRUE_"):
        monkeypatch.setenv("REGISTRATION_ENABLED", v)
        assert client().post("/api/auth/register", json={"email": "n2@example.com", "password": PW, "name": "N"}).status_code == 403, v
    assert client().get("/api/auth/config").json()["registration"] is False


def test_google_no_crea_cuentas_con_el_registro_cerrado(monkeypatch):
    monkeypatch.setenv("GOOGLE_LOGIN_ENABLED", "true")

    class R:
        status_code = 200

        def json(self):
            return {"email": "nueva@example.com", "name": "Nueva"}

    class C:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, headers=None):
            return R()

    monkeypatch.setattr(AUTH.httpx, "AsyncClient", lambda *a, **k: C())
    r = client().post("/api/auth/google/session", json={"session_id": "abc123-sesion-de-google"})
    assert r.status_code == 403 and FDB.users.docs == [] and FDB.companies.docs == []


def test_registro_login_me_refresh_con_correo_y_contrasena(monkeypatch):
    monkeypatch.setenv("REGISTRATION_ENABLED", "true")  # Development
    c = client()
    r = c.post("/api/auth/register", json={"email": "Nuevo@Example.com", "password": PW, "name": "Nuevo", "business_name": "Taller", "country": "co"})
    assert r.status_code == 200 and r.json()["email"] == "nuevo@example.com" and r.json()["role"] == "carpenter"
    assert "password_hash" not in r.json() and "token_version" not in r.json()
    uid = r.json()["id"]
    assert user_doc(uid)["token_version"] == 0 and c.get("/api/auth/me").status_code == 200
    assert c.post("/api/auth/refresh").json() == {"ok": True}
    assert c.post("/api/auth/register", json={"email": "nuevo@example.com", "password": PW, "name": "Otro"}).json()["detail"] == "Ya existe una cuenta con este correo. Inicia sesión."
    c2 = client()
    assert login(c2, "nuevo@example.com").status_code == 200 and c2.get("/api/auth/me").json()["user"]["id"] == uid


def test_login_incorrecto_bloqueo_y_cuenta_deshabilitada():
    add_user()
    add_user("usr_d", "dis@example.com", disabled=True)
    assert login(client(), password="mala").json()["detail"] == "Correo o contraseña incorrectos"
    assert login(client(), "nadie@example.com").status_code == 401
    assert login(client(), "dis@example.com").status_code == 403
    for _ in range(4):
        login(client(), password="mala")
    assert login(client()).status_code == 429  # 5 fallos: bloqueo aunque la clave sea correcta
    assert client().get("/api/auth/me").status_code == 401


def test_logout_borra_las_cookies():
    add_user()
    c = client()
    login(c)
    r = c.post("/api/auth/logout")
    assert r.status_code == 200 and not c.cookies.get("access_token") and not c.cookies.get("refresh_token")


# ================================================================ 5. revocación de sesiones
def test_logout_revoca_solo_esa_sesion_aunque_alguien_conserve_el_token():
    add_user()
    a, b = client(), client()
    login(a)
    login(b)
    acc, ref = a.cookies.get("access_token"), a.cookies.get("refresh_token")
    assert a.post("/api/auth/logout").status_code == 200
    doc = FDB.revoked_sessions.docs
    assert len(doc) == 1 and isinstance(doc[0]["expires_at"], datetime) and doc[0]["expires_at"] > datetime.now(timezone.utc) + timedelta(days=7)
    stolen = client()
    assert stolen.get("/api/auth/me", headers={"Authorization": f"Bearer {acc}"}).json()["detail"] == "Sesión revocada. Inicia sesión de nuevo."
    stolen.cookies.set("refresh_token", ref)
    assert stolen.post("/api/auth/refresh").status_code == 401
    assert b.get("/api/auth/me").status_code == 200 and b.post("/api/auth/refresh").status_code == 200  # la otra sesión sigue


def test_logout_con_cookies_basura_o_sin_sesion_no_falla():
    c = client()
    assert c.post("/api/auth/logout").status_code == 200
    c.cookies.set("access_token", "basura")
    c.cookies.set("refresh_token", "otra-basura")
    assert c.post("/api/auth/logout").status_code == 200 and FDB.revoked_sessions.docs == []


def test_logout_all_cierra_todas_las_sesiones():
    add_user()
    a, b = client(), client()
    login(a)
    login(b)
    assert a.post("/api/auth/logout-all").status_code == 200
    assert user_doc("usr_a")["token_version"] == 1
    assert b.get("/api/auth/me").status_code == 401 and b.post("/api/auth/refresh").status_code == 401
    assert login(client()).status_code == 200  # puede volver a entrar
    assert client().post("/api/auth/logout-all").status_code == 401  # exige sesión


def test_refresh_conserva_la_sesion_y_respeta_la_revocacion():
    add_user()
    c = client()
    login(c)
    sid = jwt.decode(c.cookies.get("access_token"), STRONG, algorithms=["HS256"])["sid"]
    assert c.post("/api/auth/refresh").status_code == 200
    claims = jwt.decode(c.cookies.get("access_token"), STRONG, algorithms=["HS256"])
    assert claims["sid"] == sid and claims["tv"] == 0
    c.post("/api/auth/logout")
    c.cookies.set("refresh_token", tok("refresh", sid=sid))
    assert c.post("/api/auth/refresh").status_code == 401


def test_sesiones_anteriores_a_esta_version_siguen_valiendo_y_se_actualizan():
    add_user()  # sin token_version, como las cuentas existentes
    assert "token_version" not in user_doc("usr_a")
    c = client()
    legacy = lambda kind, delta: jwt.encode({"sub": "usr_a", "type": kind, "exp": datetime.now(timezone.utc) + delta}, STRONG, algorithm="HS256")  # noqa: E731
    # sin tv ni sid, como las de antes (cookiejar trata «testserver» como «testserver.local»)
    c.cookies.set("access_token", legacy("access", timedelta(minutes=5)), domain="testserver.local")
    c.cookies.set("refresh_token", legacy("refresh", timedelta(days=1)), domain="testserver.local")
    assert c.get("/api/auth/me").status_code == 200
    assert c.post("/api/auth/refresh").status_code == 200
    claims = jwt.decode(c.cookies.get("access_token"), STRONG, algorithms=["HS256"])
    assert claims["tv"] == 0 and claims["sid"]
    assert c.get("/api/auth/me").status_code == 200 and "token_version" not in user_doc("usr_a")  # la cuenta no se modificó


def test_admin_desactivar_o_cambiar_rol_cierra_las_sesiones():
    add_user("usr_adm", "adm@example.com", "admin")
    add_user("usr_b", "b@example.com")
    add_user("usr_c", "c@example.com")
    adm = client()
    login(adm, "adm@example.com")
    b, c = client(), client()
    login(b, "b@example.com")
    login(c, "c@example.com")
    assert adm.put("/api/admin/users/usr_b", json={"disabled": True}).status_code == 200
    assert b.get("/api/auth/me").status_code == 401 and b.post("/api/auth/refresh").status_code == 401
    assert login(client(), "b@example.com").status_code == 403
    assert adm.put("/api/admin/users/usr_c", json={"role": "carpenter"}).status_code == 200  # mismo rol: no cierra sesiones
    assert c.get("/api/auth/me").status_code == 200 and user_doc("usr_c").get("token_version", 0) == 0
    assert adm.put("/api/admin/users/usr_c", json={"role": "collaborator"}).status_code == 200
    assert c.get("/api/auth/me").status_code == 401 and user_doc("usr_c")["token_version"] == 1
    assert adm.put("/api/admin/users/usr_adm", json={"disabled": True}).status_code == 400  # sigue sin poder desactivarse
    assert adm.put("/api/admin/users/usr_nadie", json={"disabled": True}).status_code == 404
    assert adm.get("/api/auth/me").status_code == 200


def test_usuario_desactivado_con_token_vigente_no_pasa():
    add_user(disabled=True)
    assert client().get("/api/auth/me", headers={"Authorization": f"Bearer {tok()}"}).status_code == 401


def test_indices_de_sesiones_revocadas():
    idx = {m.document["name"]: m for m in CDB.INDEXES["revoked_sessions"]}
    assert set(idx) == {"sid", "ttl"} and idx["sid"].document.get("unique") is True and idx["ttl"].document["expireAfterSeconds"] == 0


# ================================================================ 6. cookies
def test_politica_de_cookies(monkeypatch):
    monkeypatch.delenv("COOKIE_SECURE")
    assert SEC.cookie_policy() == {"secure": True, "samesite": "lax"}  # producción por defecto
    monkeypatch.setenv("COOKIE_SECURE", "false")
    assert SEC.cookie_policy() == {"secure": False, "samesite": "lax"}  # local
    monkeypatch.setenv("COOKIE_SECURE", "true")
    for given, expected in (("none", "none"), ("NONE", "none"), ("strict", "strict"), ("lax", "lax"), ("", "lax"), ("basura", "lax")):
        monkeypatch.setenv("COOKIE_SAMESITE", given)
        assert SEC.cookie_policy()["samesite"] == expected
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    assert SEC.cookie_policy() == {"secure": False, "samesite": "lax"}  # none sin Secure no es válido


def _set_cookies(r):
    return {h.split("=")[0]: h for h in r.headers.get_list("set-cookie")}


def test_cookies_de_sesion_en_produccion_y_en_local(monkeypatch):
    add_user()
    local = _set_cookies(login(client()))
    for name in ("access_token", "refresh_token"):
        assert "HttpOnly" in local[name] and "samesite=lax" in local[name].lower() and "Secure" not in local[name] and "Path=/" in local[name]
    monkeypatch.setenv("COOKIE_SECURE", "true")
    prod = _set_cookies(login(client(base_url="https://testserver")))
    for name in ("access_token", "refresh_token"):
        assert "HttpOnly" in prod[name] and "Secure" in prod[name] and "samesite=lax" in prod[name].lower()
    assert "Max-Age=900" in prod["access_token"] and "Max-Age=604800" in prod["refresh_token"]
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    assert "samesite=none" in _set_cookies(login(client(base_url="https://testserver")))["access_token"].lower()


# ================================================================ 7. protección CSRF (origen)
CK = "access_token=abc; other=1"


@pytest.mark.parametrize("method,headers,expected", [
    ("GET", {"cookie": CK, "origin": "https://evil.example"}, True),  # lectura
    ("POST", {"origin": "https://evil.example"}, True),  # sin cookie de sesión: nada que proteger
    ("POST", {"cookie": CK, "origin": "http://localhost:3000"}, True),
    ("POST", {"cookie": CK, "origin": "http://localhost:3000/"}, True),
    ("POST", {"cookie": CK, "origin": "HTTP://LOCALHOST:3000"}, True),
    ("PUT", {"cookie": CK, "origin": "https://evil.example"}, False),
    ("DELETE", {"cookie": "refresh_token=abc", "origin": "https://evil.example"}, False),
    ("PATCH", {"cookie": CK, "origin": "https://localhost:3000"}, False),  # otro esquema
    ("POST", {"cookie": CK, "origin": "http://localhost:3001"}, False),  # otro puerto
    ("POST", {"cookie": CK, "origin": "http://localhost:3000.evil.example"}, False),
    ("POST", {"cookie": CK, "origin": "null"}, False),
    ("POST", {"cookie": CK, "origin": ""}, False),
    ("POST", {"cookie": CK, "origin": "https://api.modelcut.app", "host": "api.modelcut.app"}, True),  # el propio sitio
    ("POST", {"cookie": CK, "origin": "https://evil.example", "host": "api.modelcut.app"}, False),
    ("POST", {"cookie": CK, "referer": "http://localhost:3000/proyecto/1"}, True),  # sin Origin: se usa Referer
    ("POST", {"cookie": CK, "referer": "https://evil.example/x"}, False),
    ("POST", {"cookie": CK}, True),  # sin Origin ni Referer: no es un navegador (curl, pruebas)
    ("POST", {"cookie": "otra=1", "origin": "https://evil.example"}, True),  # cookie que no es de sesión
    # DEV-030: proxy del mismo origen (Tailscale Serve conserva el Host; si otro proxy lo reescribe, reenvía X-Forwarded-Host)
    ("POST", {"cookie": CK, "origin": "https://pc.tail1234.ts.net", "host": "pc.tail1234.ts.net"}, True),
    # DEV-029b (R7): X-Forwarded-Host no cuenta por defecto (ver test_x_forwarded_host_solo_si_se_activa)
    ("POST", {"cookie": CK, "origin": "https://pc.tail1234.ts.net", "host": "127.0.0.1:8001", "x-forwarded-host": "pc.tail1234.ts.net"}, False),
    ("POST", {"cookie": CK, "origin": "https://pc.tail1234.ts.net", "host": "127.0.0.1:8001", "x-forwarded-host": "pc.tail1234.ts.net, interno"}, False),
    ("POST", {"cookie": CK, "origin": "https://pc.tail1234.ts.net", "host": "127.0.0.1:8001"}, False),  # sin X-Forwarded-Host ni CORS_ORIGINS
    ("POST", {"cookie": CK, "origin": "https://evil.example", "host": "127.0.0.1:8001", "x-forwarded-host": "pc.tail1234.ts.net"}, False),
    ("POST", {"cookie": CK, "origin": "https://evil.example", "host": "pc.tail1234.ts.net", "x-forwarded-host": ""}, False),
    ("POST", {"cookie": CK, "origin": "null", "host": "pc.tail1234.ts.net", "x-forwarded-host": "pc.tail1234.ts.net"}, False),
])
def test_origen_permitido(method, headers, expected):
    assert CSRF.origin_allowed(method, headers, ORIGINS) is expected


def test_el_guardian_bloquea_peticiones_de_otro_sitio_con_la_sesion():
    add_user()
    c = client()
    login(c)
    evil = {"Origin": "https://evil.example"}
    r = c.post("/api/auth/logout-all", headers=evil)
    assert r.status_code == 403 and r.json()["detail"] == CSRF.BLOCKED_MESSAGE
    assert user_doc("usr_a").get("token_version", 0) == 0  # la acción no se ejecutó
    assert c.post("/api/auth/logout-all", headers={"Origin": "null"}).status_code == 403
    assert c.post("/api/auth/logout-all", headers={"Referer": "https://evil.example/p"}).status_code == 403
    assert c.get("/api/auth/me", headers=evil).status_code == 200  # las lecturas no cambian datos
    assert c.post("/api/auth/refresh", headers={"Origin": "http://localhost:3000"}).status_code == 200
    assert c.post("/api/auth/refresh", headers={"Origin": "http://testserver"}).status_code == 200  # mismo sitio
    assert c.post("/api/auth/logout-all", headers={"Origin": "http://localhost:3000"}).status_code == 200


def test_el_guardian_no_afecta_a_clientes_sin_cookie_ni_al_portal_publico():
    add_user()
    evil = {"Origin": "https://evil.example"}
    assert login(client()).status_code == 200  # el login no trae cookie
    assert client().post("/api/auth/login", json={"email": "ana@example.com", "password": PW}, headers=evil).status_code == 200
    bearer = client().post("/api/auth/logout-all", headers={**evil, "Authorization": f"Bearer {tok()}"})
    assert bearer.status_code == 200  # Bearer no viaja solo: no es CSRF


def test_acceso_remoto_por_tailscale_serve_mismo_origen_con_cookies_seguras(monkeypatch):
    """DEV-030: `/` y `/api` bajo https://<equipo>.<red>.ts.net. Sin CORS entre sitios: cookie Secure de ese host, Origin = Host."""
    monkeypatch.setenv("COOKIE_SECURE", "true")
    base = "https://pc.tail1234.ts.net"
    add_user()
    c = client(base_url=base)
    r = login(c)
    assert r.status_code == 200
    assert all("Secure" in h and "HttpOnly" in h and "samesite=lax" in h.lower() for h in _set_cookies(r).values())
    assert c.get("/api/auth/me").status_code == 200
    assert c.post("/api/auth/refresh", headers={"Origin": base}).status_code == 200  # el propio sitio, sin estar en CORS_ORIGINS
    assert c.post("/api/auth/logout-all", headers={"Origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/auth/logout-all", headers={"Origin": "http://localhost:3000"}).status_code == 200  # un origen de CORS_ORIGINS sigue valiendo


def test_x_forwarded_host_solo_si_se_activa(monkeypatch):
    """DEV-029b (R7): por defecto no se confía en X-Forwarded-Host (cualquier cliente puede enviarla). Solo para un proxy que
    reescriba el Host y se active expresamente con CSRF_TRUST_FORWARDED_HOST=true."""
    add_user()
    c = client(base_url="http://127.0.0.1:8001")  # Host: 127.0.0.1:8001, como si el proxy lo hubiera cambiado
    assert login(c).status_code == 200
    site = "https://pc.tail1234.ts.net"
    xfh = {"Origin": site, "X-Forwarded-Host": "pc.tail1234.ts.net"}
    assert c.post("/api/auth/refresh", headers={"Origin": site}).status_code == 403
    assert c.post("/api/auth/refresh", headers=xfh).status_code == 403  # sin activar: no cuenta
    monkeypatch.setenv("CSRF_TRUST_FORWARDED_HOST", "true")
    assert c.post("/api/auth/refresh", headers=xfh).status_code == 200
    assert c.post("/api/auth/refresh", headers={"Origin": "https://evil.example", "X-Forwarded-Host": "pc.tail1234.ts.net"}).status_code == 403
    monkeypatch.setenv("CSRF_TRUST_FORWARDED_HOST", "TRUE ")
    assert CSRF.trust_forwarded_host() is True
    monkeypatch.setenv("CSRF_TRUST_FORWARDED_HOST", "1")
    assert CSRF.trust_forwarded_host() is False


def test_el_portal_publico_y_la_api_responden_sin_cookie_desde_cualquier_host_de_la_red():
    """Un cliente que abre un enlace privado (sin sesión) no se ve afectado por el guardián de origen."""
    c = client(base_url="https://pc.tail1234.ts.net")
    assert c.get("/api/auth/config", headers={"Origin": "https://otro.ts.net"}).status_code == 200
    assert c.post("/api/auth/login", json={"email": "nadie@example.com", "password": "x"}, headers={"Origin": "https://otro.ts.net"}).status_code == 401


# ================================================================ 8. JWT_SECRET
@pytest.mark.parametrize("secret", [None, "", "   ", "changeme" + "x" * 40, "mi-secret-" + "aB3xZ9" * 8, "Password" + "q1W2e3R4" * 5, "default-" + "k9Lm2Nv8" * 5,
                                    "tu-example-" + "pQ4rS7" * 8, "a" * 64, "ab" * 40, "corto-Zq7", "Zq7-vN3pL9xT2mKd8RfB5wYc1H"])
def test_secreto_debil_detiene_el_arranque_en_produccion(secret):
    with pytest.raises(RuntimeError) as e:
        SEC.validate_jwt_secret(secret, production=True)
    assert "JWT_SECRET" in str(e.value)
    if secret and secret.strip():
        assert secret not in str(e.value)  # el mensaje nunca incluye el valor


def test_secreto_fuerte_pasa_y_el_error_nunca_incluye_el_valor():
    SEC.validate_jwt_secret(STRONG, production=True)
    SEC.validate_jwt_secret(STRONG, production=False)
    SEC.validate_jwt_secret("Zq7-vN3pL9xT2mKd8RfB5wYc1HjG6uSe", production=True)  # justo 32
    weak = "Qx8-unica-corta-91"
    with pytest.raises(RuntimeError) as e:
        SEC.validate_jwt_secret(weak, production=True)
    assert weak not in str(e.value) and "18 caracteres" in str(e.value)


def test_en_local_el_secreto_corto_avisa_pero_no_detiene(caplog):
    with caplog.at_level(logging.WARNING, logger="security"):
        SEC.validate_jwt_secret("Qx8-unica-corta-91", production=False)
    assert any("JWT_SECRET" in r.getMessage() and "Qx8-unica" not in r.getMessage() for r in caplog.records)
    for bad in (None, "", "changeme-local-1234567890-abcdefghij"):  # ausente o de ejemplo: no se permite ni en local
        with pytest.raises(RuntimeError):
            SEC.validate_jwt_secret(bad, production=False)


def test_la_validacion_toma_el_entorno(monkeypatch):
    monkeypatch.delenv("COOKIE_SECURE")  # producción
    monkeypatch.setenv("JWT_SECRET", "corto")
    with pytest.raises(RuntimeError):
        SEC.validate_jwt_secret()
    monkeypatch.setenv("JWT_SECRET", STRONG)
    SEC.validate_jwt_secret()
    monkeypatch.delenv("JWT_SECRET")
    with pytest.raises(RuntimeError):
        SEC.validate_jwt_secret()


# ================================================================ 9. cableado y código fuente
def test_servidor_valida_el_secreto_antes_de_sembrar_y_monta_el_guardian_antes_de_cors():
    src = (BACKEND / "server.py").read_text(encoding="utf-8")
    assert src.index("validate_jwt_secret()") < src.index("await seed()")
    assert src.index("app.add_middleware(OriginGuard") < src.index("app.add_middleware(\n    CORSMiddleware")  # CORS queda por fuera
    assert "allow_origins=ALLOWED_ORIGINS" in src and "allow_origins=[" not in src


def test_ningun_log_ni_codigo_de_auth_escribe_tokens():
    src = (BACKEND / "routes" / "auth.py").read_text(encoding="utf-8")
    assert "import logging" not in src and not re.search(r"\blog\.\w+\(", src) and "print(" not in src
    assert "/restablecer?token" not in src and "/verificar?token" not in src
    assert '"token": token' not in src and "body: dict" not in src  # nada guardado en claro ni cuerpos sin tipo


def test_el_ejemplo_de_entorno_documenta_los_accesos():
    ex = (BACKEND / ".env.example").read_text(encoding="utf-8")
    for k in ("EMAIL_DELIVERY_ENABLED=false", "GOOGLE_LOGIN_ENABLED=false", "COOKIE_SAMESITE=lax", "COOKIE_SECURE=false"):
        assert k in ex, k
    assert "JWT_SECRET=" in ex and re.search(r"JWT_SECRET=\s*$", ex, re.M)  # sin valor
