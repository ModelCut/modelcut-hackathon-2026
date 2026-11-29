"""Creación de las cuentas de demostración y de jurados en producción (`modelcut_demo`), sin abrir el registro público.

Uso (dentro de la imagen del backend, como Cloud Run Job; ver docs/despliegue-cloud-run.md, apartado 7):
    python -m scripts.create_accounts            # SIMULACIÓN (predeterminado): solo lee, no escribe nada
    python -m scripts.create_accounts --apply    # crea las cuentas que faltan
    python -m scripts.create_accounts --only demo,jury_bhai [--apply]

- Reutiliza la lógica existente: `routes.auth._create_user` (empresa propia + usuario, hash de `core.security`) y las
  preferencias por defecto de `seed.py`. Cada cuenta es `carpenter` con su propia empresa; sin datos de ejemplo.
- Solo trabaja sobre la base `modelcut_demo` (DB_NAME); con cualquier otra se detiene sin conectarse.
- Comprueba antes que el administrador principal (ADMIN_EMAIL) existe, es `admin`, no está deshabilitado y tiene empresa.
  Si no, no escribe nada. El administrador no se crea aquí (lo crea `seed.py` al arrancar el servicio).
- Sin duplicados: si el correo ya existe, la cuenta no se toca (ni contraseña, ni plan, ni empresa).
- Todo o nada en la validación: si falta un dato o una contraseña no es válida, no se crea ninguna cuenta.
- Sin empresas huérfanas: si falla cualquier paso de una cuenta, se borran el usuario y la empresa creados en ese intento,
  identificados por su id o por el nombre provisional único del intento (nunca solo por correo).
- Antes de leer o escribir nada, espera a MongoDB con reintentos (máximo 180 s en total; sin reintentar un error de
  autenticación) y, si falla, diagnostica por capas (SRV/DNS, TCP, TLS) sin mostrar servidores, IP ni credenciales.
- No ejecutar dos instancias a la vez (ver docs/despliegue-cloud-run.md, 7.4): el índice único de correo impide duplicar
  usuarios y la reversión no toca lo de otro proceso, pero la segunda instancia fallaría con DuplicateKeyError.
- Las contraseñas llegan solo por variables de entorno desde Secret Manager (PW_*). Nunca se imprimen ni se guardan en
  claro; los correos se muestran enmascarados y los errores solo con su tipo (los de MongoDB pueden incluir el correo).

Códigos de salida: 0 correcto; 2 configuración (base, planes, variables); 3 administrador principal no verificado;
4 datos de las cuentas no válidos; 5 fallo al crear (con reversión); 6 sin conexión con MongoDB tras esperar hasta 180 s
(antes de leer o escribir nada; el registro indica la capa: DNS, TCP, TLS, autenticación o selección de servidor).
"""
import argparse
import asyncio
import os
import secrets
import sys
import unicodedata

EXPECTED_DB = "modelcut_demo"
ACTOR = "script:create_accounts"
MIN_PASSWORD_CHARS = 12
BCRYPT_MAX_BYTES = 72  # bcrypt solo usa los primeros 72 bytes: una contraseña más larga se aceptaría con otro final

# Datos no confidenciales. El correo de Tester (dato personal) llega por variable de entorno, no está en el código.
ACCOUNTS = (
    {"key": "tester", "email_env": "ACCOUNT_TESTER_EMAIL", "name": "Tester", "company": "Taller de pruebas (ficticio)",
     "plan": "mid", "skip_welcome": False, "password_env": "PW_TESTER"},
    {"key": "demo", "email": "demo@modelcut.app", "name": "Demo ModelCut", "company": "Carpintería Demo (ficticia)",
     "plan": "pro", "skip_welcome": True, "password_env": "PW_DEMO"},
    {"key": "jury_bhai", "email": "jurado.buildhybridai@modelcut.app", "name": "Jurado #BuildHybridAI",
     "company": "Jurado #BuildHybridAI (demo)", "plan": "mid", "skip_welcome": True, "password_env": "PW_JURY_BHAI"},
    {"key": "jury_kiro", "email": "jurado.kiroween@modelcut.app", "name": "Jurado Kiroween",
     "company": "Jurado Kiroween (demo)", "plan": "mid", "skip_welcome": True, "password_env": "PW_JURY_KIRO"},
)

