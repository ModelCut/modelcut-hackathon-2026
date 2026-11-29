"""DEV-028c: la IA del servidor responde en el idioma de la interfaz (`lang` en el cuerpo; español por defecto).

Solo cambia la instrucción de idioma del prompt: claves del JSON, tipos y claves de plantilla siguen igual.
Sin MongoDB, proveedor de IA ni credenciales: se sustituyen por dobles en memoria.
"""
import asyncio
import importlib.util
import sys
import types
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


class _Router:
    def __init__(self, *a, **k):
        pass

    def _deco(self, *a, **k):
        return lambda f: f
    get = post = put = delete = _deco


class _HTTPException(Exception):
    def __init__(self, status_code, detail=None):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail


class _Coll:
    def __init__(self, docs):
        self.docs = docs

    async def find_one(self, q, proj=None):
        return next((d for d in self.docs if all(d.get(k) == v for k, v in q.items())), None)

    async def insert_one(self, doc):
        self.docs.append(doc)


COMPANY = {"id": "co", "experience": "intermedio", "prefs": {"ai": {"priority": "funcionalidad"}}, "plan_id": "free"}
CALLS = []


def _load():
    db = types.SimpleNamespace(companies=_Coll([COMPANY]), files=_Coll([]), plans=_Coll([]), ai_usage=_Coll([]))

    async def run(company, user, task, system, prompt, images=None):
        CALLS.append({"task": task, "system": system, "prompt": prompt})
        return "{}"

    async def get_project(user, pid):
        return {"id": pid, "name": "Cocina ficticia", "spaces": [{"name": "Cocina", "modules": []}]}

    async def compute_for(p, company):
        return {"warnings": []}

    stubs = {
        "fastapi": types.SimpleNamespace(APIRouter=_Router, Depends=lambda *a, **k: None, HTTPException=_HTTPException),
        "core": types.ModuleType("core"),
        "core.db": types.SimpleNamespace(db=db, now_iso=lambda: "2026-11-25T00:00:00+00:00"),
        "core.security": types.SimpleNamespace(require_member=None),
        "ai": types.ModuleType("ai"),
        "ai.service": types.SimpleNamespace(run=run, parse_json=lambda s: {}),
        "routes": types.ModuleType("routes"),
        "routes.projects": types.SimpleNamespace(_get=get_project, compute_for=compute_for, space_type_for=lambda c: "cocina"),
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location("ai_routes_under_test", BACKEND / "routes" / "ai.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return mod, stubs["routes.projects"], db


R, PROJECTS_STUB, DB = _load()


@pytest.fixture(autouse=True)
def _projects_stub(monkeypatch):
    # tpl_text importa routes.projects al llamarse: se usa el doble solo durante cada prueba (el real necesita MongoDB).
    monkeypatch.setitem(sys.modules, "routes.projects", PROJECTS_STUB)
USER = {"id": "u1", "company_id": "co"}


@pytest.mark.parametrize("value", [None, "", "es", "fr", 5, "EN"])
def test_espanol_por_defecto(value):
    assert R.ai_lang(value) == "es"
    assert R.language_rule(value) == "Escribe SIEMPRE en español todos los textos para el usuario."


def test_ingles():
    assert R.ai_lang("en") == "en"
    assert R.language_rule("en") == "Escribe SIEMPRE en inglés todos los textos para el usuario."


def test_instrucciones_iguales_salvo_el_idioma():
    # DEV-028c: ES y EN solo se diferencian en el nombre del idioma; la regla de claves es común (RULES).
    es, en = R.language_rule("es"), R.language_rule("en")
    assert es.replace("español", "X") == en.replace("inglés", "X")
    assert "claves de plantilla" in R.RULES


@pytest.mark.parametrize("lang", ["es", "en"])
@pytest.mark.parametrize("text", ["La pared mide 3,20 metros", "The wall is 3.20 meters wide"])
def test_parse_space_unidades_de_ambos_idiomas(lang, text):
    # Las cuatro combinaciones de idioma de interfaz y de texto llevan la misma regla de unidades.
    CALLS.clear()
    asyncio.run(R.parse_space({"text": text, "lang": lang}, user=USER))
    prompt = CALLS[-1]["prompt"]
    assert R.UNITS_RULE in prompt and text in prompt
    assert "1 m = 1000 mm" in prompt and "meter(s)" in prompt and "«3.20 m» son 3200 mm" in prompt


@pytest.mark.parametrize("ms, seconds", [(1234, 1.234), ("2500", 2.5), (None, 0), ("x", 0), (-5, 0), (10 ** 9, 600)])
def test_hybrid_seconds(ms, seconds):
    assert R.hybrid_seconds(ms) == seconds


@pytest.mark.parametrize("source, ok", [("on_device", True), ("in_cloud", True), ("firebase_error", False), ("firebase_timeout", False)])
def test_hybrid_log_registra_tiempo_por_proveedor(monkeypatch, source, ok):
    monkeypatch.setitem(sys.modules, "core.db", types.SimpleNamespace(db=DB, new_id=lambda: "id1", now_iso=lambda: "2026-11-25T00:00:00+00:00"))
    DB.ai_usage.docs.clear()
    asyncio.run(R.hybrid_log({"task": "space", "source": source, "ok": True, "model": "m", "ms": 21000}, user=USER))
    doc = DB.ai_usage.docs[-1]
    assert doc["provider"] == f"firebase:{source}" and doc["seconds"] == 21.0 and doc["ok"] is ok
    assert "text" not in doc and "prompt" not in doc  # sin contenido


def test_hybrid_log_origen_no_valido(monkeypatch):
    monkeypatch.setitem(sys.modules, "core.db", types.SimpleNamespace(db=DB, new_id=lambda: "id1", now_iso=lambda: "x"))
    with pytest.raises(R.HTTPException) as e:
        asyncio.run(R.hybrid_log({"task": "space", "source": "otro"}, user=USER))
    assert e.value.status_code == 400


ENDPOINTS = [
    ("interpret", {"text": "cocina de 3 m", "category": "cocinas"}),
    ("parse_space", {"text": "la pared mide 3 m"}),
    ("review", {"project_id": "p1"}),
    ("assistant", {"project_id": "p1", "message": "más ancho"}),
    ("proposals", {"space": {}, "needs": "cocina", "count": 2}),
    ("refine", {"proposals": [], "instruction": "combina"}),
    ("quote_text", {"project_id": "p1"}),
]


@pytest.mark.parametrize("name, body", ENDPOINTS, ids=[e[0] for e in ENDPOINTS])
def test_cada_endpoint_usa_el_idioma_pedido(name, body):
    for lang, expected, absent in (("en", "inglés", "SIEMPRE en español"), (None, "SIEMPRE en español", "en inglés todos")):
        CALLS.clear()
        asyncio.run(getattr(R, name)({**body, **({"lang": lang} if lang else {})}, user=USER))
        system = CALLS[-1]["system"]
        assert expected in system and absent not in system, (name, lang, system)
        assert "{language}" not in system
        assert "Responde SOLO con JSON válido" in system  # el resto de las reglas no cambia


# ---------------------------------------------------------------- posición de cajones pedida expresamente
@pytest.mark.parametrize("lang", ["es", "en"])
def test_requisito_explicito_en_el_prompt_de_propuestas_y_combinar(lang):
    for name, body in (("proposals", {"space": {}, "needs": "clóset", "count": 3}), ("refine", {"proposals": [], "instruction": "combina"})):
        CALLS.clear()
        asyncio.run(getattr(R, name)({**body, "lang": lang, "requirements": {"drawer_position": "top"}}, user=USER))
        prompt = CALLS[-1]["prompt"]
        assert "obligatorio en TODAS las propuestas" in prompt and 'drawer_position "top"' in prompt and "Prevalece" in prompt, name
        CALLS.clear()
        asyncio.run(getattr(R, name)({**body, "lang": lang}, user=USER))  # sin requisito: solo la regla general
        assert "obligatorio en TODAS" not in CALLS[-1]["prompt"] and R.DRAWER_RULE in CALLS[-1]["prompt"]


def test_requisito_desconocido_o_por_modulo():
    assert R.drawer_requirement({"requirements": {"drawer_position": "arriba"}}) == (None, False)
    assert R.drawer_requirement({}) == (None, False)
    assert R.drawer_requirement({"requirements": {"drawer_mixed": True}}) == (None, True)
    assert "distintas según el módulo" in R.requirement_text(None, True)
    assert R.requirement_text(None, False) == ""


def test_las_tres_propuestas_cumplen_el_requisito(monkeypatch):
    ai_data = {"proposals": [
        {"key": "A", "modules": [{"template": "closet", "drawer_position": "bottom"}, {"template": "base"}]},
        {"key": "B", "modules": [{"template": "closet"}, {"template": "floating", "drawer_position": "Arriba"}]},
        {"key": "C", "modules": [{"template": "closet", "drawer_position": "superior"}, {"template": "shoe", "drawer_position": "x"}]}]}
    monkeypatch.setattr(R, "parse_json", lambda s: __import__("copy").deepcopy(ai_data))
    out = asyncio.run(R.proposals({"space": {}, "needs": "gavetas arriba", "requirements": {"drawer_position": "top"}}, user=USER))
    got = [[m.get("drawer_position") for m in p["modules"]] for p in out["proposals"]]
    assert got == [["top", None], ["top", "top"], ["top", None]]  # base y zapatero sin cajones: sin posición
    assert [p["requirements_check"]["corrected"] for p in out["proposals"]] == [1, 1, 0]
    # Sin requisito: solo se normaliza lo que trajo la IA; nada se fuerza
    out = asyncio.run(R.proposals({"space": {}, "needs": "clóset"}, user=USER))
    assert [[m.get("drawer_position") for m in p["modules"]] for p in out["proposals"]] == [["bottom", None], [None, "top"], ["top", None]]
    assert all("requirements_check" not in p for p in out["proposals"])


def test_combinar_cumple_el_requisito(monkeypatch):
    monkeypatch.setattr(R, "parse_json", lambda s: {"key": "R", "modules": [{"template": "closet", "drawer_position": "top"}]})
    out = asyncio.run(R.refine({"proposals": [], "instruction": "x", "requirements": {"drawer_position": "bottom"}}, user=USER))
    assert out["modules"][0]["drawer_position"] == "bottom" and out["requirements_check"]["corrected"] == 1
