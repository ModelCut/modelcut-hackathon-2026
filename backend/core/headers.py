"""Cabeceras de seguridad de la API (DEV-029b, publicación en internet).

- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin` en todas las respuestas (sin
  sustituir las que ya pone una ruta, p. ej. la de archivos).
- `Cache-Control: no-store` en las respuestas JSON de la API que no lo fijen (datos privados: no se guardan en cachés).
- `Strict-Transport-Security` solo en producción (COOKIE_SECURE distinto de false): fuerza https en el navegador.
"""
import os


def is_production() -> bool:
    """Igual que core.security.is_production (sin importar la base de datos): solo COOKIE_SECURE=false es local."""
    return os.environ.get("COOKIE_SECURE", "true") == "true"


BASE = ((b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"same-origin"))
HSTS = (b"strict-transport-security", b"max-age=31536000; includeSubDomains")


class SecurityHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        prod = is_production()

        async def wrapped(msg):
            if msg["type"] == "http.response.start":
                headers = list(msg.get("headers") or [])
                present = {k.lower() for k, _ in headers}
                for k, v in BASE:
                    if k not in present:
                        headers.append((k, v))
                ctype = next((v for k, v in headers if k.lower() == b"content-type"), b"")
                if b"cache-control" not in present and ctype.startswith(b"application/json"):
                    headers.append((b"cache-control", b"no-store"))
                if prod and HSTS[0] not in present:
                    headers.append(HSTS)
                msg = {**msg, "headers": headers}
            await send(msg)

        await self.app(scope, receive, wrapped)
