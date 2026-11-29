"""scripts/create_accounts.py: cuentas de demostración y jurados en modelcut_demo. Sin MongoDB ni credenciales: base de
datos en memoria con el índice único de correo, y la lógica real de `routes.auth._create_user`, `seed` y `core.security`.
Las contraseñas de estas pruebas se generan al vuelo y se comprueba que nunca aparecen en la salida ni en la base."""
import asyncio
import copy
import os
import secrets
import string
import sys
from pathlib import Path

import pytest
from pymongo.errors import DuplicateKeyError

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


# ---------------------------------------------------------------- base de datos en memoria
class Cursor:
    def __init__(self, docs):
        self.docs = docs

    async def to_list(self, n):
        return [dict(d) for d in self.docs[:n]]


class Coll:
    def __init__(self, name, db):
        self.name, self.db, self.docs = name, db, []

    @staticmethod
    def _match(doc, flt):
        for k, v in (flt or {}).items():
            if isinstance(v, dict):
                raise AssertionError(f"operador inesperado en la consulta: {k}={v!r}")
            if doc.get(k) != v:
                return False
        return True

    def _hook(self, op):
        fail = self.db.fail.get((self.name, op))
        if callable(fail) and not isinstance(fail, BaseException):
            fail()
        elif fail:
            raise fail

    async def find_one(self, flt=None, projection=None, sort=None):
        return next((dict(d) for d in self.docs if self._match(d, flt)), None)

    def find(self, flt=None, projection=None):
        return Cursor([d for d in self.docs if self._match(d, flt)])

    async def count_documents(self, flt):
        return sum(1 for d in self.docs if self._match(d, flt))

    async def insert_one(self, doc):
        self._hook("insert_one")
        if self.name == "users":
            for key in ("email", "id"):
                if any(d.get(key) == doc.get(key) for d in self.docs):
                    raise DuplicateKeyError(f"E11000 duplicate key error dup key: {{ {key}: \"{doc.get(key)}\" }}")
        self.docs.append(dict(doc))

    async def update_one(self, flt, upd, upsert=False):
        self._hook("update_one")
        for d in self.docs:
            if self._match(d, flt):
                d.update(upd.get("$set", {}))
                return

    async def delete_one(self, flt):
        for i, d in enumerate(self.docs):
            if self._match(d, flt):
                del self.docs[i]
                return

    async def delete_many(self, flt):
        self.docs[:] = [d for d in self.docs if not self._match(d, flt)]


class FakeDb:
    def __init__(self):
        self._c, self.fail = {}, {}

    def __getattr__(self, name):
        if name.startswith("_") or name == "fail":
            raise AttributeError(name)
        return self._c.setdefault(name, Coll(name, self))

    __getitem__ = __getattr__

    def snapshot(self):
        return {k: copy.deepcopy(v.docs) for k, v in self._c.items()}

    def reset(self):
        self._c.clear()
        self.fail.clear()


FDB = FakeDb()


def _load():
    env = {"MONGO_URL": "mongodb://127.0.0.1:1", "DB_NAME": "test", "ADMIN_EMAIL": "admin@example.com", "ADMIN_PASSWORD": "x" * 12,
           "JWT_SECRET": "Zq7-vN3pL9xT2mKd8RfB5wYc1HjG6uSe4AaQo0iXr_ZtWb"}
    old_env = {k: os.environ.get(k) for k in env}
    os.environ.update({k: v for k, v in env.items() if old_env[k] is None})
    names = ["core", "core.db", "core.security", "core.csrf", "seed", "routes", "routes.auth", "scripts", "scripts.create_accounts"]
    saved = {n: sys.modules.get(n) for n in names}
    for n in names:
        sys.modules.pop(n, None)
    try:
        import core.db as cdb
        cdb.db = FDB  # antes de importar seed y routes.auth, que enlazan `db` al importarse
        import core.security as sec
        import routes.auth as auth
        import scripts.create_accounts as ca
        return cdb, sec, auth, ca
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


CDB, SEC, AUTH, CA = _load()
ADMIN = "admin@modelcut.example"
TESTER = "tester.pruebas@example.com"


def pw():
    """Contraseña aleatoria válida, distinta en cada llamada (no es ninguna contraseña real)."""
    alphabet = string.ascii_letters + string.digits + "-_.!"
    return "Aa1-" + "".join(secrets.choice(alphabet) for _ in range(16))


