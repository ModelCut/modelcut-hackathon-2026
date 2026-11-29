import logging
import os
import uuid
import jwt
import bcrypt
from datetime import datetime, timezone, timedelta
from fastapi import Request, HTTPException, Depends, Response
from core.db import db, clean

JWT_ALG = "HS256"
ROLES = ("admin", "carpenter", "collaborator", "supplier")
ACCESS_MINUTES = 15
REFRESH_DAYS = 7
log = logging.getLogger("security")

# DEV-029a: valores de ejemplo o por defecto que nunca son un secreto válido.
WEAK_SECRET_MARKERS = ("changeme", "change-me", "change_me", "your-secret", "your_secret", "example", "secret", "password", "default")
MIN_SECRET_LENGTH = 32
MIN_SECRET_DISTINCT = 10


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    return bool(h) and bcrypt.checkpw(p.encode(), h.encode())


def is_production() -> bool:
    """Producción = cookies seguras (el valor predeterminado). Solo COOKIE_SECURE=false marca el entorno local."""
    return os.environ.get("COOKIE_SECURE", "true") == "true"


def secret_problems(secret) -> list:
    """Motivos por los que un JWT_SECRET no es aceptable (lista vacía = válido). Nunca incluye el valor."""
    if not isinstance(secret, str) or not secret.strip():
        return ["no está definido o está vacío"]
    problems = []
    low = secret.lower()
    if any(m in low for m in WEAK_SECRET_MARKERS):
        problems.append("parece un valor de ejemplo o por defecto")
    if len(secret) < MIN_SECRET_LENGTH:
        problems.append(f"mide {len(secret)} caracteres (mínimo {MIN_SECRET_LENGTH})")
    if len(set(secret)) < MIN_SECRET_DISTINCT:
        problems.append("tiene muy pocos caracteres distintos")
    return problems


_FROM_ENV = object()


def validate_jwt_secret(secret=_FROM_ENV, production=None):
    """Valida la fortaleza de JWT_SECRET al iniciar el backend (DEV-029a).

    Producción: cualquier problema detiene el arranque. Local (COOKIE_SECURE=false): solo se detiene si falta o es un
    valor de ejemplo; si es corto o poco aleatorio, avisa sin detener (para no bloquear el desarrollo). Genera uno
    nuevo con: python -c "import secrets; print(secrets.token_urlsafe(48))". El mensaje nunca contiene el valor.
    """
    secret = os.environ.get("JWT_SECRET") if secret is _FROM_ENV else secret
    production = is_production() if production is None else production
    problems = secret_problems(secret)
    if not problems:
        return
    fatal = production or not isinstance(secret, str) or not secret.strip() or any("ejemplo" in p for p in problems)
    text = "JWT_SECRET no es seguro: " + "; ".join(problems) + '. Genera uno con: python -c "import secrets; print(secrets.token_urlsafe(48))"'
    if fatal:
        raise RuntimeError(text)
    log.warning(text + " (entorno local: se permite, pero no lo uses en producción).")


def _secret():
    return os.environ["JWT_SECRET"]


def create_token(user_id: str, kind: str, token_version: int = 0, sid: str | None = None) -> str:
    exp = timedelta(minutes=ACCESS_MINUTES) if kind == "access" else timedelta(days=REFRESH_DAYS)
    payload = {"sub": user_id, "type": kind, "tv": int(token_version or 0), "exp": datetime.now(timezone.utc) + exp}
    if sid:
        payload["sid"] = sid
    return jwt.encode(payload, _secret(), algorithm=JWT_ALG)


def decode_claims(token, kind: str) -> dict:
    """Valida firma, caducidad y tipos de cada dato del token. Devuelve {sub, sid, tv}; 401 si algo no es válido."""
    if not isinstance(token, str) or not token or len(token) > 2048:
        raise HTTPException(401, "Token inválido")
    try:
        payload = jwt.decode(token, _secret(), algorithms=[JWT_ALG], options={"require": ["exp", "sub", "type"]})
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Sesión expirada")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido")
    sub, sid, tv = payload.get("sub"), payload.get("sid"), payload.get("tv", 0)
    if payload.get("type") != kind or not isinstance(sub, str) or not sub:
        raise HTTPException(401, "Token inválido")
    if sid is not None and (not isinstance(sid, str) or not sid):
        raise HTTPException(401, "Token inválido")
    if isinstance(tv, bool) or not isinstance(tv, int) or tv < 0:
        raise HTTPException(401, "Token inválido")
    return {"sub": sub, "sid": sid, "tv": tv}


