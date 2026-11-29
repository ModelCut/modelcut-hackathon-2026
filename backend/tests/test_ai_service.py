"""Capa de IA del servidor (sin red ni claves reales): conectores, cadena de respaldo y mensajes de error.

Se sustituye core.db por una base en memoria y las llamadas al proveedor por funciones de ensayo.
"""
import asyncio
import importlib.util
import sys
import types
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


class _Coll:
    def __init__(self):
        self.docs = []

    async def find_one(self, *a, **k):
        return None

    async def count_documents(self, *a, **k):
        return 0

    async def insert_one(self, d):
        self.docs.append(d)


class _DB:
    def __init__(self):
        self.c = {}

    def __getattr__(self, n):
        if n.startswith("_") or n == "c":
            raise AttributeError(n)
        return self.c.setdefault(n, _Coll())


def load(monkeypatch):
    db = _DB()
    fake = types.SimpleNamespace(db=db, now_iso=lambda: "2026-11-19T00:00:00+00:00", new_id=lambda p="": p + "1")
    monkeypatch.setitem(sys.modules, "core", types.ModuleType("core"))
    monkeypatch.setitem(sys.modules, "core.db", fake)
    spec = importlib.util.spec_from_file_location("ai_service_under_test", BACKEND / "ai" / "service.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, db


COMPANY, USER = {"id": "co", "country": "CO"}, {"id": "u1"}
KEYS = ("GEMINI_API_KEY", "EMERGENT_LLM_KEY", "OPENAI_API_KEY", "AI_MODEL_FALLBACK", "AI_MODEL_FAST_FALLBACK")


@pytest.fixture
def env(monkeypatch):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)
    return monkeypatch


def test_not_configured_gives_clear_503(env):
    svc, _ = load(env)
    with pytest.raises(svc.HTTPException) as e:
        asyncio.run(svc.run(COMPANY, USER, "fast", "sys", "hola"))
    assert e.value.status_code == 503 and e.value.detail["code"] == "ai_not_configured"
    assert "no está configurada" in e.value.detail["msg"]
    st = svc.server_ai_status()
    assert st["configured"] is False and st["gemini_key"] is False and "GEMINI_API_KEY" not in str(st)


def test_blank_key_counts_as_missing(env):
    env.setenv("GEMINI_API_KEY", "   ")
    svc, _ = load(env)
    assert svc._connectors_for("gemini") == []


def test_gemini_direct_used_and_logged_without_key(env):
    env.setenv("GEMINI_API_KEY", "clave-de-ensayo")
    svc, db = load(env)
    if not svc._has_module("google.genai"):
        pytest.skip("google-genai no instalado")
    calls = []

    async def fake(key, model, system, prompt, images):
        calls.append(model)
        return '{"ok": true}'
    svc._call_gemini_direct = fake
    out = asyncio.run(svc.run(COMPANY, USER, "fast", "sys", "hola"))
    assert out == '{"ok": true}' and calls == [svc.DEFAULT_ROUTES["fast"]["model"]]
    row = db.ai_usage.docs[-1]
    assert row["ok"] and row["connector"] == "gemini_direct" and "clave-de-ensayo" not in str(row)


def test_fallback_model_after_failure(env):
    env.setenv("GEMINI_API_KEY", "clave-de-ensayo")
    env.setenv("AI_MODEL_FALLBACK", "modelo-respaldo")
    svc, db = load(env)
    if not svc._has_module("google.genai"):
        pytest.skip("google-genai no instalado")

    async def fake(key, model, system, prompt, images):
        if model != "modelo-respaldo":
            raise RuntimeError("503 UNAVAILABLE")
        return "respuesta"
    svc._call_gemini_direct = fake
    assert asyncio.run(svc.run(COMPANY, USER, "fast", "sys", "hola")) == "respuesta"
    assert [r["ok"] for r in db.ai_usage.docs] == [False, True]
    assert db.ai_usage.docs[1]["model"] == "modelo-respaldo"


def test_all_failing_gives_unavailable(env):
    env.setenv("GEMINI_API_KEY", "clave-de-ensayo")
    svc, _ = load(env)
    if not svc._has_module("google.genai"):
        pytest.skip("google-genai no instalado")

    async def boom(*a):
        raise RuntimeError("fallo")
    svc._call_gemini_direct = boom
    with pytest.raises(svc.HTTPException) as e:
        asyncio.run(svc.run(COMPANY, USER, "fast", "sys", "hola"))
    assert e.value.status_code == 503 and e.value.detail["code"] == "ai_unavailable"


def test_mime_detection(env):
    svc, _ = load(env)
    assert svc._mime_of(b"\x89PNG\r\n\x1a\n....") == "image/png"
    assert svc._mime_of(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert svc._mime_of(b"\xff\xd8\xff\xe0") == "image/jpeg"
