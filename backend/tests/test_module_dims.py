"""Fase 2, punto 1: medidas obligatorias del módulo (ancho, alto, fondo).

Antes: vaciar una de estas medidas en la interfaz guardaba null; el motor fallaba con TypeError y el proyecto dejaba
de abrirse. Ahora:
- al guardar (PUT/POST /projects, /preview), null, vacío, texto no numérico, 0 o negativo se rechazan con 400 y no se
  guarda nada;
- un proyecto ya guardado con una medida inutilizable se abre: ese módulo no se calcula y aparece el error
  module_dims_missing (con su módulo, para seleccionarlo y corregirlo). No se inventa ninguna medida;
- con medidas válidas el resultado no cambia (foto golden).
Datos ficticios; sin MongoDB, FastAPI ni credenciales (sustitutos en memoria).
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import GOLDEN_FILE, PROJECT_CASES, project_snapshot  # noqa: E402
from engine.calc_profiles import NEW_PROJECT_PROFILE  # noqa: E402
from engine.rule_values import clean_dims, unusable_dims  # noqa: E402
from test_calc_profile import USER, _HTTPException, _load_project_routes, run  # noqa: E402

GOLDEN = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
DIMS = ("width", "height", "depth")


# ---------------------------------------------------------------- clean_dims / unusable_dims

def test_medidas_validas_sin_cambios():
    params = {"width": 600, "height": 870.5, "depth": 560, "doors": 2, "plinth": None}
    out, errs = clean_dims(params)
    assert out == params and errs == [] and out is not params


def test_medidas_ausentes_usan_la_plantilla():
    assert clean_dims({"doors": 1}) == ({"doors": 1}, [])
    assert clean_dims(None) == ({}, [])


def test_numeros_como_texto_se_convierten():
    assert clean_dims({"width": "600", "height": "870,5"}) == ({"width": 600.0, "height": 870.5}, [])


@pytest.mark.parametrize("bad, fragment", [(None, "obligatorio"), ("", "obligatorio"), ("  ", "obligatorio"),
                                           ("abc", "número"), (True, "número"), (float("nan"), "número"),
                                           (float("inf"), "número"), ([], "número"), (0, "mayor que 0"), (-600, "mayor que 0")])
@pytest.mark.parametrize("key, label", [("width", "Ancho"), ("height", "Alto"), ("depth", "Fondo")])
def test_medidas_invalidas_son_error(key, label, bad, fragment):
    out, errs = clean_dims({key: bad, "doors": 2})
    assert len(errs) == 1 and label in errs[0] and fragment in errs[0]


def test_otros_parametros_no_se_validan_aqui():
    assert clean_dims({"plinth": None, "elevation": "", "shelves": None}) == ({"plinth": None, "elevation": "", "shelves": None}, [])


def test_formato_invalido():
    assert clean_dims("x")[1] == ["Las medidas del mueble no tienen un formato válido."]


def test_unusable_dims():
    assert unusable_dims({"width": 600, "height": "870", "depth": 0}) == []  # 0 lo informa el motor (too_small)
    assert unusable_dims({"width": None, "height": "abc", "depth": 560}) == ["Ancho", "Alto"]


# ---------------------------------------------------------------- cálculo de proyectos ya guardados (recuperación)

def _cocina(profile, **c1_params):
    project, prefs = PROJECT_CASES["cocina"]
    p = copy.deepcopy(project)
    p.pop("calc_profile", None)
    if profile:
        p["calc_profile"] = profile
    p["spaces"][0]["modules"][0]["params"].update(c1_params)
    return project_snapshot(p, prefs)


@pytest.mark.parametrize("profile", [None, NEW_PROJECT_PROFILE])
@pytest.mark.parametrize("key", DIMS)
def test_proyecto_guardado_con_medida_nula_se_calcula_sin_ese_modulo(key, profile):
    s = _cocina(profile, **{key: None})
    errs = [w for w in s["warnings"] if w["code"] == "module_dims_missing"]
    assert len(errs) == 1 and errs[0]["level"] == "error" and errs[0]["module_id"] == "c1"
    assert s["fabricable"] is False
    assert "c1" not in {m["id"] for m in s["modules"]}
    assert not [p for p in s["parts"] if p["module_id"] == "c1"]  # ninguna pieza inventada
    # Los demás módulos se calculan igual que en la foto (proyecto sin perfil)
    if profile is None:
        golden = {p["id"]: p for p in GOLDEN["projects"]["cocina"]["parts"] if p["module_id"] != "c1"}
        assert {p["id"]: p for p in s["parts"]} == golden


def test_medida_como_texto_no_numerico_guardada():
    s = _cocina(NEW_PROJECT_PROFILE, width="abc")
    assert "module_dims_missing" in [w["code"] for w in s["warnings"]]


def test_medida_cero_conserva_el_error_del_motor():
    s = _cocina(None, width=0)
    codes = [w["code"] for w in s["warnings"]]
    assert "too_small" in codes and "module_dims_missing" not in codes


@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_proyectos_validos_identicos_a_la_foto(name):
    project, prefs = PROJECT_CASES[name]
    p = copy.deepcopy(project)
    p.pop("calc_profile", None)
    assert project_snapshot(p, prefs) == GOLDEN["projects"][name]


# ---------------------------------------------------------------- rutas: guardar, previsualizar, crear, abrir

def _project_with_module(routes, db, params):
    doc = run(routes.create_project({"name": "P"}, USER))
    space = copy.deepcopy(db.projects.docs[0]["spaces"][0])
    space["modules"] = [{"id": "m1", "name": "Bajo", "template": "base", "params": params}]
    return doc, [space]


@pytest.mark.parametrize("key", DIMS)
@pytest.mark.parametrize("bad", [None, "", "abc", 0, -1])
def test_put_rechaza_medida_invalida_sin_guardar(key, bad):
    routes, db = _load_project_routes()
    doc, spaces = _project_with_module(routes, db, {"width": 600, "height": 870, "depth": 560, key: bad})
    with pytest.raises(_HTTPException) as e:
        run(routes.update_project(doc["id"], {"spaces": spaces, "base_version": 1}, USER))
    assert e.value.status_code == 400 and "Bajo" in e.value.detail
    assert db.projects.docs[0]["version"] == 1 and not db.project_versions.docs  # no se guardó nada


def test_put_guarda_medidas_validas_y_convierte_texto():
    routes, db = _load_project_routes()
    doc, spaces = _project_with_module(routes, db, {"width": "600", "height": 870, "depth": 560})
    res = run(routes.update_project(doc["id"], {"spaces": spaces, "base_version": 1}, USER))
    assert db.projects.docs[0]["spaces"][0]["modules"][0]["params"]["width"] == 600.0
    assert res["compute"]["modules"][0]["outer"]["width"] == 600


def test_preview_y_creacion_rechazan_medida_nula():
    routes, db = _load_project_routes()
    doc, spaces = _project_with_module(routes, db, {"width": None})
    with pytest.raises(_HTTPException):
        run(routes.preview_project(doc["id"], {"spaces": spaces}, USER))
    with pytest.raises(_HTTPException):
        run(routes.create_project({"name": "Q", "spaces": spaces}, USER))
    assert len(db.projects.docs) == 1


def test_errores_de_medidas_y_reglas_juntos():
    routes, db = _load_project_routes()
    doc, spaces = _project_with_module(routes, db, {"width": None})
    spaces[0]["modules"][0]["rules"] = {"edge_gap": -1}
    with pytest.raises(_HTTPException) as e:
        run(routes.update_project(doc["id"], {"spaces": spaces, "base_version": 1}, USER))
    assert "Ancho" in e.value.detail and "Holgura perimetral" in e.value.detail


def test_proyecto_ya_guardado_con_null_se_abre_y_se_recupera():
    """Recuperación: el proyecto se abre con el error del módulo y, al escribir la medida, vuelve a calcularse."""
    routes, db = _load_project_routes()
    db.projects.docs.append({"id": "prj_roto", "company_id": "co", "name": "Roto", "version": 4, "calc_profile": NEW_PROJECT_PROFILE,
                             "spaces": [{"id": "s", "measurements_confirmed": True, "modules": [
                                 {"id": "m1", "name": "Bajo", "template": "base", "params": {"width": None, "height": 870, "depth": 560}},
                                 {"id": "m2", "name": "Alto", "template": "wall", "x": 600, "params": {}}]}]})
    res = run(routes.get_project("prj_roto", USER))
    assert res["project"]["spaces"][0]["modules"][0]["params"]["width"] is None  # no se inventa ni se guarda nada
    err = [w for w in res["compute"]["warnings"] if w["code"] == "module_dims_missing"]
    assert len(err) == 1 and err[0]["module_id"] == "m1"
    assert [m["id"] for m in res["compute"]["modules"]] == ["m2"]
    spaces = copy.deepcopy(res["project"]["spaces"])
    spaces[0]["modules"][0]["params"]["width"] = 600
    fixed = run(routes.update_project("prj_roto", {"spaces": spaces, "base_version": 4}, USER))
    assert not [w for w in fixed["compute"]["warnings"] if w["code"] == "module_dims_missing"]
    assert [m["id"] for m in fixed["compute"]["modules"]] == ["m1", "m2"]