@pytest.fixture(autouse=True)
def base():
    FDB.reset()
    for pid in ("free", "mid", "pro"):
        FDB.plans.docs.append({"id": pid, "name": pid, "limits": {}})
    FDB.companies.docs.append({"id": "co_admin", "name": "ModelCut", "email": "", "plan_id": "free"})
    FDB.users.docs.append({"id": "usr_admin", "email": ADMIN, "role": "admin", "company_id": "co_admin", "password_hash": SEC.hash_password(pw())})


def env(**over):
    e = {"DB_NAME": "modelcut_demo", "MONGO_URL": "mongodb://x", "ADMIN_EMAIL": ADMIN, "ACCOUNT_TESTER_EMAIL": TESTER,
         "PW_TESTER": pw(), "PW_DEMO": pw(), "PW_JURY_BHAI": pw(), "PW_JURY_KIRO": pw()}
    e.update(over)
    return {k: v for k, v in e.items() if v is not None}


def run(e, apply=False, only=None):
    lines = []
    code = asyncio.run(CA.run(FDB, e, apply=apply, only=only, create_user=AUTH._create_user, verify_password=SEC.verify_password,
                              audit=CDB.audit, out=lines.append))
    return code, "\n".join(lines)


def secrets_of(e):
    return [v for k, v in e.items() if k.startswith("PW_")]


def assert_no_password_leak(e, text):
    dump = repr(FDB.snapshot())
    for p in secrets_of(e):
        assert p not in text and p not in dump


# ---------------------------------------------------------------- validaciones puras
def test_contrasenas_no_validas_con_motivo_sin_mostrarla():
    cases = {"Corta-1aB": "menos de 12", "ñ" * 40 + "Aa1-xyz": "bytes", " Aa1-espacio-inicial": "espacios", "Aa1-salto-final\n": "espacios",
             "Aa1-con\u200binvisible": "invisibles", "aaaaaaaaaaaaaaaa": "pocos caracteres", "Aa1-jurado.kiroween-x": "nombre del correo"}
    for value, reason in cases.items():
        problems = CA.password_problems(value, "jurado.kiroween@modelcut.app")
        assert any(reason in p for p in problems), (reason, problems)
        assert all(value.strip() not in p for p in problems)
    assert CA.password_problems(None) == ["no está definida"] and CA.password_problems("") == ["no está definida"]
    assert CA.password_problems(pw(), "demo@modelcut.app") == []


def test_limite_de_bytes_de_bcrypt():
    exact = "Aa1-" + "x9" * 34  # 72 bytes
    assert len(exact.encode()) == 72 and CA.password_problems(exact) == []
    assert any("73 bytes" in p for p in CA.password_problems(exact + "z"))
    assert any("bytes" in p for p in CA.password_problems("Aa1-" + "é" * 36))  # 40 caracteres, 76 bytes


def test_correo_enmascarado_y_base_obligatoria():
    assert CA.mask_email("jurado.kiroween@modelcut.app") == "j***@modelcut.app" and CA.mask_email("x") == "***"
    assert CA.check_db_name({"DB_NAME": "modelcut_demo", "MONGO_URL": "m"}) is None
    for name in ("modelcut_testing", "modelcut", "", "MODELCUT_DEMO"):
        assert "modelcut_demo" in CA.check_db_name({"DB_NAME": name, "MONGO_URL": "m"})
    assert "MONGO_URL" in CA.check_db_name({"DB_NAME": "modelcut_demo"})


def test_main_se_detiene_con_otra_base_sin_conectarse(capsys):
    assert CA.main([], env={"DB_NAME": "modelcut_testing", "MONGO_URL": "mongodb://x"}) == CA.EXIT_CONFIG
    assert "No se ha conectado" in capsys.readouterr().out


