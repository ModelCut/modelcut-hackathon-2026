"""Provider-agnostic AI layer. Providers are configured per country/task in db.ai_config."""
import os
import json
import re
import time
import logging
from fastapi import HTTPException
from core.db import db, now_iso, new_id

log = logging.getLogger("ai")

DEFAULT_ROUTES = {
    "fast": {"provider": "gemini", "model": os.environ.get("AI_MODEL_FAST", "gemini-3-flash-preview")},
    "vision": {"provider": "gemini", "model": os.environ.get("AI_MODEL_VISION", "gemini-3-flash-preview")},
    "design": {"provider": "gemini", "model": os.environ.get("AI_MODEL_DESIGN", "gemini-3-flash-preview")},
}

NOT_CONFIGURED_MSG = ("La IA del servidor no está configurada (falta la clave de API o el conector del proveedor). "
                      "Tu trabajo está guardado; puedes continuar manualmente.")
UNAVAILABLE_MSG = "El servicio de IA no está disponible en este momento. Tu trabajo está guardado; puedes continuar manualmente."


def _env(name: str) -> str | None:
    v = (os.environ.get(name) or "").strip()
    return v or None


def _fallback_route(task: str) -> dict | None:
    """Respaldo opcional por variable de entorno (p. ej. AI_MODEL_FALLBACK=gemini-2.5-flash): otro modelo si el principal falla."""
    model = _env(f"AI_MODEL_{task.upper()}_FALLBACK") or _env("AI_MODEL_FALLBACK")
    return {"provider": "gemini", "model": model} if model else None


def _key_for(provider: str) -> str | None:
    if provider == "gemini":
        return _env("GEMINI_API_KEY") or _env("EMERGENT_LLM_KEY")
    if provider == "openai":
        return _env("OPENAI_API_KEY") or _env("EMERGENT_LLM_KEY")
    return None


def _has_module(name: str) -> bool:
    import importlib.util
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _connectors_for(provider: str) -> list[tuple[str, str]]:
    """Conectores utilizables para un proveedor, en orden: (conector, clave). Nunca se registran las claves.

    - gemini_direct: SDK oficial google-genai con GEMINI_API_KEY.
    - emergent: emergentintegrations (proveedores existentes) con la clave del proveedor o EMERGENT_LLM_KEY.
    """
    out = []
    if provider == "gemini" and _env("GEMINI_API_KEY") and _has_module("google.genai"):
        out.append(("gemini_direct", _env("GEMINI_API_KEY")))
    key = _key_for(provider)
    if key and _has_module("emergentintegrations"):
        out.append(("emergent", key))
    return out


async def _routes_for(country: str, task: str) -> list[dict]:
    cfg = await db.ai_config.find_one({"country": country}, {"_id": 0}) or {}
    route = (cfg.get("tasks") or {}).get(task)
    chain = [route] if route else [DEFAULT_ROUTES[task]]
    chain += (cfg.get("fallbacks") or {}).get(task, [])
    fb = _fallback_route(task)
    if fb and fb not in chain:
        chain.append(fb)
    return [r for r in chain if r and r.get("enabled", True)]


def _mime_of(raw: bytes) -> str:
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if raw[:3] == b"GIF":
        return "image/gif"
    return "image/jpeg"


async def _call_gemini_direct(key: str, model: str, system: str, prompt: str, images_b64: list[str]) -> str:
    import base64
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=key)
    parts = []
    for b in images_b64:
        raw = base64.b64decode(b)
        parts.append(types.Part.from_bytes(data=raw, mime_type=_mime_of(raw)))
    parts.append(prompt)
    resp = await client.aio.models.generate_content(model=model, contents=parts,
                                                    config=types.GenerateContentConfig(system_instruction=system))
    text = resp.text or ""
    if not text.strip():
        raise RuntimeError("Respuesta vacía del modelo")
    return text


async def _call_emergent(key: str, provider: str, model: str, system: str, prompt: str, images_b64: list[str]) -> str:
    from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent, TextDelta, StreamDone
    chat = LlmChat(api_key=key, session_id=new_id("ai_"), system_message=system).with_model(provider, model)
    files = [ImageContent(image_base64=b) for b in images_b64]
    msg = UserMessage(text=prompt, file_contents=files) if files else UserMessage(text=prompt)
    out = []
    async for ev in chat.stream_message(msg):
        if isinstance(ev, TextDelta):
            out.append(ev.content)
        elif isinstance(ev, StreamDone):
            break
    return "".join(out)


