"""DEV-025: zona de intersección en el aviso de colisión.

La detección no cambia (misma pared, tolerancia de 0,5 mm). El aviso `collision` solo añade los dos módulos
(`module_ids`) y la zona de intersección (`zone`, mm, coordenadas de la pared) para resaltarla en 2D y 3D.
Datos ficticios (catálogo de golden_cases); sin MongoDB ni credenciales.
"""
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import COMMERCIAL, EDGEBANDS, HARDWARE, MATERIALS, PREFS, PROJECT_CASES, _mod  # noqa: E402
from engine import project_calc  # noqa: E402

BOX = {"width": 600, "height": 700, "depth": 400, "doors": 1, "shelves": 1}


def _run(modules, width=4000):
    project = {"id": "p", "name": "Prueba", "spaces": [{"id": "s1", "name": "Pared", "width": width, "height": 2400,
                                                         "measurements_confirmed": True, "obstacles": [], "modules": modules}]}
    return project_calc.compute_project(project, deepcopy(MATERIALS), deepcopy(EDGEBANDS), deepcopy(HARDWARE),
                                        deepcopy(PREFS), deepcopy(COMMERCIAL))


def _collisions(res):
    return [w for w in res["warnings"] if w["code"] == "collision"]


def _outer(res, mid):
    return next(m["outer"] for m in res["modules"] if m["id"] == mid)


def test_aviso_con_modulos_y_zona():
    res = _run([_mod("a", "custom", 0, params=BOX), _mod("b", "custom", 500, params=BOX)])
    [w] = _collisions(res)
    # Lo existente no cambia.
    assert w["level"] == "error" and w["module_id"] == "b" and w["msg"] == "Colisión entre «custom a» y «custom b»."
    assert w["module_ids"] == ["a", "b"]
    oa, ob = _outer(res, "a"), _outer(res, "b")
    depth = min(oa.get("total_depth", oa["depth"]), ob.get("total_depth", ob["depth"]))
    assert w["zone"] == {"wall": "A", "x0": 500.0, "x1": oa["width"], "y0": 0.0, "y1": min(oa["height"], ob["height"]),
                         "z0": 0.0, "z1": depth}
    assert res["fabricable"] is False


def test_zona_con_elevacion_y_profundidades_distintas():
    low = {**BOX, "depth": 300}
    high = {**BOX, "depth": 500, "elevation": 400}
    res = _run([_mod("a", "custom", 100, params=low), _mod("b", "custom", 0, params=high)])
    [w] = _collisions(res)
    oa, ob = _outer(res, "a"), _outer(res, "b")
    z = w["zone"]
    assert (z["x0"], z["x1"]) == (100.0, min(100 + oa["width"], ob["width"]))
    assert (z["y0"], z["y1"]) == (400.0, min(oa["height"], 400 + ob["height"]))
    assert z["z1"] == min(oa.get("total_depth", oa["depth"]), ob.get("total_depth", ob["depth"]))
    assert z["x1"] > z["x0"] and z["y1"] > z["y0"] and z["z1"] > z["z0"]


@pytest.mark.parametrize("overlap", [0, 0.5])
def test_contacto_normal_no_es_colision(overlap):
    res = _run([_mod("a", "custom", 0, params=BOX), _mod("b", "custom", 600 - overlap, params=BOX)])
    assert _collisions(res) == []


def test_solape_mayor_que_la_tolerancia_es_colision():
    res = _run([_mod("a", "custom", 0, params=BOX), _mod("b", "custom", 599, params=BOX)])
    [w] = _collisions(res)
    assert w["zone"]["x1"] - w["zone"]["x0"] == pytest.approx(1.0)


def test_paredes_distintas_no_se_detectan():
    # Limitación documentada (sin ampliar): solo módulos de la misma pared.
    res = _run([_mod("a", "custom", 0, params=BOX), _mod("b", "custom", 0, wall="B", params=BOX)])
    assert _collisions(res) == []


def test_resuelta_la_colision_desaparece_el_aviso():
    mods = [_mod("a", "custom", 0, params=BOX), _mod("b", "custom", 500, params=BOX)]
    assert len(_collisions(_run(mods))) == 1
    mods[1]["x"] = 600
    assert _collisions(_run(mods)) == []


def test_resto_del_calculo_no_cambia_por_la_zona():
    # Mismo proyecto con y sin solape: piezas, cortes y costes idénticos (la zona no toca la fabricación).
    a = _run([_mod("a", "custom", 0, params=BOX), _mod("b", "custom", 500, params=BOX)])
    b = _run([_mod("a", "custom", 0, params=BOX), _mod("b", "custom", 600, params=BOX)])
    for key in ("parts", "cutting", "edges", "hardware", "pricing"):
        assert a[key] == b[key], key


def test_proyecto_de_referencia_closet():
    project, prefs = PROJECT_CASES["closet"]
    res = project_calc.compute_project(deepcopy(project), deepcopy(MATERIALS), deepcopy(EDGEBANDS), deepcopy(HARDWARE),
                                       deepcopy(prefs), deepcopy(COMMERCIAL))
    ws = _collisions(res)
    assert [w["module_ids"] for w in ws] == [["k2", "k3"], ["k3", "k5"]]
    assert ws[0]["zone"] == {"wall": "A", "x0": 1900.0, "x1": 2000.0, "y0": 0.0, "y1": 1000.0, "z0": 0.0, "z1": 368.0}
    assert ws[1]["zone"] == {"wall": "A", "x0": 2300.0, "x1": 2700.0, "y0": 0.0, "y1": 1000.0, "z0": 0.0, "z1": 300.0}