EXIT_OK, EXIT_CONFIG, EXIT_ADMIN, EXIT_INVALID, EXIT_FAILED, EXIT_CONNECT = 0, 2, 3, 4, 5, 6


class CreationError(Exception):
    pass


# ---------------------------------------------------------------- validaciones puras (sin base de datos)
def mask_email(email) -> str:
    email = str(email or "")
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    return f"{local[:1]}***@{domain}"


def valid_email(email) -> bool:
    """Mismo validador que la API (pydantic EmailStr)."""
    from pydantic import EmailStr, TypeAdapter, ValidationError
    try:
        TypeAdapter(EmailStr).validate_python(email)
        return True
    except ValidationError:
        return False


def password_problems(password, email="") -> list:
    """Motivos por los que la contraseña no es aceptable (lista vacía = válida). Nunca incluye la contraseña."""
    if not isinstance(password, str) or password == "":
        return ["no está definida"]
    problems = []
    if len(password) < MIN_PASSWORD_CHARS:
        problems.append(f"tiene menos de {MIN_PASSWORD_CHARS} caracteres")
    size = len(password.encode("utf-8"))
    if size > BCRYPT_MAX_BYTES:
        problems.append(f"ocupa {size} bytes en UTF-8; bcrypt solo admite {BCRYPT_MAX_BYTES}")
    if password != password.strip():
        problems.append("empieza o termina con espacios o saltos de línea (revisa cómo se guardó en Secret Manager)")
    if any(unicodedata.category(ch) in ("Cc", "Cf") for ch in password.strip()):
        problems.append("contiene caracteres de control o invisibles")
    if len(set(password)) < 6:
        problems.append("tiene muy pocos caracteres distintos")
    local = str(email or "").split("@", 1)[0].lower()
    if len(local) >= 4 and local in password.lower():
        problems.append("contiene el nombre del correo")
    return problems


def check_db_name(env) -> str | None:
    """Problema con DB_NAME o None. Se comprueba antes de importar core.db (que se conecta a esa base)."""
    name = (env.get("DB_NAME") or "").strip()
    if name != EXPECTED_DB:
        return f"DB_NAME debe ser {EXPECTED_DB}; este script no trabaja con ninguna otra base"
    if not (env.get("MONGO_URL") or "").strip():
        return "falta MONGO_URL"
    return None


def resolve_accounts(env, only=None):
    """(cuentas con su correo resuelto, problemas). `only`: claves a procesar (None = todas)."""
    keys = [a["key"] for a in ACCOUNTS]
    problems = []
    wanted = keys if not only else [k.strip() for k in only if k.strip()]
    unknown = [k for k in wanted if k not in keys]
    if unknown:
        problems.append(f"cuentas desconocidas en --only: {', '.join(unknown)} (válidas: {', '.join(keys)})")
    out = []
    for a in ACCOUNTS:
        if a["key"] not in wanted:
            continue
        email = a.get("email") or (env.get(a.get("email_env", "")) or "").strip()
        email = email.lower()
        if not email:
            problems.append(f"{a['key']}: falta el correo ({a['email_env']})")
        elif not valid_email(email):
            problems.append(f"{a['key']}: el correo {mask_email(email)} no es válido")
        out.append({**a, "email": email})
    emails = [a["email"] for a in out if a["email"]]
    if len(set(emails)) != len(emails):
        problems.append("hay correos repetidos entre las cuentas")
    return out, problems


# ---------------------------------------------------------------- acceso de solo lectura para la simulación
class ReadOnlyError(RuntimeError):
    pass


class _ReadOnlyColl:
    READS = ("find_one", "find", "count_documents")

    def __init__(self, coll):
        self._coll = coll

    def __getattr__(self, name):
        if name in self.READS:
            return getattr(self._coll, name)
        raise ReadOnlyError(f"simulación: operación de escritura bloqueada ({name})")


class ReadOnlyDb:
    def __init__(self, db):
        self._db = db

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return _ReadOnlyColl(self._db[name])

    __getitem__ = __getattr__


