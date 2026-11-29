"""AI endpoints. AI only proposes structured changes; the user confirms. No personal client data is sent."""
import base64
import json
from fastapi import APIRouter, Depends, HTTPException
from core.db import db, now_iso
from core.security import require_member
from ai.service import run, parse_json
from engine.parametric import TEMPLATES
from routes.projects import _get as get_project, compute_for

router = APIRouter(prefix="/api/ai", tags=["ai"])
TPL_TEXT = "\n".join(f"- {k}: {v['label']} (por defecto {v['defaults']['width']}×{v['defaults']['height']}×{v['defaults']['depth']} mm)" for k, v in TEMPLATES.items())
# Plantillas que se ofrecen a la IA según el tipo de espacio (igual que frontend/src/lib/spaceTypes.js).
SPACE_TEMPLATE_CATEGORIES = {"cocina": ["cocinas"], "habitacion": ["closets", "vestidores"], "bano": ["banos"],
                             "sala": ["bibliotecas", "entretenimiento"], "estudio": ["bibliotecas", "escritorios"]}


def tpl_text(category=None) -> str:
    """Lista de plantillas para el prompt, filtrada por categoría o tipo de espacio. Sin categoría: todas."""
    from routes.projects import space_type_for
    cats = SPACE_TEMPLATE_CATEGORIES.get(space_type_for(category)) if category else None
    items = [(k, v) for k, v in TEMPLATES.items() if not cats or v["category"] in cats or v["category"] == "personalizado"]
    return "\n".join(f"- {k}: {v['label']} (por defecto {v['defaults']['width']}×{v['defaults']['height']}×{v['defaults']['depth']} mm)" for k, v in items)
RULES = ("Eres el asistente técnico de ModelCut para carpinteros en Latinoamérica. {language} Responde SOLO con JSON válido. "
         "Nunca inventes medidas reales, precios, referencias comerciales ni disponibilidad de materiales. "
         "Si falta información, indícalo en 'missing_info' y formula preguntas concretas. Todas las medidas en milímetros. "
         "Las separaciones y ventilaciones de electrodomésticos deben verificarse con su fabricante. "
         "Las claves del JSON, los valores de type o param y las claves de plantilla se mantienen exactamente como se piden.")
# DEV-028c: idioma de los textos de la respuesta, según la interfaz del carpintero (`lang` en el cuerpo). Español por
# defecto; un valor desconocido usa el español. Las claves del JSON, los tipos y las claves de plantilla no cambian
# (el frontend las valida y las traduce al mostrarlas).
AI_LANGS = ("es", "en")
# Posición de los cajones (params.drawer_position del motor, autorizado 2026-11-26). Misma regla en ES y EN (igual que
# frontend/src/lib/aiPrompts.js, DRAWER_RULE). La IA solo propone el valor; el carpintero lo aplica y lo puede cambiar.
DRAWER_RULE = ("Posición de los cajones (gavetas): en clósets van abajo, a altura accesible (drawer_position \"bottom\"); en muebles "
               "bajos de cocina, arriba (\"top\"). Si el usuario pide expresamente otra posición, usa la que pide. En los demás casos "
               "omite drawer_position (se usa la posición predeterminada del módulo).")
# Requisito EXPLÍCITO del usuario sobre la posición de los cajones (lo detecta el navegador sin IA,
# frontend/src/lib/drawerPosition.js drawerIntent, y lo envía en body.requirements). Prevalece sobre DRAWER_RULE.
DRAWER_TEMPLATES = tuple(k for k, v in TEMPLATES.items() if v["defaults"].get("drawers"))
DRAWER_SYNONYMS = {"top": "top", "arriba": "top", "superior": "top", "alto": "top", "up": "top", "upper": "top",
                   "bottom": "bottom", "abajo": "bottom", "inferior": "bottom", "bajo": "bottom", "down": "bottom", "lower": "bottom"}


