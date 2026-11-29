"""DEV-021: conflicto de versiones al guardar un proyecto (PUT /projects/{id}), lado servidor.

El editor (frontend/src/lib/saveController.js) depende de este contrato:
- base_version menor que la versión guardada y sin force: 409 y no se guarda nada;
- force (solo tras confirmación explícita del usuario): se guarda, y la versión que se sobrescribe queda antes en
  project_versions (recuperable);
- después de resolver, los guardados siguen con normalidad.
Datos ficticios; sin MongoDB, FastAPI ni credenciales (sustitutos en memoria).
"""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_calc_profile import USER, _HTTPException, _load_project_routes, run  # noqa: E402


def setup():
    routes, db = _load_project_routes()
    doc = run(routes.create_project({"name": "Original"}, USER))
    return routes, db, doc["id"]


def put(routes, pid, **body):
    return run(routes.update_project(pid, body, USER))


def test_edicion_simultanea_el_desfasado_recibe_409_sin_guardar():
    routes, db, pid = setup()
    a = put(routes, pid, name="Desde A", base_version=1)  # dispositivo A: 1 -> 2
    assert a["project"]["version"] == 2
    with pytest.raises(_HTTPException) as e:
        put(routes, pid, name="Desde B", base_version=1)  # dispositivo B sigue en la 1
    assert e.value.status_code == 409
    assert db.projects.docs[0]["name"] == "Desde A" and db.projects.docs[0]["version"] == 2
    assert len(db.project_versions.docs) == 1  # solo la del guardado de A


def test_force_guarda_y_conserva_la_version_sobrescrita():
    routes, db, pid = setup()
    put(routes, pid, name="Desde A", base_version=1)
    res = put(routes, pid, name="Desde B", base_version=1, force=True)  # tras confirmación explícita
    assert res["project"]["name"] == "Desde B" and res["project"]["version"] == 3
    snaps = [v["snapshot"]["name"] for v in db.project_versions.docs]
    assert snaps[-1] == "Desde A"  # la versión de A sigue recuperable


def test_despues_de_resolver_los_guardados_continuan():
    routes, db, pid = setup()
    put(routes, pid, name="A", base_version=1)
    v = put(routes, pid, name="B", base_version=1, force=True)["project"]["version"]
    v2 = put(routes, pid, name="B2", base_version=v)["project"]["version"]
    v3 = put(routes, pid, name="B3", base_version=v2)["project"]["version"]
    assert (v, v2, v3) == (3, 4, 5) and db.projects.docs[0]["name"] == "B3"


def test_recargar_la_version_del_servidor_y_seguir():
    routes, db, pid = setup()
    put(routes, pid, name="A", base_version=1)
    server = run(routes.get_project(pid, USER))["project"]  # «Cargar la versión del servidor»
    res = put(routes, pid, name="B sobre A", base_version=server["version"])
    assert res["project"]["name"] == "B sobre A" and res["project"]["version"] == 3


def test_version_actual_no_es_conflicto():
    routes, db, pid = setup()
    assert put(routes, pid, name="X", base_version=1)["project"]["version"] == 2
    assert put(routes, pid, name="Y", base_version=2)["project"]["version"] == 3


def test_409_tambien_con_espacios_y_sin_tocar_modulos():
    routes, db, pid = setup()
    spaces = copy.deepcopy(db.projects.docs[0]["spaces"])
    spaces[0]["modules"] = [{"id": "m1", "name": "Bajo", "template": "base", "params": {"width": 600}}]
    put(routes, pid, spaces=spaces, base_version=1)
    stale = copy.deepcopy(spaces)
    stale[0]["modules"][0]["params"]["width"] = 900
    with pytest.raises(_HTTPException):
        put(routes, pid, spaces=stale, base_version=1)
    assert db.projects.docs[0]["spaces"][0]["modules"][0]["params"]["width"] == 600
