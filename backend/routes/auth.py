import os
import hashlib
import secrets
import httpx
from datetime import datetime, timezone, timedelta
from typing import Annotated
from fastapi import APIRouter, Request, Response, HTTPException, Depends
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from core.db import db, now_iso, new_id, clean, audit
from core.security import (hash_password, verify_password, set_auth_cookies, clear_auth_cookies, authenticate, decode_claims, revoke_session,
                           revoke_all_sessions, get_current_user)
from seed import default_company, apply_default_prefs

router = APIRouter(prefix="/api/auth", tags=["auth"])

# DEV-029a: sin proveedor de correo no hay forma segura de entregar enlaces de recuperación o verificación. Antes se
# escribían en el log del servidor (cualquiera con acceso a los logs podía tomar una cuenta): ahora no se generan ni se
# registran. Se reactivan con EMAIL_DELIVERY_ENABLED=true cuando exista el proveedor (punto de conexión: _deliver_token).
RECOVERY_OFF_MSG = "La recuperación de contraseña está desactivada temporalmente. Contacta con el administrador de ModelCut para recuperar tu acceso."
EMAIL_OFF_MSG = "El envío de correos está desactivado temporalmente."
GOOGLE_OFF_MSG = "El acceso con Google está desactivado temporalmente. Entra con tu correo y contraseña."


def email_delivery_enabled() -> bool:
    return os.environ.get("EMAIL_DELIVERY_ENABLED", "false").strip().lower() == "true"


def google_login_enabled() -> bool:
    return os.environ.get("GOOGLE_LOGIN_ENABLED", "false").strip().lower() == "true"


# DEV-029b (R2): el registro público queda cerrado salvo que se active expresamente (REGISTRATION_ENABLED=true, p. ej. en
# Development). Las cuentas existentes siguen entrando; las nuevas las crea el administrador (las invitaciones van aparte).
REGISTRATION_OFF_MSG = "El registro de cuentas nuevas está cerrado. Pide acceso al administrador de ModelCut."


def registration_enabled() -> bool:
    return os.environ.get("REGISTRATION_ENABLED", "false").strip().lower() == "true"