def drawer_requirement(body):
    """(posición global "top"|"bottom"|None, posiciones distintas por módulo: bool). Un valor desconocido se ignora."""
    req = body.get("requirements") if isinstance(body.get("requirements"), dict) else {}
    pos = req.get("drawer_position") if req.get("drawer_position") in ("top", "bottom") else None
    return pos, (req.get("drawer_mixed") is True and pos is None)


def requirement_text(pos, mixed) -> str:
    if pos:
        where = "arriba" if pos == "top" else "abajo"
        return (f"Requisito explícito del usuario, obligatorio en TODAS las propuestas aunque cambie la distribución: los cajones van "
                f"{where} (drawer_position \"{pos}\") en todos los módulos con cajones. Prevalece sobre la regla general de cajones.")
    if mixed:
        return ("El usuario pidió posiciones de cajones distintas según el módulo: respeta en cada módulo la que pidió e indica "
                "drawer_position en cada módulo con cajones.")
    return ""


def enforce_drawers(proposals, pos):
    """Normaliza drawer_position de la IA («arriba», «lower»… → top/bottom; desconocido: se quita) y, con un requisito
    global, lo aplica a los módulos con cajones que no lo cumplan. Anota en cada propuesta cuántos se corrigieron."""
    for p in proposals if isinstance(proposals, list) else []:
        if not isinstance(p, dict):
            continue
        corrected = 0
        for m in p.get("modules") if isinstance(p.get("modules"), list) else []:
            if not isinstance(m, dict):
                continue
            v = DRAWER_SYNONYMS.get(str(m.get("drawer_position") or "").strip().lower())
            if v:
                m["drawer_position"] = v
            else:
                m.pop("drawer_position", None)
            if pos and m.get("template") in DRAWER_TEMPLATES and m.get("drawer_position") != pos:
                m["drawer_position"] = pos
                corrected += 1
        if pos:
            p["requirements_check"] = {"drawer_position": pos, "corrected": corrected}
    return proposals


# Misma instrucción en los dos idiomas: solo cambia el idioma (la regla de claves está en RULES, común).
LANGUAGE_RULES = {
    "es": "Escribe SIEMPRE en español todos los textos para el usuario.",
    "en": "Escribe SIEMPRE en inglés todos los textos para el usuario.",
}
# Unidades del texto del carpintero, en español o en inglés (igual que frontend/src/lib/aiPrompts.js, UNITS_RULE).
UNITS_RULE = ("El texto puede estar en español o en inglés. Devuelve todas las medidas en milímetros (mm): "
              "1 m = 1000 mm y 1 cm = 10 mm. m = metro(s) = meter(s) = metre(s); cm = centímetro(s) = centimeter(s); "
              "mm = milímetro(s) = millimeter(s). El separador decimal puede ser coma o punto: «3,20 m» y «3.20 m» son 3200 mm. "
              "No conviertas números sin unidad: déjalos en null y pregunta la unidad en questions.")


def ai_lang(value) -> str:
    return value if value in AI_LANGS else "es"


def language_rule(value) -> str:
    return LANGUAGE_RULES[ai_lang(value)]


async def _ctx(user, lang=None):
    company = await db.companies.find_one({"id": user["company_id"]}, {"_id": 0})
    ai = company.get("prefs", {}).get("ai", {})
    lvl = {"principiante": "Explica con lenguaje sencillo y paso a paso.", "intermedio": "Explicaciones breves.", "experto": "Lenguaje técnico y conciso."}
    extra = f" Nivel del carpintero: {company.get('experience','intermedio')}. {lvl.get(company.get('experience'), '')} Prioridad: {ai.get('priority','funcionalidad')}."
    return company, RULES.format(language=language_rule(lang)) + extra


def _space_brief(sp):
    return {k: sp.get(k) for k in ("name", "type", "width", "height", "depth", "measurements_confirmed", "obstacles", "irregularities", "notes")} | {
        "modules": [{"id": m["id"], "template": m.get("template"), "name": m.get("name"), "x": m.get("x"), "params": m.get("params")} for m in sp.get("modules", [])]}