def test_cuentas_previstas():
    accs = {a["key"]: a for a in CA.ACCOUNTS}
    assert set(accs) == {"tester", "demo", "jury_bhai", "jury_kiro"}
    assert (accs["tester"]["plan"], accs["tester"]["skip_welcome"]) == ("mid", False)
    assert (accs["demo"]["email"], accs["demo"]["plan"], accs["demo"]["skip_welcome"]) == ("demo@modelcut.app", "pro", True)
    assert (accs["jury_bhai"]["email"], accs["jury_bhai"]["plan"], accs["jury_bhai"]["skip_welcome"]) == ("jurado.buildhybridai@modelcut.app", "mid", True)
    assert (accs["jury_kiro"]["email"], accs["jury_kiro"]["plan"], accs["jury_kiro"]["skip_welcome"]) == ("jurado.kiroween@modelcut.app", "mid", True)
    assert "email" not in accs["tester"]  # su correo (dato personal) no está en el código


# ---------------------------------------------------------------- administrador principal
@pytest.mark.parametrize("change,expected", [
    (lambda: FDB.users.docs.clear(), "NO existe"),
    (lambda: FDB.users.docs[0].update(role="carpenter"), "rol no es admin"),
    (lambda: FDB.users.docs[0].update(disabled=True), "deshabilitado"),
    (lambda: FDB.users.docs[0].update(password_hash=None), "sin contraseña"),
    (lambda: FDB.companies.docs.clear(), "su empresa no"),
])
def test_sin_administrador_verificado_no_se_escribe(change, expected):
    change()
    before = FDB.snapshot()
    e = env()
    code, text = run(e, apply=True)
    assert code == CA.EXIT_ADMIN and expected.replace("sin contraseña", "no tiene contraseña") in text
    assert FDB.snapshot() == before and ADMIN not in text


def test_falta_admin_email():
    code, text = run(env(ADMIN_EMAIL=None), apply=True)
    assert code == CA.EXIT_ADMIN and "falta ADMIN_EMAIL" in text and len(FDB.users.docs) == 1


def test_administrador_verificado_se_informa_enmascarado():
    code, text = run(env())
    assert code == CA.EXIT_OK and "a***@modelcut.example: existe, rol admin, activo, con empresa" in text


# ---------------------------------------------------------------- simulación
def test_simulacion_no_escribe_nada():
    before = FDB.snapshot()
    e = env()
    code, text = run(e)
    assert code == CA.EXIT_OK and FDB.snapshot() == before
    assert text.count("SE CREARÍA") == 4 and "Nada se ha escrito" in text
    assert_no_password_leak(e, text)


def test_la_simulacion_bloquea_cualquier_escritura():
    ro = CA.ReadOnlyDb(FDB)
    for op in ("insert_one", "update_one", "delete_one", "delete_many", "replace_one", "drop"):
        with pytest.raises(CA.ReadOnlyError):
            getattr(ro.users, op)
    assert asyncio.run(ro.users.count_documents({})) == 1


def test_simulacion_detecta_contrasena_invalida_sin_mostrarla():
    e = env(PW_DEMO="corta")
    code, text = run(e)
    assert code == CA.EXIT_INVALID and "demo: la contraseña (PW_DEMO)" in text and "corta" not in text.replace("corrige", "")


# ---------------------------------------------------------------- creación
def test_crea_las_cuatro_cuentas_con_empresa_propia_plan_y_bienvenida():
    e = env()
    code, text = run(e, apply=True)
    assert code == CA.EXIT_OK and text.count("CREADA") == 4, text
    users = {u["email"]: u for u in FDB.users.docs if u["role"] != "admin"}
    assert set(users) == {TESTER, "demo@modelcut.app", "jurado.buildhybridai@modelcut.app", "jurado.kiroween@modelcut.app"}
    companies = {c["id"]: c for c in FDB.companies.docs}
    cids = [u["company_id"] for u in users.values()]
    assert len(set(cids)) == 4 and "co_admin" not in cids  # empresas independientes
    expected = {TESTER: ("mid", False), "demo@modelcut.app": ("pro", True), "jurado.buildhybridai@modelcut.app": ("mid", True),
                "jurado.kiroween@modelcut.app": ("mid", True)}
    keys = {TESTER: "PW_TESTER", "demo@modelcut.app": "PW_DEMO", "jurado.buildhybridai@modelcut.app": "PW_JURY_BHAI",
            "jurado.kiroween@modelcut.app": "PW_JURY_KIRO"}
    for email, u in users.items():
        c = companies[u["company_id"]]
        assert (c["plan_id"], u["onboarded"]) == expected[email]
        assert u["role"] == "carpenter" and u["email_verified"] is True and u["auth_providers"] == ["password"] and u["token_version"] == 0
        assert c["email"] == email and c["country"] == "CO" and "prefs" in c and "commercial" in c  # misma forma que el registro
        assert SEC.verify_password(e[keys[email]], u["password_hash"]) and u["password_hash"] != e[keys[email]]
    assert len(FDB.audit_log.docs) == 4 and all(a["user_id"] == CA.ACTOR for a in FDB.audit_log.docs)
    for coll in ("clients", "projects", "quotes"):
        assert FDB[coll].docs == []  # sin datos de ejemplo
    assert_no_password_leak(e, text)
    assert TESTER not in text and "demo@modelcut.app" not in text