# ---------------------------------------------------------------- comprobaciones en la base (solo lectura)
async def check_admin(db, admin_email):
    """(ok, texto) sobre el administrador principal. Nunca asume que existe."""
    email = (admin_email or "").strip().lower()
    admins = await db.users.count_documents({"role": "admin"})
    if not email:
        return False, f"falta ADMIN_EMAIL para identificar al administrador principal (administradores en la base: {admins})"
    u = await db.users.find_one({"email": email}, {"_id": 0, "id": 1, "role": 1, "disabled": 1, "company_id": 1, "password_hash": 1})
    if not u:
        return False, f"el administrador principal {mask_email(email)} NO existe en {EXPECTED_DB} (administradores en la base: {admins})"
    if u.get("role") != "admin":
        return False, f"{mask_email(email)} existe pero su rol no es admin"
    if u.get("disabled"):
        return False, f"{mask_email(email)} existe pero está deshabilitado"
    if not u.get("password_hash"):
        return False, f"{mask_email(email)} existe pero no tiene contraseña"
    if not await db.companies.find_one({"id": u.get("company_id")}, {"_id": 0, "id": 1}):
        return False, f"{mask_email(email)} existe pero su empresa no"
    return True, f"administrador principal {mask_email(email)}: existe, rol admin, activo, con empresa (administradores en la base: {admins})"


async def missing_plans(db, accounts):
    return sorted({a["plan"] for a in accounts if not await db.plans.find_one({"id": a["plan"]}, {"_id": 0, "id": 1})})


async def orphan_companies(db, email):
    comps = await db.companies.find({"email": email}, {"_id": 0, "id": 1}).to_list(100)
    return [c["id"] for c in comps if not await db.users.find_one({"company_id": c["id"]}, {"_id": 0, "id": 1})]


# ---------------------------------------------------------------- creación con reversión
def attempt_marker(company_name: str) -> str:
    """Nombre provisional y único de la empresa durante el intento. Identifica sin ambigüedad la empresa que crea ESTE
    intento aunque otro proceso cree a la vez una empresa con el mismo correo; al terminar se sustituye por el nombre real."""
    return f"{company_name} [{ACTOR}:{secrets.token_hex(12)}]"


async def _rollback(db, email, marker, user):
    """Borra solo lo creado por este intento:
    - el usuario, por el `id` que devolvió `_create_user` (si llegó a crearse);
    - su empresa, por el `company_id` de ese usuario; o, si el usuario no llegó a crearse, la empresa con este correo y el
      nombre provisional único del intento (`marker`). Nunca por correo solamente, y nunca una empresa que use otro usuario."""
    left = []
    try:
        if user and user.get("id"):
            await db.users.delete_one({"id": user["id"]})
            ids = [user.get("company_id")]
        else:
            ids = [c["id"] for c in await db.companies.find({"email": email, "name": marker}, {"_id": 0, "id": 1}).to_list(10)]
        for cid in ids:
            if cid and not await db.users.find_one({"company_id": cid}, {"_id": 0, "id": 1}):
                await db.companies.delete_one({"id": cid})
    except Exception as e:  # noqa: BLE001
        left.append(f"reversión incompleta ({type(e).__name__}): revisar a mano las empresas con el correo {mask_email(email)} "
                    f"y nombre que termine en [{ACTOR}:…]")
    return left


async def create_one(db, acc, password, create_user, verify_password, audit):
    email = acc["email"]
    marker = attempt_marker(acc["company"])
    user = None
    try:
        user = await create_user(email, acc["name"], "carpenter", marker, "CO", password)
        await db.users.update_one({"id": user["id"]}, {"$set": {"email_verified": True, "onboarded": bool(acc["skip_welcome"])}})
        await db.companies.update_one({"id": user["company_id"]}, {"$set": {"plan_id": acc["plan"], "name": acc["company"]}})
        stored = await db.users.find_one({"id": user["id"]}, {"_id": 0, "password_hash": 1})
        if not stored or not verify_password(password, stored.get("password_hash") or ""):
            raise CreationError("la contraseña guardada no se pudo verificar")
        await audit(user["company_id"], ACTOR, "account.created_by_script", user["id"],
                    {"plan_id": acc["plan"], "onboarded": bool(acc["skip_welcome"]), "role": "carpenter"})
        return user
    except Exception as e:  # noqa: BLE001
        left = await _rollback(db, email, marker, user)
        raise CreationError(f"{acc['key']}: falló la creación ({type(e).__name__}); se revirtió" + ("; " + "; ".join(left) if left else "")) from None