@router.get("/status")
async def ai_status(user=Depends(require_member)):
    """Diagnóstico sin secretos: si hay clave y conector para la IA del servidor (nunca devuelve claves)."""
    from ai.service import server_ai_status
    return server_ai_status()


@router.get("/hybrid-quota")
async def hybrid_quota(user=Depends(require_member)):
    company = await db.companies.find_one({"id": user["company_id"]}, {"_id": 0})
    from ai.service import _check_quota
    await _check_quota(company)
    return {"ok": True}


HYBRID_SOURCES = ("on_device", "in_cloud", "firebase_error", "firebase_timeout")


def hybrid_seconds(ms) -> float:
    """Tiempo de respuesta enviado por el navegador (ms) → segundos, acotado a 0–600. Un valor no numérico cuenta 0."""
    try:
        v = float(ms)
    except (TypeError, ValueError):
        return 0
    if v != v or v <= 0:  # NaN o negativo
        return 0
    return round(min(v / 1000, 600), 3)


@router.post("/hybrid-log")
async def hybrid_log(body: dict, user=Depends(require_member)):
    """Records client-side Firebase AI Logic calls (on_device / in_cloud) for cost metrics. No prompt content stored."""
    from core.db import new_id
    company = await db.companies.find_one({"id": user["company_id"]}, {"_id": 0, "id": 1, "country": 1, "plan_id": 1})
    if not company:
        raise HTTPException(400, "Empresa no encontrada")
    src = str(body.get("source", ""))
    # firebase_timeout (DEV-028c): Gemini Nano / Firebase superó el tiempo máximo y se usó el respaldo del servidor.
    if src not in HYBRID_SOURCES:
        raise HTTPException(400, "Origen no válido")
    task = str(body.get("task", ""))
    if task not in ("space", "interpret", "photo"):
        raise HTTPException(400, "Tarea no válida")
    err = body.get("error")
    await db.ai_usage.insert_one({"id": new_id(), "company_id": company["id"], "user_id": user["id"], "country": company.get("country"),
                                  "plan_id": company.get("plan_id", "free"), "task": f"hybrid:{task}",
                                  "provider": f"firebase:{src}", "model": str(body.get("model", ""))[:60], "ok": src in ("on_device", "in_cloud") and bool(body.get("ok")),
                                  "in_chars": 0, "out_chars": 0, "images": 0, "seconds": hybrid_seconds(body.get("ms")), "error": str(err)[:300] if err else None,
                                  "month": now_iso()[:7], "created_at": now_iso()})
    return {"ok": True}


@router.post("/interpret")
async def interpret(body: dict, user=Depends(require_member)):
    company, system = await _ctx(user, body.get("lang"))
    prompt = (f"El carpintero describe lo que necesita fabricar:\n\"{body.get('text','')}\"\nCategoría elegida: {body.get('category') or 'sin definir'}.\n"
              f"Plantillas disponibles:\n{tpl_text(body.get('category'))}\n"
              "Devuelve JSON: {\"summary\": str, \"needs\": [str], \"category\": str, \"spaces\": [{\"name\": str, \"type\": str}], "
              "\"modules\": [{\"space\": str, \"template\": <clave de plantilla>, \"name\": str, \"width\": int|null, \"reason\": str, \"drawer_position\": \"top|bottom\" (opcional)}], "
              f"\"missing_info\": [str], \"questions\": [str]}}. Usa width solo si el usuario dio medidas suficientes; si no, null. {DRAWER_RULE}")
    return parse_json(await run(company, user, "fast", system, prompt))


@router.post("/parse-space")
async def parse_space(body: dict, user=Depends(require_member)):
    company, system = await _ctx(user, body.get("lang"))
    prompt = (f"Estructura esta descripción del espacio dictada por el carpintero:\n\"{body.get('text','')}\"\n"
              "Devuelve JSON: {\"width\": num|null, \"height\": num|null, \"depth\": num|null, \"obstacles\": [{\"type\": \"columna|viga|ventana|puerta|toma|agua|desague|otro\", "
              "\"label\": str, \"x\": num|null, \"width\": num|null, \"y\": num|null, \"height\": num|null, \"depth\": num|null}], "
              "\"irregularities\": [str], \"missing_info\": [str], \"questions\": [str]}. x se mide desde la esquina izquierda; y, desde el suelo. "
              f"{UNITS_RULE} Solo usa valores dichos explícitamente; lo demás null.")
    return parse_json(await run(company, user, "fast", system, prompt))