def test_es_idempotente_y_no_toca_cuentas_existentes():
    e = env()
    assert run(e, apply=True)[0] == CA.EXIT_OK
    before = FDB.snapshot()
    e2 = env()  # contraseñas distintas: no deben aplicarse a cuentas que ya existen
    code, text = run(e2, apply=True)
    assert code == CA.EXIT_OK and text.count("EXISTE") == 4 and "CREADA" not in text
    assert FDB.snapshot() == before


def test_cuenta_existente_no_necesita_contrasena_y_no_se_modifica():
    FDB.users.docs.append({"id": "usr_demo", "email": "demo@modelcut.app", "role": "carpenter", "company_id": "co_x", "password_hash": "h", "onboarded": False})
    code, text = run(env(PW_DEMO=None), apply=True)
    assert code == CA.EXIT_OK and "EXISTE demo" in text and text.count("CREADA") == 3
    demo = [u for u in FDB.users.docs if u["email"] == "demo@modelcut.app"]
    assert len(demo) == 1 and demo[0]["password_hash"] == "h" and demo[0]["onboarded"] is False


def test_validacion_todo_o_nada():
    before = FDB.snapshot()
    code, text = run(env(PW_JURY_KIRO="Aa1-" + "é" * 40), apply=True)
    assert code == CA.EXIT_INVALID and "bytes" in text and FDB.snapshot() == before


def test_falta_el_correo_de_tester():
    code, text = run(env(ACCOUNT_TESTER_EMAIL=None), apply=True)
    assert code == CA.EXIT_INVALID and "ACCOUNT_TESTER_EMAIL" in text and len(FDB.users.docs) == 1
    code, text = run(env(ACCOUNT_TESTER_EMAIL="no-es-correo"), apply=True)
    assert code == CA.EXIT_INVALID and len(FDB.users.docs) == 1


def test_only_procesa_solo_las_indicadas():
    code, text = run(env(ACCOUNT_TESTER_EMAIL=None, PW_TESTER=None), apply=True, only=["demo", "jury_bhai"])
    assert code == CA.EXIT_OK and text.count("CREADA") == 2 and len(FDB.users.docs) == 3
    code, text = run(env(), only=["jurado"])
    assert code == CA.EXIT_INVALID and "desconocidas" in text


def test_plan_inexistente_detiene_todo():
    FDB.plans.docs[:] = [p for p in FDB.plans.docs if p["id"] != "pro"]
    before = FDB.snapshot()
    code, text = run(env(), apply=True)
    assert code == CA.EXIT_CONFIG and "pro" in text and FDB.snapshot() == before


# ---------------------------------------------------------------- fallos: sin empresas huérfanas
def _only_admin_left():
    return [u["id"] for u in FDB.users.docs] == ["usr_admin"] and [c["id"] for c in FDB.companies.docs] == ["co_admin"]


def test_fallo_al_insertar_el_usuario_borra_la_empresa():
    FDB.fail[("users", "insert_one")] = DuplicateKeyError("E11000 dup key: { email: \"tester.pruebas@example.com\" }")
    e = env()
    code, text = run(e, apply=True)
    assert code == CA.EXIT_FAILED and "se revirtió" in text and "DuplicateKeyError" in text
    assert _only_admin_left() and TESTER not in text  # el mensaje de MongoDB (con el correo) no se muestra
    assert_no_password_leak(e, text)


def test_fallo_despues_de_crear_el_usuario_lo_revierte_todo():
    FDB.fail[("companies", "update_one")] = RuntimeError("red caída")
    code, text = run(env(), apply=True)
    assert code == CA.EXIT_FAILED and _only_admin_left() and FDB.audit_log.docs == []


