"""Despliegue en Cloud Run: IP del cliente desde X-Forwarded-For contando proxies de confianza desde la derecha
(core/proxy.py). Sin MongoDB ni credenciales."""
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from core.proxy import ClientIPFromProxy, client_ip_from, trusted_hops  # noqa: E402
from core.ratelimit import RateLimiter  # noqa: E402


def _app(hops):
    app = FastAPI()

    @app.get("/ip")
    async def ip(request: Request):
        return {"ip": request.client.host}

    @app.post("/api/auth/login")
    async def login():
        return {"ok": True}

    app.add_middleware(RateLimiter)
    app.add_middleware(ClientIPFromProxy, hops=hops)
    return TestClient(app)


@pytest.mark.parametrize("raw,expected", [(None, 0), ("", 0), ("0", 0), ("1", 1), ("2", 2), ("5", 5), ("6", 0), ("-1", 0), ("x", 0), (" 1 ", 1)])
def test_saltos_de_confianza(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv("TRUSTED_PROXY_HOPS", raising=False)
    else:
        monkeypatch.setenv("TRUSTED_PROXY_HOPS", raw)
    assert trusted_hops() == expected


def test_se_cuenta_desde_la_derecha():
    assert client_ip_from(["203.0.113.7"], 1) == "203.0.113.7"
    assert client_ip_from(["1.1.1.1, 203.0.113.7"], 1) == "203.0.113.7"          # lo escrito por el cliente queda delante
    assert client_ip_from(["1.1.1.1, 203.0.113.7, 34.1.2.3"], 2) == "203.0.113.7"  # detrás de un balanceador
    assert client_ip_from(["1.1.1.1", "203.0.113.7"], 1) == "203.0.113.7"          # cabecera repetida
    assert client_ip_from(["2001:db8::1"], 1) == "2001:db8::1"


@pytest.mark.parametrize("values,hops", [([], 1), (["203.0.113.7"], 2), (["no-es-ip"], 1), (["203.0.113.7"], 0), ([" , "], 1)])
def test_sin_ip_segura_no_se_cambia(values, hops):
    assert client_ip_from(values, hops) is None


def test_desactivado_por_defecto_no_lee_la_cabecera():
    c = _app(0)
    assert c.get("/ip", headers={"X-Forwarded-For": "203.0.113.7"}).json()["ip"] == "testclient"


def test_con_un_salto_usa_la_ip_que_anade_cloud_run():
    c = _app(1)
    assert c.get("/ip", headers={"X-Forwarded-For": "1.1.1.1, 203.0.113.7"}).json()["ip"] == "203.0.113.7"
    assert c.get("/ip").json()["ip"] == "testclient"  # sin cabecera, la del socket


def test_cambiar_la_cabecera_no_salta_el_limite_de_login():
    """El atacante escribe una IP distinta en cada intento; Cloud Run añade siempre la real al final."""
    c = _app(1)
    codes = [c.post("/api/auth/login", headers={"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"}).status_code for i in range(12)]
    assert codes[:10] == [200] * 10 and codes[10:] == [429, 429]
    # otro cliente real no queda bloqueado por el primero
    assert c.post("/api/auth/login", headers={"X-Forwarded-For": "198.51.100.9"}).status_code == 200


def test_el_servidor_incluye_el_middleware_por_fuera_del_limite():
    src = (BACKEND / "server.py").read_text(encoding="utf-8")
    assert src.index("app.add_middleware(ClientIPFromProxy)") > src.index("app.add_middleware(RateLimiter)")