def server_ai_status() -> dict:
    """Estado del servidor sin secretos: qué conectores están disponibles (para diagnóstico y para la interfaz)."""
    return {"gemini_key": bool(_env("GEMINI_API_KEY")), "emergent_key": bool(_env("EMERGENT_LLM_KEY")),
            "google_genai": _has_module("google.genai"), "emergentintegrations": _has_module("emergentintegrations"),
            "configured": bool(_connectors_for("gemini") or _connectors_for("openai")),
            "models": {t: r["model"] for t, r in DEFAULT_ROUTES.items()}, "fallback": (_fallback_route("fast") or {}).get("model")}


async def _check_quota(company: dict):
    plan = await db.plans.find_one({"id": company.get("plan_id", "free")}, {"_id": 0}) or {}
    limit = (plan.get("limits") or {}).get("ai_calls_month")
    if limit is None:
        return
    month = now_iso()[:7]
    used = await db.ai_usage.count_documents({"company_id": company["id"], "month": month, "ok": True})
    if used >= limit:
        raise HTTPException(429, f"Has alcanzado el límite de {limit} consultas de IA de tu plan este mes. Puedes continuar manualmente.")


async def run(company: dict, user: dict, task: str, system: str, prompt: str, images_b64: list[str] | None = None) -> str:
    """Recorre la cadena de rutas (principal + respaldos) y, en cada una, los conectores disponibles.

    Sin ningún conector configurado: 503 con un mensaje claro (antes, la falta de emergentintegrations daba un 500).
    """
    await _check_quota(company)
    country = company.get("country", "CO")
    routes = await _routes_for(country, task)
    images = images_b64 or []
    last_err, tried = None, 0
    for r in routes:
        for connector, key in _connectors_for(r["provider"]):
            tried += 1
            t0 = time.time()
            route = {**r, "connector": connector}
            try:
                if connector == "gemini_direct":
                    text = await _call_gemini_direct(key, r["model"], system, prompt, images)
                else:
                    text = await _call_emergent(key, r["provider"], r["model"], system, prompt, images)
                await _log(company, user, task, route, True, len(prompt), len(text), len(images), time.time() - t0)
                return text
            except HTTPException:
                raise
            except Exception as e:
                last_err = e
                # Solo el tipo y un texto acotado: el mensaje del proveedor no incluye la clave.
                log.error("AI provider %s/%s via %s failed: %s", r["provider"], r["model"], connector, str(e)[:300])
                await _log(company, user, task, route, False, len(prompt), 0, len(images), time.time() - t0, str(e)[:300])
    if not tried:
        raise HTTPException(503, {"code": "ai_not_configured", "msg": NOT_CONFIGURED_MSG})
    raise HTTPException(503, {"code": "ai_unavailable", "msg": UNAVAILABLE_MSG + (f" ({type(last_err).__name__})" if last_err else "")})


async def _log(company, user, task, route, ok, in_chars, out_chars, images, secs, error=None):
    await db.ai_usage.insert_one({"id": new_id(), "company_id": company["id"], "user_id": user["id"], "country": company.get("country"),
                                  "plan_id": company.get("plan_id", "free"), "task": task, "provider": route["provider"], "model": route["model"],
                                  "connector": route.get("connector"),
                                  "ok": ok, "in_chars": in_chars, "out_chars": out_chars, "images": images, "seconds": round(secs, 2),
                                  "error": error, "month": now_iso()[:7], "created_at": now_iso()})


def parse_json(text: str):
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    raw = m.group(1) if m else text
    start = min([i for i in (raw.find("{"), raw.find("[")) if i >= 0], default=0)
    try:
        return json.loads(raw[start:])
    except Exception:
        end = max(raw.rfind("}"), raw.rfind("]"))
        try:
            return json.loads(raw[start:end + 1])
        except Exception:
            raise HTTPException(502, "La IA devolvió una respuesta no válida. Intenta de nuevo o continúa manualmente.")