def test_fallo_en_la_segunda_cuenta_conserva_la_primera_y_no_sigue():
    calls = {"n": 0}
    real = Coll.insert_one

    async def flaky(self, doc):
        if self.name == "users":
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("fallo simulado")
        return await real(self, doc)

    Coll.insert_one = flaky
    try:
        code, text = run(env(), apply=True)
    finally:
        Coll.insert_one = real
    assert code == CA.EXIT_FAILED and "1 cuenta(s) creada(s) antes del fallo" in text
    emails = sorted(u["email"] for u in FDB.users.docs)
    assert emails == sorted([ADMIN, TESTER])
    assert len(FDB.companies.docs) == 2  # admin + Tester; la empresa del intento fallido se borró


def test_la_reversion_no_borra_la_empresa_de_otro_proceso_simultaneo():
    """Otro proceso crea a la vez una empresa con el mismo correo (aún sin usuario) justo antes de que falle nuestro intento."""
    def otro_proceso_y_fallo():
        FDB.companies.docs.append({"id": "co_otro", "email": TESTER, "name": "Taller de pruebas (ficticio)"})
        raise DuplicateKeyError("E11000 dup key")
    FDB.fail[("users", "insert_one")] = otro_proceso_y_fallo
    code, text = run(env(), apply=True, only=["tester"])
    assert code == CA.EXIT_FAILED and "se revirtió" in text
    ids = [c["id"] for c in FDB.companies.docs]
    assert ids == ["co_admin", "co_otro"]  # la nuestra (nombre provisional único) se borró; la del otro proceso, no


def test_la_reversion_tras_crear_el_usuario_borra_solo_por_id():
    FDB.companies.docs.append({"id": "co_ajena", "email": "demo@modelcut.app", "name": "Carpintería Demo (ficticia)"})
    FDB.fail[("companies", "update_one")] = RuntimeError("red caída")
    code, text = run(env(), apply=True, only=["demo"])
    assert code == CA.EXIT_FAILED
    assert [c["id"] for c in FDB.companies.docs] == ["co_admin", "co_ajena"] and [u["id"] for u in FDB.users.docs] == ["usr_admin"]


def test_el_nombre_provisional_no_queda_en_la_empresa():
    assert run(env(), apply=True)[0] == CA.EXIT_OK
    names = sorted(c["name"] for c in FDB.companies.docs)
    assert names == sorted(["ModelCut", "Taller de pruebas (ficticio)", "Carpintería Demo (ficticia)", "Jurado #BuildHybridAI (demo)", "Jurado Kiroween (demo)"])
    m1, m2 = CA.attempt_marker("X"), CA.attempt_marker("X")
    assert m1 != m2 and m1.startswith("X [script:create_accounts:")


def test_empresa_huerfana_previa_se_avisa_y_no_se_borra():
    FDB.companies.docs.append({"id": "co_old", "email": "demo@modelcut.app", "name": "x"})
    code, text = run(env(), apply=True)
    assert code == CA.EXIT_OK and "AVISO demo" in text and "co_old" in text
    assert any(c["id"] == "co_old" for c in FDB.companies.docs)


def test_contrasena_guardada_no_verificable_revierte():
    e = env()
    lines = []
    code = asyncio.run(CA.run(FDB, e, apply=True, only=["demo"], create_user=AUTH._create_user, verify_password=lambda p, h: False,
                              audit=CDB.audit, out=lines.append))
    assert code == CA.EXIT_FAILED and _only_admin_left()


# ---------------------------------------------------------------- imagen
def test_el_script_entra_en_la_imagen():
    df = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY scripts/ scripts/" in df
    assert "!scripts/" in (BACKEND / ".dockerignore").read_text(encoding="utf-8")
    gi = (BACKEND / ".gcloudignore").read_text(encoding="utf-8")
    assert "!scripts/" in gi and "!scripts/**" in gi


# ---------------------------------------------------------------- conexión: espera, reintentos y diagnóstico
from pymongo import errors as PE  # noqa: E402

SECRET_URI = "mongodb+srv://usuario-secreto:clave-secreta-123@cluster0.abcde.mongodb.net/?retryWrites=true"
HOST = "cluster0-shard-00-01.example.mongodb.net"