@router.post("/analyze-photo")
async def analyze_photo(body: dict, user=Depends(require_member)):
    company, system = await _ctx(user, body.get("lang"))
    f = await db.files.find_one({"id": body.get("file_id"), "company_id": user["company_id"]})
    if not f or not f["mime"].startswith("image/"):
        raise HTTPException(400, "Imagen no encontrada")
    prompt = (f"Analiza esta fotografía de un espacio donde se instalará mobiliario. Nota del carpintero: {body.get('note','')}\n"
              "Devuelve JSON: {\"description\": str, \"features\": [str], \"suggested_obstacles\": [{\"type\": str, \"label\": str, \"position_hint\": str}], "
              "\"possible_issues\": [str], \"questions\": [str]}. NO estimes medidas numéricas: deben medirse en obra.")
    return parse_json(await run(company, user, "vision", system, prompt, [f["data"]]))


@router.post("/review")
async def review(body: dict, user=Depends(require_member)):
    company, system = await _ctx(user, body.get("lang"))
    p = await get_project(user, body["project_id"])
    c = await compute_for(p, company)
    brief = {"spaces": [_space_brief(s) for s in p["spaces"]], "engine_warnings": [w["msg"] for w in c["warnings"]]}
    prompt = ("Revisa este diseño (datos del motor paramétrico, deterministas) e identifica posibles problemas constructivos, ergonómicos o de instalación "
              f"y alternativas económicas. No recalcules medidas.\n{json.dumps(brief, ensure_ascii=False)}\n"
              "Devuelve JSON: {\"issues\": [{\"level\": \"info|warning|error\", \"module_id\": str|null, \"msg\": str}], \"suggestions\": [str], "
              "\"actions\": [{\"module_id\": str, \"param\": \"width|height|depth|doors|drawers|shelves|plinth|drawer_position\", \"value\": num (o \"top\"|\"bottom\" para drawer_position), \"reason\": str}]}. "
              f"{DRAWER_RULE}")
    return parse_json(await run(company, user, "fast", system, prompt))


@router.post("/assistant")
async def assistant(body: dict, user=Depends(require_member)):
    company, system = await _ctx(user, body.get("lang"))
    p = await get_project(user, body["project_id"])
    brief = [_space_brief(s) for s in p["spaces"]]
    prompt = (f"Contexto del proyecto: {json.dumps(brief, ensure_ascii=False)}\nPlantillas:\n{TPL_TEXT}\nMensaje del carpintero: \"{body.get('message','')}\"\n"
              "Devuelve JSON: {\"reply\": str (redacta en modo propuesta: 'Propongo…', nunca digas que ya hiciste cambios), \"actions\": [{\"type\": \"set_param\", \"module_id\": str, \"param\": str, \"value\": num, \"reason\": str} | "
              "{\"type\": \"add_module\", \"space_id\": str, \"template\": str, \"name\": str, \"width\": num|null, \"reason\": str} | "
              "{\"type\": \"remove_module\", \"module_id\": str, \"reason\": str}]}. Las acciones son propuestas que el usuario confirmará. "
              f"{DRAWER_RULE} Para cambiarla en un módulo existente usa set_param con param \"drawer_position\" y value \"top\" o \"bottom\"; "
              "en add_module puedes incluir \"drawer_position\".")
    return parse_json(await run(company, user, "fast", system, prompt))


