"""Paso 1.6, corrección aislada: valores null o inválidos en las reglas de módulo y empresa.

Antes: vaciar un campo numérico en la interfaz guardaba null; el motor fallaba con TypeError y el proyecto (o todos
los de la empresa) dejaba de abrirse. Ahora:
- null = sin ajuste: se hereda el valor de la capa anterior (módulo > empresa > perfil > motor), al guardar y al
  calcular datos ya guardados;
- un valor inválido se rechaza al guardar (400, sin guardar nada) y, si ya estaba guardado, se ignora con un error de
  fabricación visible, sin impedir abrir el proyecto;
- con reglas válidas el resultado es idéntico (foto golden).
Datos ficticios; sin MongoDB, FastAPI ni credenciales (sustitutos en memoria).
"""
import copy
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import GOLDEN_FILE, PROJECT_CASES, project_snapshot  # noqa: E402
from engine.calc_profiles import NEW_PROJECT_PROFILE  # noqa: E402
from engine.rule_values import NUMERIC_RULES, clean_rules  # noqa: E402
from test_calc_profile import USER, _DB, _HTTPException, _Router, _load_project_routes, run  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
GOLDEN = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
KEYS = ("edge_gap", "door_gap", "groove_depth", "back_inset")
PROFILES = (None, NEW_PROJECT_PROFILE)


def with_profile(project, profile):
    p = copy.deepcopy(project)
    p.pop("calc_profile", None)
    if profile:
        p["calc_profile"] = profile
    return p


def with_module_rules(project, rules, index=0):
    p = copy.deepcopy(project)
    p["spaces"][0]["modules"][index]["rules"] = rules
    return p


def with_company_rules(prefs, rules):
    p = copy.deepcopy(prefs)
    p["rules"] = rules
    return p


def errors(snap):
    return [w for w in snap["warnings"] if w["level"] == "error"]


# ---------------------------------------------------------------- clean_rules

def test_clean_rules_null_y_vacio_son_sin_ajuste():
    assert clean_rules({"edge_gap": None, "door_gap": "", "groove_depth": "  ", "assembly": None}) == ({}, [])
    assert clean_rules(None) == ({}, [])


def test_clean_rules_conserva_valores_validos_sin_cambiarlos():
    rules = {"edge_gap": 2, "door_gap": 2.5, "groove_depth": 0, "assembly": "over", "edge_deduct_cut": True, "front_gaps": "uniform"}
    out, errs = clean_rules(rules)
    assert out == rules and errs == []
    assert type(out["edge_gap"]) is int and type(out["door_gap"]) is float


def test_clean_rules_convierte_numeros_escritos_como_texto():
    assert clean_rules({"edge_gap": "2", "door_gap": "1,5"}) == ({"edge_gap": 2.0, "door_gap": 1.5}, [])


@pytest.mark.parametrize("bad", ["abc", True, False, -1, -0.5, float("nan"), float("inf"), [], {}])
def test_clean_rules_rechaza_valores_invalidos(bad):
    out, errs = clean_rules({"edge_gap": bad, "door_gap": 3})
    assert out == {"door_gap": 3}
    assert len(errs) == 1 and "Holgura perimetral" in errs[0]


def test_clean_rules_formato_invalido():
    assert clean_rules("no es un objeto") == ({}, ["Las reglas constructivas no tienen un formato válido."])


def test_las_cuatro_reglas_del_diagnostico_son_numericas():
    assert set(KEYS) <= set(NUMERIC_RULES)


# ---------------------------------------------------------------- cálculo: null en módulo y empresa

@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("key", KEYS)
def test_null_en_modulo_se_hereda(key, profile):
    project, prefs = PROJECT_CASES["cocina"]
    base = project_snapshot(with_module_rules(with_profile(project, profile), {"shelf_setback": 25}), prefs)
    snap = project_snapshot(with_module_rules(with_profile(project, profile), {"shelf_setback": 25, key: None}), prefs)
    assert snap == base  # el null no cambia nada: el módulo hereda de la empresa / perfil
    assert not errors(snap)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("key", KEYS)