@pytest.mark.parametrize("exc,layer", [
    (PE.ConfigurationError("The DNS query name does not exist: _mongodb._tcp.cluster0.abcde.mongodb.net."), "DNS"),
    (PE.ServerSelectionTimeoutError(f"{HOST}:27017: [Errno -2] Name or service not known, Timeout: 30s"), "DNS"),
    (PE.ServerSelectionTimeoutError(f"{HOST}:27017: timed out (configured timeouts: connectTimeoutMS: 20000.0ms), Timeout: 30s"), "TCP"),
    (PE.ServerSelectionTimeoutError(f"{HOST}:27017: [Errno 111] Connection refused, Timeout: 30s"), "TCP"),
    (PE.ServerSelectionTimeoutError(f"SSL handshake failed: {HOST}:27017: [SSL: CERTIFICATE_VERIFY_FAILED], Timeout: 30s"), "TLS"),
    (PE.OperationFailure("bad auth : Authentication failed.", code=8000), "autenticación"),
    (PE.OperationFailure("Authentication failed.", code=18), "autenticación"),
    (PE.ServerSelectionTimeoutError("No replica set members match selector \"Primary()\", Timeout: 30s"), "selección de servidor"),
    (TimeoutError(), "selección de servidor (sin respuesta en 30 s)"),
    (ValueError("x"), "otro (ValueError)"),
])
def test_clasifica_la_capa_del_fallo(exc, layer):
    assert CA.classify_error(exc) == layer


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    async def sleep(self, s):
        self.t += s


def _wait(ping, clock, probe=None, **kw):
    lines = []
    ok, layer = asyncio.run(CA.wait_for_mongo(ping, probe=probe, out=lines.append, clock=clock, sleep=clock.sleep, **kw))
    return ok, layer, "\n".join(lines)


def test_reintenta_hasta_conectar():
    clock, calls = FakeClock(), {"n": 0}

    async def ping():
        calls["n"] += 1
        clock.t += 30
        if calls["n"] < 3:
            raise PE.ServerSelectionTimeoutError(f"{HOST}:27017: timed out, Timeout: 30s")
        return {"ok": 1}

    probes = []
    ok, layer, text = _wait(ping, clock, probe=lambda: probes.append(1) or ["SRV/URI: correcto"])
    assert ok and layer is None and calls["n"] == 3 and "correcta en el intento 3" in text
    assert len(probes) == 1  # el diagnóstico por capas una sola vez, no en cada intento
    assert HOST not in text


def test_no_supera_los_180_segundos():
    clock, calls = FakeClock(), {"n": 0}

    async def ping():
        calls["n"] += 1
        clock.t += 10  # cada intento tarda 10 s (el reloj simulado no conoce el tope de wait_for)
        raise PE.ServerSelectionTimeoutError(f"{HOST}:27017: timed out, Timeout: 30s")

    probes = []
    ok, layer, text = _wait(ping, clock, probe=lambda: probes.append(1) or ["servidor 1 de 3: DNS correcto; TCP falla (tiempo agotado)"])
    assert not ok and layer == "TCP" and clock.t <= 180
    assert 3 <= calls["n"] <= 8 and len(probes) == 2  # tras el primer fallo y al final
    assert "Última capa: TCP" in text and "No se ha leído ni escrito nada" in text and HOST not in text


def test_error_de_autenticacion_no_se_reintenta():
    clock, calls = FakeClock(), {"n": 0}

    async def ping():
        calls["n"] += 1
        raise PE.OperationFailure("bad auth : Authentication failed.", code=8000)

    ok, layer, text = _wait(ping, clock)
    assert not ok and layer == "autenticación" and calls["n"] == 1 and clock.t == 0


def test_intento_sin_respuesta_se_corta_a_tiempo():
    async def ping():
        await asyncio.sleep(10)

    ok, layer = asyncio.run(_slow(ping))
    assert not ok and layer.startswith("selección de servidor")


async def _slow(ping):
    lines = []
    return await CA.wait_for_mongo(ping, out=lines.append, max_seconds=0.3, attempt_seconds=0.1, backoff=(0.05,))