# ---------------------------------------------------------------- conexión: espera con reintentos y diagnóstico por capas
# Nada de esto escribe ni imprime la URI, el usuario, la contraseña, los nombres de los servidores ni sus IP: solo la capa
# que falla y el número de servidor ("servidor 2 de 3").
CONNECT_MAX_SECONDS = 180
ATTEMPT_MAX_SECONDS = 30   # coincide con serverSelectionTimeoutMS por defecto del cliente de la aplicación
BACKOFF_SECONDS = (5, 10, 15, 20)
PROBE_TIMEOUT = 5
DNS, TCP, TLS, AUTH, SELECTION = "DNS", "TCP", "TLS", "autenticación", "selección de servidor"


def classify_error(exc) -> str:
    """Capa del fallo de conexión a MongoDB a partir del tipo y del texto del error (el texto nunca se muestra)."""
    from pymongo import errors as pe
    if isinstance(exc, pe.OperationFailure):
        code = getattr(exc, "code", None)
        return AUTH if code in (18, 8000) or "auth" in str(exc).lower() else f"{SELECTION} (operación rechazada, código {code})"
    if isinstance(exc, pe.ConfigurationError):
        return DNS
    text = str(exc).lower()
    if any(k in text for k in ("authentication failed", "bad auth", "auth failed")):
        return AUTH
    if any(k in text for k in ("ssl", "tls", "certificate", "handshake")):
        return TLS
    if any(k in text for k in ("name or service not known", "nodename nor servname", "getaddrinfo", "temporary failure in name resolution",
                               "dns", "no address associated")):
        return DNS
    # «timed out» (no «timeout»: todo ServerSelectionTimeoutError incluye «Timeout: 30s» aunque la causa sea otra)
    if any(k in text for k in ("timed out", "connection refused", "errno 111", "no route to host", "network is unreachable",
                               "connection reset", "connection closed")):
        return TCP
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return f"{SELECTION} (sin respuesta en {ATTEMPT_MAX_SECONDS} s)"
    if isinstance(exc, (pe.ServerSelectionTimeoutError, pe.AutoReconnect, pe.NetworkTimeout, pe.ConnectionFailure)):
        return SELECTION
    return f"otro ({type(exc).__name__})"


def mongo_nodes(uri):
    """(nodos [(host, puerto)], usa_tls) a partir de la URI; resuelve el SRV si es mongodb+srv. Los datos no salen de aquí."""
    from pymongo.uri_parser import parse_uri
    parsed = parse_uri(uri)
    opts = parsed.get("options") or {}
    srv = uri.strip().lower().startswith("mongodb+srv://")
    use_tls = bool(opts.get("tls", opts.get("ssl", srv)))
    return list(parsed.get("nodelist") or []), use_tls


def _tcp_connect(host, port, timeout):
    import socket
    return socket.create_connection((host, port), timeout=timeout)


def _tls_handshake(sock, host, timeout):
    import ssl
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = ssl.create_default_context()
    sock.settimeout(timeout)
    with ctx.wrap_socket(sock, server_hostname=host):
        return True


def _resolve(host, port):
    import socket
    return socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)


