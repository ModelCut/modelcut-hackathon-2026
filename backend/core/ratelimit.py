"""Límite de peticiones por IP (DEV-029b, publicación en internet). Sin dependencias ni servicios externos.

Ventana fija en memoria por (regla, IP). Cubre los endpoints sin sesión o con coste: entrada y registro, portal público,
subida de archivos e IA. Responde 429 con `Retry-After`. Es por proceso: con varias instancias el límite efectivo se
multiplica por el número de instancias (suficiente para frenar fuerza bruta y abuso; no sustituye a un WAF).

La IP es la del cliente que ve uvicorn. Detrás de un proxy (Cloud Run, Firebase Hosting, Tailscale) arrancar uvicorn con
`--proxy-headers --forwarded-allow-ips <IP del proxy>` para que sea la IP real; sin eso, todas las peticiones comparten la
IP del proxy y el límite se alcanza antes (falla cerrado, nunca abierto). Desactivable solo con RATE_LIMIT_ENABLED=false.
"""
import json
import os
import time

RATE_LIMIT_MESSAGE = "Demasiadas solicitudes. Espera unos minutos e inténtalo de nuevo."

# (nombre, métodos, prefijo de ruta, máximo, ventana en segundos). Se aplican todas las que coinciden.
RULES = (
    ("auth", ("POST",), "/api/auth/", 30, 300),          # login, registro, recuperación, verificación, Google
    ("login", ("POST",), "/api/auth/login", 10, 300),     # además, 10 intentos de entrada cada 5 min por IP
    ("portal_write", ("POST",), "/api/portal/", 10, 600),  # respuestas del cliente en el portal público
    ("portal_read", ("GET",), "/api/portal/", 240, 300),   # vista, PDF y logo del portal público
    ("upload", ("POST",), "/api/files", 60, 600),
    ("ai", ("POST",), "/api/ai/", 60, 600),
)


def enabled() -> bool:
    return os.environ.get("RATE_LIMIT_ENABLED", "true").strip().lower() != "false"


class RateLimiter:
    def __init__(self, app, rules=RULES, clock=time.monotonic):
        self.app = app
        self.rules = rules
        self.clock = clock
        self.hits = {}  # (regla, ip) -> [inicio de ventana, recuento]
        self.last_prune = 0.0

    def _prune(self, now):
        if now - self.last_prune < 60:
            return
        self.last_prune = now
        longest = max(r[4] for r in self.rules)
        for k in [k for k, (start, _) in self.hits.items() if now - start > longest]:
            del self.hits[k]

    def check(self, method: str, path: str, ip: str):
        """None si se permite; segundos hasta poder reintentar si se supera algún límite."""
        now = self.clock()
        self._prune(now)
        wait = None
        for name, methods, prefix, limit, window in self.rules:
            if method not in methods or not path.startswith(prefix):
                continue
            key = (name, ip)
            start, count = self.hits.get(key, (now, 0))
            if now - start >= window:
                start, count = now, 0
            count += 1
            self.hits[key] = (start, count)
            if count > limit:
                wait = max(wait or 0, int(window - (now - start)) + 1)
        return wait

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not enabled():
            return await self.app(scope, receive, send)
        client = scope.get("client") or ("unknown", 0)
        wait = self.check(scope.get("method", "GET"), scope.get("path", ""), str(client[0]))
        if wait is None:
            return await self.app(scope, receive, send)
        body = json.dumps({"detail": RATE_LIMIT_MESSAGE}).encode()
        await send({"type": "http.response.start", "status": 429, "headers": [(b"content-type", b"application/json"), (b"retry-after", str(wait).encode()),
                                                                              (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
