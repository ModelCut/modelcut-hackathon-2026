"""Guardián de origen (DEV-029a): protección CSRF para las peticiones que usan la cookie de sesión.

Una petición que modifica datos (POST, PUT, PATCH, DELETE) y trae cookie de sesión debe venir de un origen conocido:
uno de CORS_ORIGINS o el propio sitio de la API (también tras un proxy del mismo origen, como Tailscale Serve: DEV-030). Los navegadores siempre envían `Origin` en ellas (con `Origin: null`
cuando se oculta), así que otro sitio no puede disfrazarse. Sin cookie de sesión (portal público, login, clientes que
usan `Authorization: Bearer`) no hay nada que proteger y pasan. Sin `Origin` ni `Referer` no es un navegador (curl,
pruebas): pasa. Es una segunda capa sobre SameSite; no depende de él.
"""
import json
import os
from http.cookies import SimpleCookie
from urllib.parse import urlsplit

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")
SESSION_COOKIES = ("access_token", "refresh_token")
BLOCKED_MESSAGE = "Solicitud bloqueada por seguridad: el origen no está permitido."


def trust_forwarded_host() -> bool:
    return os.environ.get("CSRF_TRUST_FORWARDED_HOST", "false").strip().lower() == "true"


def normalize_origin(value) -> str:
    return str(value or "").strip().rstrip("/").lower()


def has_session_cookie(cookie_header: str) -> bool:
    try:
        jar = SimpleCookie()
        jar.load(cookie_header or "")
    except Exception:
        return "access_token=" in (cookie_header or "") or "refresh_token=" in (cookie_header or "")
    return any(name in jar for name in SESSION_COOKIES)


def origin_allowed(method: str, headers: dict, allowed) -> bool:
    """headers: nombres en minúsculas. allowed: orígenes permitidos (CORS_ORIGINS)."""
    if (method or "GET").upper() in SAFE_METHODS or not has_session_cookie(headers.get("cookie", "")):
        return True
    allowed = {normalize_origin(o) for o in allowed or [] if o}
    # El propio sitio = el Host de la petición. Tailscale Serve y el servidor de desarrollo (changeOrigin: false) conservan el
    # Host del navegador, así que no hace falta nada más. DEV-029b (R7): X-Forwarded-Host solo cuenta si se activa
    # expresamente (CSRF_TRUST_FORWARDED_HOST=true) para un proxy que reescriba el Host; nunca por defecto.
    hosts = {(headers.get("host") or "").strip().lower()}
    if trust_forwarded_host():
        hosts.add((headers.get("x-forwarded-host") or "").split(",")[0].strip().lower())
    hosts -= {""}

    def ok(origin: str) -> bool:
        origin = normalize_origin(origin)
        if origin in allowed:
            return True
        parts = urlsplit(origin)
        return bool(parts.scheme in ("http", "https") and parts.netloc and parts.netloc in hosts)

    origin = headers.get("origin")
    if origin is not None:
        return ok(origin)
    referer = headers.get("referer")
    if referer:
        parts = urlsplit(referer)
        return ok(f"{parts.scheme}://{parts.netloc}") if parts.scheme and parts.netloc else False
    return True


class OriginGuard:
    """Middleware ASGI: responde 403 si una petición con cookie de sesión que modifica datos viene de otro origen."""

    def __init__(self, app, allowed_origins=()):
        self.app = app
        self.allowed = list(allowed_origins)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] not in SAFE_METHODS:
            headers = {}
            for k, v in scope.get("headers") or []:
                headers.setdefault(k.decode("latin-1").lower(), v.decode("latin-1"))
            if not origin_allowed(scope["method"], headers, self.allowed):
                body = json.dumps({"detail": BLOCKED_MESSAGE}).encode()
                await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)