def probe_layers(uri, resolve=_resolve, connect=_tcp_connect, handshake=_tls_handshake, timeout=PROBE_TIMEOUT):
    """Comprueba por capas cada servidor (DNS → TCP → TLS). Devuelve líneas legibles sin nombres, IP ni credenciales."""
    try:
        nodes, use_tls = mongo_nodes(uri)
    except Exception as e:  # noqa: BLE001
        return [f"SRV/URI: fallo de {classify_error(e) if classify_error(e) == DNS else 'configuración'} ({type(e).__name__})"]
    lines = [f"SRV/URI: correcto, {len(nodes)} servidor(es), TLS {'sí' if use_tls else 'no'}"]
    for i, (host, port) in enumerate(nodes, 1):
        tag = f"servidor {i} de {len(nodes)}"
        try:
            resolve(host, port)
        except Exception as e:  # noqa: BLE001
            lines.append(f"{tag}: DNS falla ({type(e).__name__})")
            continue
        try:
            sock = connect(host, port, timeout)
        except Exception as e:  # noqa: BLE001
            kind = "tiempo agotado" if isinstance(e, TimeoutError) or "timed out" in str(e).lower() else type(e).__name__
            lines.append(f"{tag}: DNS correcto; TCP falla ({kind})")
            continue
        if not use_tls:
            sock.close()
            lines.append(f"{tag}: DNS correcto; TCP correcto")
            continue
        try:
            handshake(sock, host, timeout)
            lines.append(f"{tag}: DNS correcto; TCP correcto; TLS correcto")
        except Exception as e:  # noqa: BLE001
            lines.append(f"{tag}: DNS correcto; TCP correcto; TLS falla ({type(e).__name__})")
        finally:
            try:
                sock.close()
            except Exception:  # noqa: BLE001
                pass
    return lines


async def wait_for_mongo(ping, probe=None, out=print, max_seconds=CONNECT_MAX_SECONDS, attempt_seconds=ATTEMPT_MAX_SECONDS,
                         backoff=BACKOFF_SECONDS, clock=None, sleep=asyncio.sleep):
    """Reintenta `ping()` hasta `max_seconds` en total. Devuelve (ok, capa del último fallo). Sin escrituras.
    - Error de autenticación: se detiene enseguida (esperar no lo arregla).
    - El diagnóstico por capas (`probe`, bloqueante) se ejecuta una sola vez, tras el primer fallo, y otra al final si sigue fallando."""
    import time as _time
    clock = clock or _time.monotonic
    start = clock()
    attempt, last, probed = 0, None, False
    while True:
        attempt += 1
        remaining = max_seconds - (clock() - start)
        if remaining <= 0:
            break
        try:
            await asyncio.wait_for(ping(), timeout=min(attempt_seconds, remaining))
            out(f"Conexión con MongoDB: correcta en el intento {attempt} ({clock() - start:.0f} s).")
            return True, None
        except Exception as e:  # noqa: BLE001
            last = classify_error(e)
            out(f"Conexión con MongoDB: intento {attempt} falla en la capa {last} ({type(e).__name__}).")
            if last == AUTH:
                out("Error de autenticación: no se reintenta (revisar usuario y contraseña de MONGO_URL en Secret Manager).")
                return False, last
            if probe and not probed:
                probed = True
                for line in await asyncio.to_thread(probe):
                    out("  diagnóstico: " + line)
        wait = backoff[min(attempt - 1, len(backoff) - 1)]
        remaining = max_seconds - (clock() - start)
        if remaining <= wait:
            break
        await sleep(wait)
    if probe and probed:
        for line in await asyncio.to_thread(probe):
            out("  diagnóstico final: " + line)
    out(f"Sin conexión con MongoDB tras {attempt} intento(s) y {clock() - start:.0f} s (máximo {max_seconds} s). Última capa: {last}. "
        f"No se ha leído ni escrito nada.")
    return False, last


