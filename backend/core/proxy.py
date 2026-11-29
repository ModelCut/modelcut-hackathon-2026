"""IP real del cliente detrás de proxies de confianza (despliegue en Cloud Run).

El límite de peticiones (core/ratelimit.py), el bloqueo de login (routes/auth.py) y la evidencia del portal usan la IP que
ve la aplicación. En Cloud Run esa IP es interna y la misma para todos; la del cliente llega en `X-Forwarded-For`.

No se usa `uvicorn --proxy-headers --forwarded-allow-ips '*'`: con '*' uvicorn toma la PRIMERA dirección de la cabecera,
que la escribe el propio cliente, así que cualquiera podría cambiar de IP en cada intento y saltarse los límites.
Cada proxy de confianza añade una dirección al FINAL; por eso se cuenta desde la derecha:

- `TRUSTED_PROXY_HOPS=0` (predeterminado, local y pruebas): no se lee la cabecera; nada cambia.
- `TRUSTED_PROXY_HOPS=1`: Cloud Run accedido directamente (URL run.app o mapeo de dominio): la última dirección.
- `TRUSTED_PROXY_HOPS=2`: Cloud Run detrás de un balanceador externo de Google (añade su propia IP): la penúltima.

Si la cabecera trae menos direcciones que saltos, o la dirección elegida no es una IP válida, se conserva la del socket.
"""
import ipaddress
import os

MAX_HOPS = 5


def trusted_hops() -> int:
    try:
        v = int((os.environ.get("TRUSTED_PROXY_HOPS") or "0").strip())
    except ValueError:
        return 0
    return v if 0 < v <= MAX_HOPS else 0


def client_ip_from(xff_values, hops: int):
    """Dirección del cliente según los proxies de confianza, o None si no se puede determinar con seguridad."""
    if hops <= 0:
        return None
    entries = [e.strip() for v in xff_values for e in v.split(",") if e.strip()]
    if len(entries) < hops:
        return None
    candidate = entries[-hops]
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


class ClientIPFromProxy:
    def __init__(self, app, hops=None):
        self.app = app
        self.hops = trusted_hops() if hops is None else hops

    async def __call__(self, scope, receive, send):
        if self.hops > 0 and scope["type"] in ("http", "websocket"):
            xff = [v.decode("latin1") for k, v in scope.get("headers") or [] if k.lower() == b"x-forwarded-for"]
            ip = client_ip_from(xff, self.hops)
            if ip:
                scope = {**scope, "client": (ip, 0)}
        return await self.app(scope, receive, send)
