"""Paso 1.6: reglas efectivas y su origen en el cálculo, solo para proyectos con perfil nuevo.

compute.modules[].effective_rules[clave] = {"value": valor que usó el motor, "source": module | catalog | company |
profile | engine}. La interfaz lo muestra tal cual, sin repetir la precedencia. Los proyectos sin perfil (o con un
perfil desconocido) no lo reciben: su resultado sigue idéntico a la foto golden.
Datos ficticios; sin base de datos ni credenciales.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import GOLDEN_FILE, PROJECT_CASES, THICKNESS, project_snapshot  # noqa: E402
from engine.calc_profiles import NEW_PROJECT_PROFILE, PROFILES  # noqa: E402
from engine.parametric import DEFAULT_RULES  # noqa: E402

GOLDEN = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))


def snap(name="cocina", profile=NEW_PROJECT_PROFILE, company=None, module_rules=None, module_id="c1"):
    project, prefs = PROJECT_CASES[name]
    p = copy.deepcopy(project)
    p.pop("calc_profile", None)
    if profile:
        p["calc_profile"] = profile
    if module_rules is not None:
        next(m for m in p["spaces"][0]["modules"] if m["id"] == module_id)["rules"] = module_rules
    pr = copy.deepcopy(prefs)
    if company is not None:
        pr["rules"] = company
    return project_snapshot(p, pr)


def eff(s, module_id, key):
    return next(m for m in s["modules"] if m["id"] == module_id)["effective_rules"][key]


# ---------------------------------------------------------------- proyectos antiguos: sin cambios

@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_proyectos_antiguos_sin_reglas_efectivas_e_identicos_a_la_foto(name):
    s = snap(name, profile=None)
    assert all("effective_rules" not in m for m in s["modules"])
    assert s == GOLDEN["projects"][name]


def test_perfil_desconocido_no_devuelve_reglas_efectivas():
    s = snap(profile="perfil-que-no-existe")
    assert all("effective_rules" not in m for m in s["modules"])


# ---------------------------------------------------------------- perfil nuevo: valores y origen

def test_sin_ajustes_ranura_de_4_mm_con_origen_perfil():
    s = snap()
    assert eff(s, "c1", "groove_depth") == {"value": 4, "source": "profile"}
    assert eff(s, "c1", "back_insert") == {"value": 3, "source": "profile"}
    assert eff(s, "c1", "back_inset") == {"value": 15, "source": "profile"}
    assert eff(s, "c1", "front_gaps") == {"value": "uniform", "source": "profile"}
    assert eff(s, "c1", "edge_gap") == {"value": 1.5, "source": "engine"}
    assert eff(s, "c1", "door_gap") == {"value": 3, "source": "engine"}


def test_todos_los_modulos_traen_todas_las_reglas_del_motor_y_del_perfil():
    s = snap()
    keys = set(DEFAULT_RULES) | set(PROFILES[NEW_PROJECT_PROFILE]["rule_overrides"])
    for m in s["modules"]:
        assert keys <= set(m["effective_rules"]), m["id"]


def test_origen_empresa_y_modulo_con_prioridad_modulo():
    s = snap(company={"groove_depth": 6, "edge_gap": 2}, module_rules={"edge_gap": 1})
    assert eff(s, "c1", "groove_depth") == {"value": 6, "source": "company"}
    assert eff(s, "c1", "edge_gap") == {"value": 1, "source": "module"}   # módulo > empresa
    assert eff(s, "c2", "edge_gap") == {"value": 2, "source": "company"}  # otro módulo: empresa


def test_null_en_el_modulo_muestra_el_valor_heredado():
    s = snap(company={"door_gap": 2}, module_rules={"door_gap": None, "groove_depth": None})
    assert eff(s, "c1", "door_gap") == {"value": 2, "source": "company"}
    assert eff(s, "c1", "groove_depth") == {"value": 4, "source": "profile"}


def test_correderas_del_catalogo_y_ajuste_del_modulo():
    s = snap()  # c2: cajonera con la corredera ficticia del catálogo (holgura 26 y largos)
    assert eff(s, "c2", "slide_clearance")["source"] == "catalog"
    assert eff(s, "c2", "slide_length")["source"] == "catalog"
    s = snap(module_rules={"slide_clearance": 30}, module_id="c2")
    assert eff(s, "c2", "slide_clearance") == {"value": 30, "source": "module"}


def test_el_valor_mostrado_es_el_que_usa_el_motor():
    """Las puertas del módulo se calculan con exactamente la holgura y la separación devueltas."""
    s = snap(company={"door_gap": 4}, module_rules={"edge_gap": 2})
    eg, dg = eff(s, "c1", "edge_gap")["value"], eff(s, "c1", "door_gap")["value"]
    door = next(p for p in s["parts"] if p["id"] == "c1-door")
    assert door["width"] == (600 - 2 * eg - dg) / 2  # plantilla base: 600 mm, 2 puertas


def test_reglas_efectivas_serializables_para_la_api():
    s = snap()
    assert json.loads(json.dumps(s))["modules"][0]["effective_rules"]["groove_depth"] == {"value": 4, "source": "profile"}