# ---------------------------------------------------------------- proceso completo
async def run(db, env, apply=False, only=None, create_user=None, verify_password=None, audit=None, out=print, connect=None):
    mode = "APLICAR (escribe)" if apply else "SIMULACIÓN (sin escrituras)"
    out(f"create_accounts: modo {mode}; base {EXPECTED_DB}")
    if connect is not None:  # antes de cualquier lectura o escritura
        ok, _ = await connect(out)
        if not ok:
            return EXIT_CONNECT
    rdb = ReadOnlyDb(db)  # todas las comprobaciones previas pasan por aquí: no pueden escribir

    accounts, problems = resolve_accounts(env, only)
    ok_admin, admin_text = await check_admin(rdb, env.get("ADMIN_EMAIL"))
    out(("OK  " if ok_admin else "ERROR ") + admin_text)
    if not ok_admin:
        out("No se escribe nada: primero hay que resolver el administrador principal.")
        return EXIT_ADMIN
    missing = await missing_plans(rdb, accounts)
    if missing:
        out(f"ERROR planes inexistentes en la base: {', '.join(missing)}. No se escribe nada.")
        return EXIT_CONFIG

    to_create = []
    for a in accounts:
        if not a["email"]:
            continue
        label = f"{a['key']} ({mask_email(a['email'])}, plan {a['plan']}, bienvenida {'omitida' if a['skip_welcome'] else 'normal'})"
        if await rdb.users.find_one({"email": a["email"]}, {"_id": 0, "id": 1}):
            out(f"EXISTE {label}: no se modifica")
            continue
        orphans = await orphan_companies(rdb, a["email"])
        if orphans:
            out(f"AVISO {a['key']}: {len(orphans)} empresa(s) sin usuario con ese correo de un intento anterior: {', '.join(orphans)}")
        pw_problems = password_problems(env.get(a["password_env"]), a["email"])
        if pw_problems:
            problems.append(f"{a['key']}: la contraseña ({a['password_env']}) " + "; ".join(pw_problems))
            continue
        out(f"{'CREAR' if apply else 'SE CREARÍA'} {label}")
        to_create.append(a)

    if problems:
        for p in problems:
            out(f"ERROR {p}")
        out("No se escribe nada: corrige los datos y vuelve a ejecutar.")
        return EXIT_INVALID
    if not apply:
        out(f"Simulación terminada: {len(to_create)} cuenta(s) por crear. Nada se ha escrito.")
        return EXIT_OK

    created = 0
    for a in to_create:
        try:
            user = await create_one(db, a, env.get(a["password_env"]), create_user, verify_password, audit)
        except CreationError as e:
            out(f"ERROR {e}")
            out(f"Detenido: {created} cuenta(s) creada(s) antes del fallo; las demás no se intentaron.")
            return EXIT_FAILED
        created += 1
        comp = await db.companies.find_one({"id": user["company_id"]}, {"_id": 0, "plan_id": 1})
        u = await db.users.find_one({"id": user["id"]}, {"_id": 0, "role": 1, "onboarded": 1, "email_verified": 1})
        out(f"CREADA {a['key']} ({mask_email(a['email'])}): rol {u.get('role')}, plan {(comp or {}).get('plan_id')}, "
            f"bienvenida {'omitida' if u.get('onboarded') else 'normal'}, empresa propia {user['company_id']}")
    out(f"Terminado: {created} cuenta(s) creada(s).")
    return EXIT_OK


def main(argv=None, env=None):
    env = dict(os.environ if env is None else env)
    p = argparse.ArgumentParser(description="Crea las cuentas de demostración y de jurados en modelcut_demo.")
    p.add_argument("--apply", action="store_true", help="escribe en la base (sin esta opción solo simula)")
    p.add_argument("--only", default="", help="claves separadas por comas: " + ",".join(a["key"] for a in ACCOUNTS))
    args = p.parse_args(argv)
    problem = check_db_name(env)
    if problem:
        print(f"ERROR {problem}. No se ha conectado a ninguna base.")
        return EXIT_CONFIG
    try:
        from core.db import audit, db  # crea el cliente de DB_NAME (ya comprobado); con mongodb+srv resuelve el SRV aquí
    except Exception as e:  # noqa: BLE001
        print(f"ERROR al preparar la conexión: capa {classify_error(e)} ({type(e).__name__}). No se ha leído ni escrito nada.")
        for line in probe_layers(env.get("MONGO_URL", "")):
            print("  diagnóstico: " + line)
        return EXIT_CONNECT
    from core.security import verify_password
    from routes.auth import _create_user
    only = [k for k in args.only.split(",") if k.strip()] or None
    uri = env.get("MONGO_URL", "")

    async def connect(out):
        return await wait_for_mongo(lambda: db.command("ping"), probe=lambda: probe_layers(uri), out=out)

    try:
        return asyncio.run(run(db, env, apply=args.apply, only=only, create_user=_create_user, verify_password=verify_password, audit=audit,
                               connect=connect))
    except Exception as e:  # noqa: BLE001 - solo el tipo: el mensaje puede incluir datos de la conexión o correos
        print(f"ERROR inesperado ({type(e).__name__}). Revisa el registro anterior: las cuentas creadas aparecen como CREADA.")
        return EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main())