def test_null_en_empresa_se_hereda(key, profile):
    project, prefs = PROJECT_CASES["cocina"]
    base = project_snapshot(with_profile(project, profile), with_company_rules(prefs, {"shelf_setback": 25}))
    snap = project_snapshot(with_profile(project, profile), with_company_rules(prefs, {"shelf_setback": 25, key: None}))
    assert snap == base
    assert not errors(snap)


def test_null_en_modulo_hereda_el_valor_de_la_empresa():
    project, prefs = PROJECT_CASES["cocina"]
    company = with_company_rules(prefs, {"edge_gap": 2.5})
    door = lambda s: next(p for p in s["parts"] if p["id"] == "c1-door")  # noqa: E731
    a = project_snapshot(with_module_rules(with_profile(project, NEW_PROJECT_PROFILE), {"edge_gap": None}), company)
    b = project_snapshot(with_profile(project, NEW_PROJECT_PROFILE), company)
    assert door(a) == door(b) and door(a)["length"] == 870 - 100 - 2 * 2.5


def test_null_en_empresa_hereda_el_valor_del_perfil():
    project, prefs = PROJECT_CASES["cocina"]
    back = lambda s: next(p for p in s["parts"] if p["id"] == "c1-back")  # noqa: E731
    snap = project_snapshot(with_profile(project, NEW_PROJECT_PROFILE), with_company_rules(prefs, {"groove_depth": None, "back_inset": None}))
    ref = project_snapshot(with_profile(project, NEW_PROJECT_PROFILE), prefs)
    assert back(snap) == back(ref)
    assert back(snap)["boxes"][0][2] == 15  # back_inset del perfil ref-2026-11


def test_valor_invalido_ya_guardado_no_impide_calcular():
    project, prefs = PROJECT_CASES["cocina"]
    snap = project_snapshot(with_module_rules(with_profile(project, None), {"edge_gap": "abc"}), prefs)
    errs = errors(snap)
    assert [e["code"] for e in errs] == ["rule_invalid"] and errs[0]["module_id"] == "c1"
    assert snap["fabricable"] is False
    snap = project_snapshot(with_profile(project, None), with_company_rules(prefs, {"groove_depth": -4}))
    assert [e["code"] for e in errors(snap)] == ["rule_invalid"]


def test_el_proyecto_recibido_no_se_modifica():
    project, prefs = PROJECT_CASES["cocina"]
    p = with_module_rules(project, {"edge_gap": None})
    before = copy.deepcopy(p)
    project_snapshot(p, prefs)
    assert p == before


@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_proyectos_antiguos_identicos_a_la_foto(name):
    project, prefs = PROJECT_CASES[name]
    assert project_snapshot(with_profile(project, None), prefs) == GOLDEN["projects"][name]


# ---------------------------------------------------------------- rutas de proyectos (guardar y previsualizar)

def _project_with_module(routes, db, rules):
    doc = run(routes.create_project({"name": "P"}, USER))
    space = copy.deepcopy(db.projects.docs[0]["spaces"][0])
    space["modules"] = [{"id": "m1", "name": "Bajo", "template": "base", "params": {}, "rules": rules}]
    return doc, [space]


@pytest.mark.parametrize("key", KEYS)
def test_put_guarda_null_como_sin_ajuste(key):
    routes, db = _load_project_routes()
    doc, spaces = _project_with_module(routes, db, {key: None, "door_gap": 2} if key != "door_gap" else {key: None, "edge_gap": 2})
    res = run(routes.update_project(doc["id"], {"spaces": spaces, "base_version": 1}, USER))
    saved = db.projects.docs[0]["spaces"][0]["modules"][0]["rules"]
    assert key not in saved and len(saved) == 1
    assert res["compute"]["parts"]  # se calcula
    again = run(routes.get_project(doc["id"], USER))  # y se vuelve a abrir
    assert again["compute"]["parts"]


def test_put_rechaza_valor_invalido_sin_guardar():
    routes, db = _load_project_routes()
    doc, spaces = _project_with_module(routes, db, {"edge_gap": -2})
    with pytest.raises(_HTTPException) as e:
        run(routes.update_project(doc["id"], {"spaces": spaces, "base_version": 1}, USER))
    assert e.value.status_code == 400 and "Bajo" in e.value.detail and "negativo" in e.value.detail
    assert db.projects.docs[0]["version"] == 1 and not db.project_versions.docs  # no se guardó nada