def _probe(nodes, use_tls=True, resolve_fail=(), connect_fail=(), tls_fail=()):
    CA_nodes = CA.mongo_nodes
    CA.mongo_nodes = lambda uri: (nodes, use_tls)

    def resolve(h, p):
        if h in resolve_fail:
            raise OSError("[Errno -2] Name or service not known " + h)

    class Sock:
        def close(self):
            pass

    def connect(h, p, t):
        if h in connect_fail:
            raise TimeoutError("timed out " + h)
        return Sock()

    def handshake(s, h, t):
        if h in tls_fail:
            raise OSError("CERTIFICATE_VERIFY_FAILED " + h)
    try:
        return CA.probe_layers(SECRET_URI, resolve=resolve, connect=connect, handshake=handshake)
    finally:
        CA.mongo_nodes = CA_nodes


def test_diagnostico_por_capas_sin_nombres_ni_credenciales():
    nodes = [("a.mongodb.net", 27017), ("b.mongodb.net", 27017), ("c.mongodb.net", 27017)]
    lines = _probe(nodes, resolve_fail={"a.mongodb.net"}, connect_fail={"b.mongodb.net"}, tls_fail={"c.mongodb.net"})
    text = "\n".join(lines)
    assert lines[0] == "SRV/URI: correcto, 3 servidor(es), TLS sí"
    assert "servidor 1 de 3: DNS falla (OSError)" in text
    assert "servidor 2 de 3: DNS correcto; TCP falla (tiempo agotado)" in text
    assert "servidor 3 de 3: DNS correcto; TCP correcto; TLS falla (OSError)" in text
    for secret in ("mongodb.net", "usuario-secreto", "clave-secreta-123", "cluster0"):
        assert secret not in text
    ok = _probe([("a.mongodb.net", 27017)])
    assert ok[1] == "servidor 1 de 1: DNS correcto; TCP correcto; TLS correcto"


def test_diagnostico_si_falla_el_srv():
    real = CA.mongo_nodes

    def boom(uri):
        raise PE.ConfigurationError("The DNS query name does not exist: _mongodb._tcp.cluster0.abcde.mongodb.net.")
    CA.mongo_nodes = boom
    try:
        lines = CA.probe_layers(SECRET_URI)
    finally:
        CA.mongo_nodes = real
    assert lines == ["SRV/URI: fallo de DNS (ConfigurationError)"]


def test_uri_estandar_sin_srv_se_analiza_sin_red():
    nodes, use_tls = CA.mongo_nodes("mongodb://u:p@h1.example.com:27017,h2.example.com:27018/?tls=true")
    assert nodes == [("h1.example.com", 27017), ("h2.example.com", 27018)] and use_tls is True
    assert CA.mongo_nodes("mongodb://127.0.0.1:27017")[1] is False


def test_sin_conexion_no_lee_ni_escribe():
    before = FDB.snapshot()
    seen = []

    async def connect(out):
        out("Sin conexión con MongoDB tras 4 intento(s)")
        return False, "TCP"

    class Spy(FakeDb):
        def __getattr__(self, name):
            seen.append(name)
            return super().__getattr__(name)

    lines = []
    code = asyncio.run(CA.run(Spy(), env(), apply=True, create_user=AUTH._create_user, verify_password=SEC.verify_password,
                              audit=CDB.audit, out=lines.append, connect=connect))
    assert code == CA.EXIT_CONNECT and seen == [] and FDB.snapshot() == before
    assert "CREAR" not in "\n".join(lines)


def test_con_conexion_sigue_el_flujo_normal():
    async def connect(out):
        return True, None

    lines = []
    code = asyncio.run(CA.run(FDB, env(), create_user=AUTH._create_user, verify_password=SEC.verify_password, audit=CDB.audit,
                              out=lines.append, connect=connect))
    assert code == CA.EXIT_OK and "\n".join(lines).count("SE CREARÍA") == 4


def test_diagnostico_real_contra_un_puerto_local_cerrado():
    """Funciones reales de DNS y TCP, solo contra 127.0.0.1 (puerto 9, sin servicio): falla en TCP, rápido y sin red externa."""
    lines = CA.probe_layers("mongodb://127.0.0.1:9", timeout=2)
    assert lines[0] == "SRV/URI: correcto, 1 servidor(es), TLS no"
    assert lines[1].startswith("servidor 1 de 1: DNS correcto; TCP falla (")