@router.post("/proposals")
async def proposals(body: dict, user=Depends(require_member)):
    company, system = await _ctx(user, body.get("lang"))
    n = int(body.get("count") or company.get("prefs", {}).get("ai", {}).get("proposals", 3))
    plan = await db.plans.find_one({"id": company.get("plan_id", "free")}, {"_id": 0}) or {}
    n = max(1, min(n, 5))
    plimit = (plan.get("limits") or {}).get("ai_proposals_month")
    if plimit is not None:
        used = await db.ai_usage.count_documents({"company_id": company["id"], "month": now_iso()[:7], "task": "design", "ok": True})
        if used >= plimit:
            raise HTTPException(429, f"Has alcanzado {plimit} generaciones de propuestas de tu plan este mes. Puedes diseñar manualmente.")
    sp = body.get("space") or {}
    dpos, dmixed = drawer_requirement(body)
    images = []
    for fid in (body.get("photo_ids") or [])[:3]:
        f = await db.files.find_one({"id": fid, "company_id": user["company_id"]})
        if f and f["mime"].startswith("image/"):
            images.append(f["data"])
    prompt = (f"Genera {n} propuestas preliminares de mobiliario adaptadas a las necesidades reales (no siempre económica/almacenamiento/premium).\n"
              f"Espacio (medidas confirmadas por el carpintero cuando no son null): {json.dumps(sp, ensure_ascii=False)}\nNecesidades del cliente: {body.get('needs','')}\n"
              f"Plantillas:\n{TPL_TEXT}\nLos anchos de los módulos de una misma pared no deben superar el ancho del espacio. Si el ancho es null, usa anchos estándar y márcalo en missing_info.\n"
              "Devuelve JSON: {\"missing_info\": [str], \"questions\": [str], \"proposals\": [{\"key\": \"A\", \"title\": str, \"approach\": str, "
              "\"modules\": [{\"template\": str, \"name\": str, \"width\": int, \"wall\": \"A\", \"drawer_position\": \"top|bottom\" (opcional)}], \"materials_hint\": str, \"colors_hint\": str, "
              f"\"explanation\": str, \"pros\": [str], \"cons\": [str]}}]}}. {DRAWER_RULE} {requirement_text(dpos, dmixed)}".rstrip())
    data = parse_json(await run(company, user, "design", system, prompt, images))
    if isinstance(data, dict):
        enforce_drawers(data.get("proposals"), dpos)  # las tres propuestas cumplen el requisito explícito
    data["limit_note"] = None if (plan.get("limits") or {}).get("ai_proposals_month") is None else f"Plan {plan.get('name')}: {plan['limits']['ai_proposals_month']} propuestas/mes (provisional)"
    return data


@router.post("/refine")
async def refine(body: dict, user=Depends(require_member)):
    company, system = await _ctx(user, body.get("lang"))
    dpos, dmixed = drawer_requirement(body)
    prompt = (f"Propuestas actuales: {json.dumps(body.get('proposals', []), ensure_ascii=False)}\nInstrucción del carpintero: \"{body.get('instruction','')}\"\n"
              f"Plantillas:\n{TPL_TEXT}\nCombina/ajusta y devuelve UNA propuesta con el mismo formato JSON de propuesta (key, title, approach, modules, materials_hint, "
              "colors_hint, explanation, pros, cons; cada módulo puede llevar \"drawer_position\": \"top|bottom\") más \"changes\": [str] "
              f"describiendo qué cambió respecto a las originales. {DRAWER_RULE} {requirement_text(dpos, dmixed)}".rstrip())
    data = parse_json(await run(company, user, "design", system, prompt))
    if isinstance(data, dict):
        enforce_drawers([data], dpos)  # la propuesta combinada también cumple el requisito explícito
    return data


@router.post("/quote-text")
async def quote_text(body: dict, user=Depends(require_member)):
    company, system = await _ctx(user, body.get("lang"))
    p = await get_project(user, body["project_id"])
    prompt = (f"Redacta una descripción comercial breve (máx. 90 palabras), profesional y cálida, para la cotización de este proyecto de mobiliario. "
              f"No menciones precios ni datos personales.\nProyecto: {p['name']}. {json.dumps([_space_brief(s) for s in p['spaces']], ensure_ascii=False)[:3000]}\n"
              "Devuelve JSON: {\"text\": str}")
    return parse_json(await run(company, user, "fast", system, prompt))