def test_vista_previa_y_creacion_limpian_null():
    routes, db = _load_project_routes()
    doc, spaces = _project_with_module(routes, db, {"edge_gap": None, "groove_depth": None})
    prev = run(routes.preview_project(doc["id"], {"spaces": spaces}, USER))
    assert prev["parts"]
    with pytest.raises(_HTTPException):
        run(routes.preview_project(doc["id"], {"spaces": _project_with_module(routes, db, {"door_gap": "x"})[1]}, USER))
    created = run(routes.create_project({"name": "Q", "spaces": spaces}, USER))
    assert created["spaces"][0]["modules"][0]["rules"] == {}


def test_proyecto_ya_guardado_con_null_se_abre():
    """Proyectos guardados antes de esta corrección con un null: se calculan y se abren."""
    routes, db = _load_project_routes()
    db.projects.docs.append({"id": "prj_null", "company_id": "co", "name": "Con null", "version": 2, "spaces": [
        {"id": "s", "measurements_confirmed": True, "modules": [
            {"id": "m1", "name": "Bajo", "template": "base", "params": {}, "rules": {k: None for k in KEYS}}]}]})
    res = run(routes.get_project("prj_null", USER))
    assert res["compute"]["parts"]
    assert not [w for w in res["compute"]["warnings"] if w["code"] == "rule_invalid"]  # (el catálogo vacío da otros avisos)


# ---------------------------------------------------------------- ruta de empresa

def _load_core_routes():
    db = _DB()
    # DEV-029b: core_routes importa core.files (validación de archivos, sin base de datos). Se carga el módulo real antes de
    # sustituir el paquete `core`, para no depender del orden en que se ejecutan las pruebas.
    files_mod = sys.modules.get("core.files") or importlib.import_module("core.files")
    stubs = {
        "core.files": files_mod,
        "fastapi": types.SimpleNamespace(APIRouter=_Router, Depends=lambda *a, **k: None, HTTPException=_HTTPException,
                                         UploadFile=object, File=lambda *a, **k: None),
        "fastapi.responses": types.SimpleNamespace(Response=object),
        "core": types.ModuleType("core"),
        "core.db": types.SimpleNamespace(db=db, now_iso=lambda: "2026-11-22T00:00:00+00:00", new_id=lambda p="": f"{p}1",
                                         clean=lambda d: {k: v for k, v in d.items() if k != "_id"} if d else d,
                                         audit=lambda *a, **k: None),
        "core.security": types.SimpleNamespace(require_member=None, get_current_user=None),
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location("core_routes_under_test", BACKEND / "routes" / "core_routes.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    db.companies.docs.append({"id": "co", "name": "Empresa", "prefs": {"rules": {"door_gap": 2}, "plinth_height": 100}})
    return mod, db


@pytest.mark.parametrize("key", KEYS)
def test_empresa_guarda_null_como_sin_ajuste(key):
    routes, db = _load_core_routes()
    run(routes.update_company({"prefs": {"rules": {key: None, "assembly": "between"}, "plinth_height": 90}}, USER))
    prefs = db.companies.docs[0]["prefs"]
    assert prefs["rules"] == {"assembly": "between"} and prefs["plinth_height"] == 90


def test_empresa_rechaza_valor_invalido_sin_guardar():
    routes, db = _load_core_routes()
    with pytest.raises(_HTTPException) as e:
        run(routes.update_company({"name": "Otro", "prefs": {"rules": {"edge_gap": "abc"}}}, USER))
    assert e.value.status_code == 400 and "Holgura perimetral" in e.value.detail
    assert db.companies.docs[0]["name"] == "Empresa" and db.companies.docs[0]["prefs"]["rules"] == {"door_gap": 2}


def test_empresa_sin_reglas_en_la_peticion_no_se_toca():
    routes, db = _load_core_routes()
    run(routes.update_company({"name": "Nuevo nombre"}, USER))
    assert db.companies.docs[0]["prefs"]["rules"] == {"door_gap": 2}