# Los tokens de los enlaces son token_urlsafe(32): solo letras, números, «-» y «_». Cualquier otro tipo o forma se rechaza
# antes de tocar la base de datos (un objeto como {"$ne": null} nunca llega a la consulta).
LinkToken = Annotated[str, StringConstraints(min_length=20, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class RegisterIn(BaseModel):
    email: EmailStr
    password: Password
    name: str = Field(min_length=1, max_length=120)
    business_name: str = Field(default="", max_length=120)
    country: str = Field(default="CO", pattern=r"^[A-Za-z]{2}$")


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EmailIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: LinkToken
    password: Password


class VerifyIn(BaseModel):
    token: LinkToken


class GoogleSessionIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=512)


def hash_token(token: str) -> str:
    """Los tokens de enlace se guardan con hash: una copia de la base de datos no sirve para usarlos."""
    return hashlib.sha256(token.encode()).hexdigest()


async def _create_user(email, name, role, company_name, country, password=None, provider="password", picture=None):
    cid = new_id("co_")
    company = default_company(cid, company_name or name, country)
    company["email"] = email
    await apply_default_prefs(company)
    await db.companies.insert_one(company)
    user = {"id": new_id("usr_"), "email": email, "name": name, "role": role, "company_id": cid, "picture": picture,
            "password_hash": hash_password(password) if password else None, "email_verified": provider == "google",
            "auth_providers": [provider], "onboarded": False, "token_version": 0, "created_at": now_iso()}
    await db.users.insert_one(user)
    return user


async def _deliver_token(kind: str, user: dict, token: str):
    """Punto de conexión del proveedor de correo (pendiente). Nunca escribir el token ni el enlace en un log."""
    return None


async def _issue_verification(user):
    if not email_delivery_enabled():
        return  # sin proveedor de correo no hay forma segura de entregar el enlace
    token = secrets.token_urlsafe(32)
    await db.email_tokens.insert_one({"token_hash": hash_token(token), "user_id": user["id"], "expires_at": datetime.now(timezone.utc) + timedelta(days=2)})
    await _deliver_token("verify", user, token)


def _start_session(response: Response, user: dict, sid=None) -> str:
    return set_auth_cookies(response, user["id"], int(user.get("token_version") or 0), sid)


@router.get("/config")
async def auth_config():
    """Qué accesos están activos (la pantalla de entrada se adapta sin recompilar). Público y sin datos sensibles."""
    return {"google_login": google_login_enabled(), "password_recovery": email_delivery_enabled(), "registration": registration_enabled()}


@router.post("/register")
async def register(body: RegisterIn, response: Response):
    if not registration_enabled():
        raise HTTPException(403, REGISTRATION_OFF_MSG)
    email = body.email.lower()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(400, "Ya existe una cuenta con este correo. Inicia sesión.")
    user = await _create_user(email, body.name, "carpenter", body.business_name, body.country.upper(), body.password)
    await _issue_verification(user)
    _start_session(response, user)
    return clean(user)


@router.post("/login")
async def login(body: LoginIn, request: Request, response: Response):
    email = body.email.lower()
    # DEV-029b: bloqueo por correo E IP. Solo por correo, cualquiera en internet podía bloquear la cuenta de otra persona
    # (p. ej. la del administrador o la del jurado) con 5 intentos. La fuerza bruta desde muchas IP la frena el límite por IP
    # (core/ratelimit.py). Detrás de un proxy sin --proxy-headers la IP es la del proxy: se comporta como antes.
    ip = request.client.host if request.client else "?"
    ident = f"login:{email}|{ip}"
    att = await db.login_attempts.find_one({"identifier": ident})
    if att and att.get("count", 0) >= 5:
        if att.get("locked_until", "") > now_iso():
            raise HTTPException(429, "Demasiados intentos. Espera 15 minutos.")
        await db.login_attempts.delete_one({"identifier": ident})
        att = None
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(body.password, user.get("password_hash") or ""):
        cnt = (att or {}).get("count", 0) + 1
        upd = {"count": cnt}
        if cnt >= 5:
            upd["locked_until"] = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        await db.login_attempts.update_one({"identifier": ident}, {"$set": {**upd, "email": email}}, upsert=True)
        raise HTTPException(401, "Correo o contraseña incorrectos")
    if user.get("disabled"):
        raise HTTPException(403, "Cuenta deshabilitada")
    await db.login_attempts.delete_one({"identifier": ident})
    _start_session(response, user)
    return clean(user)


@router.post("/refresh")
async def refresh(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(401, "Sin sesión")
    user, claims = await authenticate(token, "refresh")  # usuario activo, versión vigente y sesión no cerrada
    _start_session(response, user, claims["sid"])  # misma sesión; las anteriores a DEV-029a reciben un sid nuevo
    return {"ok": True}


def _session_ids(request: Request) -> list:
    """sid de las cookies presentes (aunque estén caducadas o ya no valgan): se usan solo para cerrar la sesión."""
    out = []
    for name, kind in (("access_token", "access"), ("refresh_token", "refresh")):
        try:
            sid = decode_claims(request.cookies.get(name), kind)["sid"]
        except HTTPException:
            continue
        if sid and sid not in out:
            out.append(sid)
    return out


@router.post("/logout")
async def logout(request: Request, response: Response):
    """Cierra esta sesión: sus tokens dejan de valer aunque alguien conserve una copia. Las demás sesiones siguen."""
    for sid in _session_ids(request):
        await revoke_session(sid)
    clear_auth_cookies(response)
    return {"ok": True}


@router.post("/logout-all")
async def logout_all(response: Response, user=Depends(get_current_user)):
    """Cierra todas las sesiones del usuario en todos los dispositivos."""
    await revoke_all_sessions(user["id"])
    await audit(user["company_id"], user["id"], "auth.logout_all", user["id"])
    clear_auth_cookies(response)
    return {"ok": True}


@router.get("/me")
async def me(user=Depends(get_current_user)):
    company = clean(await db.companies.find_one({"id": user["company_id"]}))
    country = clean(await db.countries.find_one({"code": company["country"]})) if company else None
    plan = clean(await db.plans.find_one({"id": (company or {}).get("plan_id", "free")}))
    return {"user": user, "company": company, "country": country, "plan": plan}


@router.post("/forgot-password")
async def forgot(body: EmailIn):
    if not email_delivery_enabled():
        raise HTTPException(503, RECOVERY_OFF_MSG)
    user = await db.users.find_one({"email": body.email.lower()})
    if user:
        token = secrets.token_urlsafe(32)
        await db.password_reset_tokens.insert_one({"token_hash": hash_token(token), "user_id": user["id"], "used": False,
                                                   "expires_at": datetime.now(timezone.utc) + timedelta(hours=1)})
        await _deliver_token("reset", user, token)
    return {"ok": True, "message": "Si el correo existe, se generó un enlace de recuperación."}


@router.post("/reset-password")
async def reset(body: ResetIn):
    if not email_delivery_enabled():
        raise HTTPException(503, RECOVERY_OFF_MSG)
    t = await db.password_reset_tokens.find_one({"token_hash": hash_token(body.token), "used": False})
    exp = t["expires_at"].replace(tzinfo=timezone.utc) if t else None
    if not t or exp < datetime.now(timezone.utc):
        raise HTTPException(400, "Enlace inválido o expirado")
    # Un solo uso: se marca antes de cambiar la contraseña. Cambiarla cierra todas las sesiones abiertas (token_version)
    # y levanta el bloqueo por intentos fallidos.
    await db.password_reset_tokens.update_one({"token_hash": hash_token(body.token)}, {"$set": {"used": True}})
    await db.users.update_one({"id": t["user_id"]}, {"$set": {"password_hash": hash_password(body.password)}, "$addToSet": {"auth_providers": "password"},
                                                   "$inc": {"token_version": 1}})
    u = await db.users.find_one({"id": t["user_id"]})
    if u:
        await db.login_attempts.delete_many({"email": u["email"]})  # todos los bloqueos de esa cuenta, desde cualquier IP
        await audit(u["company_id"], u["id"], "auth.password_reset", u["id"])
    return {"ok": True}


@router.post("/verify-email")
async def verify_email(body: VerifyIn):
    t = await db.email_tokens.find_one({"token_hash": hash_token(body.token)})
    exp = t["expires_at"].replace(tzinfo=timezone.utc) if t and t.get("expires_at") else None
    if not t or (exp and exp < datetime.now(timezone.utc)):
        raise HTTPException(400, "Enlace inválido o expirado")
    await db.users.update_one({"id": t["user_id"]}, {"$set": {"email_verified": True}})
    await db.email_tokens.delete_one({"token_hash": hash_token(body.token)})
    return {"ok": True}


@router.post("/resend-verification")
async def resend(user=Depends(get_current_user)):
    if not email_delivery_enabled():
        raise HTTPException(503, EMAIL_OFF_MSG)
    await _issue_verification(user)
    return {"ok": True}


@router.post("/google/session")
async def google_session(body: GoogleSessionIn, response: Response):
    """Exchange Emergent-managed Google OAuth session_id. Replaceable by own Google OAuth when exported.

    DEV-029a: desactivado temporalmente (GOOGLE_LOGIN_ENABLED). La integración y las cuentas con Google se conservan."""
    if not google_login_enabled():
        raise HTTPException(503, GOOGLE_OFF_MSG)
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(os.environ["EMERGENT_AUTH_SESSION_URL"], headers={"X-Session-ID": body.session_id})
    if r.status_code != 200:
        raise HTTPException(401, "No se pudo validar la sesión de Google")
    data = r.json()
    email = data["email"].lower()
    user = await db.users.find_one({"email": email})
    if user:  # account linking by verified Google email
        await db.users.update_one({"id": user["id"]}, {"$addToSet": {"auth_providers": "google"}, "$set": {"email_verified": True, "picture": data.get("picture")}})
        await audit(user["company_id"], user["id"], "auth.google_linked", user["id"])
    else:
        if not registration_enabled():  # Google tampoco crea cuentas nuevas con el registro cerrado
            raise HTTPException(403, REGISTRATION_OFF_MSG)
        user = await _create_user(email, data.get("name") or email, "carpenter", "", "CO", provider="google", picture=data.get("picture"))
    user = await db.users.find_one({"id": user["id"]})
    if user.get("disabled"):
        raise HTTPException(403, "Cuenta deshabilitada")
    _start_session(response, user)
    return clean(user)
