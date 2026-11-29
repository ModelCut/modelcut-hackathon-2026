"""Paso 1.4-3: trazabilidad de medidas por pieza (diseño, corte, terminada estimada y desviación) y aviso de corte
con decimales. Solo informa: no cambia ninguna medida. Solo proyectos con perfil nuevo; los antiguos, como la foto.
Cocina ficticia de golden_cases (bajo c1: 600 x 870 x 560, zócalo 100, 2 puertas). Canto ficticio: cuerpo 0,45 mm,
frentes 2 mm.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import GOLDEN_FILE, PROJECT_CASES, project_snapshot  # noqa: E402
from engine.calc_profiles import NEW_PROJECT_PROFILE  # noqa: E402
from engine.measures import is_integer_mm, part_measures  # noqa: E402

GOLDEN = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))


def snap(profile=NEW_PROJECT_PROFILE, company=None, edit=None, prefs_edit=None, name="cocina"):
    project, prefs = PROJECT_CASES[name]
    p = copy.deepcopy(project)
    p.pop("calc_profile", None)
    if profile:
        p["calc_profile"] = profile
    if edit:
        edit(p)
    pr = copy.deepcopy(prefs)
    if company is not None:
        pr["rules"] = company
    if prefs_edit:
        prefs_edit(pr)
    return project_snapshot(p, pr)


def part(s, pid):
    return next(p for p in s["parts"] if p["id"] == pid)


def codes(s, module_id=None):
    return [w["code"] for w in s["warnings"] if module_id is None or w.get("module_id") == module_id]


TALLER = {"edge_deduct_cut": True}


# ---------------------------------------------------------------- taller

def test_taller_lateral_corte_y_terminada_estimada():
    m = part(snap(company=TALLER), "c1-side")["measures"]
    assert m["mode"] == "taller" and m["estimated"] is True and m["edge_thickness"] == 0.45
    assert m["length"] == {"design": 770, "cut": 770, "finished": 770, "deviation": 0, "edged_sides": 0, "cut_integer": True}
    assert m["width"] == {"design": 560, "cut": 559.6, "finished": 560.05, "deviation": 0.05, "edged_sides": 1, "cut_integer": False}


def test_taller_estante_y_puerta():
    s = snap(company=TALLER)
    sh = part(s, "c1-shelf")["measures"]["width"]
    assert (sh["design"], sh["cut"], sh["finished"], sh["deviation"]) == (522, 521.6, 522.05, 0.05)
    d = part(s, "c1-door")["measures"]
    assert d["edge_thickness"] == 2
    assert (d["length"]["cut"], d["length"]["finished"], d["length"]["deviation"]) == (763, 767, 0)
    assert (d["width"]["cut"], d["width"]["finished"], d["width"]["deviation"]) == (293, 297, 0)


def test_desviacion_negativa_se_informa_con_su_signo():
    """Sin tolerancia: una pieza cortada de menos se informa tal cual (dato inventado para la prueba)."""
    pt = {"role": "carcass", "length": 400, "width": 400, "cut_length": 400, "cut_width": 399,
          "edges": {"L1": 1, "L2": 0, "W1": 0, "W2": 0}}
    w = part_measures(pt, True, {"body": 0.45})["width"]
    assert (w["finished"], w["deviation"]) == (399.45, -0.55)


def test_taller_sin_espesor_de_canto_no_estima():
    s = snap(company=TALLER, prefs_edit=lambda pr: pr["default_materials"].update(edge="canto_inexistente"))
    m = part(s, "c1-side")["measures"]
    assert m["edge_thickness"] is None
    assert m["width"]["finished"] is None and m["width"]["deviation"] is None
    assert m["length"]["finished"] == 770  # dimensión sin canto: sí se estima
    assert "edge_thickness_missing" in codes(s)


def test_taller_aviso_de_corte_con_decimales():
    s = snap(company=TALLER)
    warn = [w for w in s["warnings"] if w["code"] == "cut_decimal" and w.get("module_id") == "c1"]
    assert len(warn) == 1 and warn[0]["level"] == "warning"
    assert "Lateral" in warn[0]["msg"] and "milímetros enteros" in warn[0]["msg"]
    assert s["fabricable"] is True  # es un aviso, no un error


# ---------------------------------------------------------------- proveedor

def test_proveedor_terminada_igual_al_corte_y_sin_desviacion():
    s = snap()
    for pid in ("c1-side", "c1-shelf", "c1-door", "c2-df1"):
        m = part(s, pid)["measures"]
        assert m["mode"] == "proveedor" and m["edge_thickness"] is None
        for dim in ("length", "width"):
            assert m[dim]["cut"] == m[dim]["design"] == m[dim]["finished"] and m[dim]["deviation"] == 0


def test_proveedor_sin_aviso_con_medidas_enteras():
    assert "cut_decimal" not in codes(snap())


def test_proveedor_aviso_con_medidas_exteriores_decimales():
    s = snap(edit=lambda p: p["spaces"][0]["modules"][0]["params"].update(width=601.5))
    assert "cut_decimal" in codes(s, "c1") and "module_dims_decimal" in codes(s, "c1")
    b = part(s, "c1-bottom")["measures"]["length"]
    assert (b["design"], b["cut"], b["cut_integer"]) == (565.5, 565.5, False)


def test_modo_por_modulo():
    s = snap(edit=lambda p: p["spaces"][0]["modules"][1].update(rules=TALLER))  # solo c2 en taller
    assert part(s, "c1-side")["measures"]["mode"] == "proveedor"
    assert part(s, "c2-side")["measures"]["mode"] == "taller"


# ---------------------------------------------------------------- no cambia nada más

def test_las_medidas_no_cambian_corte_ni_diseno():
    s = snap(company=TALLER)
    for p in s["parts"]:
        m = p["measures"]
        assert (m["length"]["design"], m["width"]["design"]) == (p["length"], p["width"])
        assert (m["length"]["cut"], m["width"]["cut"]) == (p["cut_length"], p["cut_width"])


@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_proyectos_antiguos_sin_medidas_nuevas_e_identicos_a_la_foto(name):
    s = snap(profile=None, name=name)
    assert all("measures" not in p for p in s["parts"])
    assert "cut_decimal" not in codes(s)
    assert s == GOLDEN["projects"][name]


@pytest.mark.parametrize("v, ok", [(400, True), (400.0, True), ("400", True), (399.6, False), (None, False), ("x", False)])
def test_is_integer_mm(v, ok):
    assert is_integer_mm(v) is ok


# ---------------------------------------------------------------- orden de fabricación (alcance del MVP, 2026-11-23)

from golden_cases import EDGEBANDS, MATERIALS, PREFS  # noqa: E402
from test_calc_profile import USER, _HTTPException, _load_project_routes, run  # noqa: E402


def _mo_setup(width, profile=NEW_PROJECT_PROFILE):
    routes, db = _load_project_routes()

    async def _audit(*a, **k):  # core.db.audit real es asíncrono; el sustituto común no
        return None
    routes.audit = _audit
    db.companies.docs[0]["prefs"] = copy.deepcopy(PREFS)
    db.materials.docs.extend(copy.deepcopy(list(MATERIALS.values())))
    db.edgebands.docs.extend(copy.deepcopy(list(EDGEBANDS.values())))
    spaces = [{"id": "s1", "name": "Cocina", "width": 3000, "height": 2400, "measurements_confirmed": True, "obstacles": [],
               "modules": [{"id": "m1", "name": "Bajo", "template": "custom", "x": 0, "params": {"width": width, "height": 800, "depth": 400}}]}]
    doc = {"id": "prj1", "company_id": "co", "name": "P", "version": 1, "spaces": spaces}
    if profile:
        doc["calc_profile"] = profile
    db.projects.docs.append(doc)
    db.quotes.docs.append({"id": "q1", "company_id": "co", "project_id": "prj1", "status": "approved", "number": "C-1", "revision": 1,
                           "snapshot": {"spaces": copy.deepcopy(spaces)}})
    return routes, db


def test_orden_bloqueada_con_medidas_decimales():
    routes, db = _mo_setup(601.5)
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"quote_id": "q1"}, USER))
    assert e.value.status_code == 400 and "milímetros enteros" in e.value.detail and "Bajo" in e.value.detail
    assert not db.manufacturing_orders.docs  # no se crea nada
    assert db.projects.docs[0]["spaces"][0]["modules"][0]["params"]["width"] == 601.5  # sin corrección automática


def test_orden_creada_con_medidas_enteras():
    routes, db = _mo_setup(600)
    mo = run(routes.create_mo("prj1", {"quote_id": "q1"}, USER))
    assert mo["quote_id"] == "q1" and len(db.manufacturing_orders.docs) == 1


def test_proyecto_antiguo_no_se_bloquea_por_decimales():
    """Proyectos sin perfil: comportamiento anterior (sin aviso cut_decimal ni bloqueo nuevo)."""
    routes, db = _mo_setup(601.5, profile=None)
    mo = run(routes.create_mo("prj1", {"quote_id": "q1"}, USER))
    assert len(db.manufacturing_orders.docs) == 1 and mo["project_id"] == "prj1"


def test_aviso_de_decimales_explica_el_bloqueo():
    s = snap(edit=lambda p: p["spaces"][0]["modules"][0]["params"].update(width=601.5))
    msg = next(w["msg"] for w in s["warnings"] if w["code"] == "cut_decimal")
    assert "orden de fabricación" in msg and "milímetros enteros" in msg