def decode_token(token: str, kind: str) -> str:
    return decode_claims(token, kind)["sub"]


async def authenticate(token, kind: str) -> tuple:
    """Token → (usuario, claims). Comprueba que el usuario existe y está activo, que la versión de sesiones coincide
    (cambio de contraseña, rol o desactivación) y que la sesión no se cerró (logout). Sin tv/sid (sesiones anteriores
    a DEV-029a) siguen valiendo hasta que caduquen."""
    claims = decode_claims(token, kind)
    user = await db.users.find_one({"id": claims["sub"]})
    if not user or user.get("disabled"):
        raise HTTPException(401, "Usuario no encontrado")
    if claims["tv"] != int(user.get("token_version") or 0):
        raise HTTPException(401, "Sesión revocada. Inicia sesión de nuevo.")
    if claims["sid"] and await db.revoked_sessions.find_one({"sid": claims["sid"]}):
        raise HTTPException(401, "Sesión revocada. Inicia sesión de nuevo.")
    return user, claims


async def revoke_session(sid: str | None):
    """Cierra una sesión concreta (logout). Se conserva hasta que caduque el refresh más largo posible."""
    if not sid:
        return
    await db.revoked_sessions.update_one({"sid": sid}, {"$set": {"sid": sid, "revoked_at": datetime.now(timezone.utc),
                                                                  "expires_at": datetime.now(timezone.utc) + timedelta(days=REFRESH_DAYS + 1)}}, upsert=True)


async def revoke_all_sessions(user_id: str):
    """Invalida todas las sesiones del usuario (access y refresh ya emitidos)."""
    await db.users.update_one({"id": user_id}, {"$inc": {"token_version": 1}})


def cookie_policy() -> dict:
    """secure y SameSite de las cookies de sesión.

    SameSite=Lax por defecto, también en producción: app.modelcut.app y api.modelcut.app son del mismo sitio, así que
    la cookie viaja y no se envía desde otros sitios (CSRF). Solo si el frontend y la API estuvieran en sitios distintos
    habría que usar COOKIE_SAMESITE=none (exige secure; el guardián de origen sigue protegiendo). Local: secure=false.
    """
    secure = is_production()
    samesite = (os.environ.get("COOKIE_SAMESITE") or "lax").strip().lower()
    if samesite not in ("lax", "strict", "none"):
        samesite = "lax"
    if samesite == "none" and not secure:
        samesite = "lax"  # los navegadores rechazan SameSite=None sin Secure
    return {"secure": secure, "samesite": samesite}


def set_auth_cookies(resp: Response, user_id: str, token_version: int = 0, sid: str | None = None) -> str:
    """Emite access y refresh de una sesión (mismo sid). Devuelve el sid."""
    sid = sid or uuid.uuid4().hex
    p = cookie_policy()
    resp.set_cookie("access_token", create_token(user_id, "access", token_version, sid), httponly=True, secure=p["secure"], samesite=p["samesite"],
                    max_age=ACCESS_MINUTES * 60, path="/")
    resp.set_cookie("refresh_token", create_token(user_id, "refresh", token_version, sid), httponly=True, secure=p["secure"], samesite=p["samesite"],
                    max_age=REFRESH_DAYS * 86400, path="/")
    return sid


def clear_auth_cookies(resp: Response):
    p = cookie_policy()
    for name in ("access_token", "refresh_token"):
        resp.delete_cookie(name, path="/", secure=p["secure"], httponly=True, samesite=p["samesite"])


async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    auth = request.headers.get("Authorization", "")
    if not token and auth.startswith("Bearer "):
        token = auth[7:]
    if not token:
        raise HTTPException(401, "No autenticado")
    user, _ = await authenticate(token, "access")
    return clean(user)


def require_roles(*roles):
    async def dep(user=Depends(get_current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, "Permiso denegado")
        return user
    return dep


require_member = require_roles("admin", "carpenter", "collaborator")
require_admin = require_roles("admin")
