"""Compatibilidad del motor (paso 1.0 de la fase 1): los resultados actuales no deben cambiar.

Compara build_module (v1 y v2 explícito) y compute_project (motor por defecto) con la foto guardada en
fixtures/golden_engine.json. Si una prueba falla, el motor cambió de comportamiento para entradas que ya existían:
eso alteraría proyectos guardados. Solo se acepta regenerando la foto (generate_golden.py --overwrite) con un cambio
autorizado y revisado. Datos ficticios; sin base de datos ni credenciales.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import (GOLDEN_FILE, MODULE_CASES, PROJECT_CASES, diff, module_snapshot,  # noqa: E402
                          project_snapshot)

GOLDEN = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
MODULE_IDS = [f"{v}|{n}" for n in MODULE_CASES for v in ("v1", "v2")]


def test_golden_cubre_todos_los_casos():
    assert sorted(GOLDEN["modules"]) == sorted(MODULE_IDS)
    assert sorted(GOLDEN["projects"]) == sorted(PROJECT_CASES)


@pytest.mark.parametrize("case_id", MODULE_IDS)
def test_modulo_sin_cambios(case_id):
    version, name = case_id.split("|", 1)
    module, rules = MODULE_CASES[name]
    found = diff(GOLDEN["modules"][case_id], module_snapshot(module, rules, version))
    assert not found, "El despiece cambió:\n" + "\n".join(found)


@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_proyecto_sin_cambios(name):
    project, prefs = PROJECT_CASES[name]
    found = diff(GOLDEN["projects"][name], project_snapshot(project, prefs))
    assert not found, "El cálculo del proyecto cambió:\n" + "\n".join(found)


@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_proyecto_determinista(name):
    project, prefs = PROJECT_CASES[name]
    assert project_snapshot(project, prefs) == project_snapshot(project, prefs)


def test_proyectos_usan_el_motor_por_defecto():
    for name, snap in GOLDEN["projects"].items():
        assert "engine_version" not in snap, f"{name}: la foto de proyecto debe ser del motor por defecto (v1)"


def test_medidas_de_referencia_explicitas():
    """Medidas conocidas a mano (módulo base de 600 × 870 × 560 con zócalo de 100), como ancla legible."""
    parts = {p["id"]: p for p in GOLDEN["modules"]["v1|plantilla:base"]["parts"]}
    assert (parts["m-side"]["length"], parts["m-side"]["width"], parts["m-side"]["qty"]) == (770, 560, 2)
    assert (parts["m-bottom"]["length"], parts["m-bottom"]["width"]) == (564, 560)
    assert (parts["m-back"]["length"], parts["m-back"]["width"]) == (748, 578)
    assert (parts["m-door"]["length"], parts["m-door"]["width"], parts["m-door"]["qty"]) == (767, 297, 2)
    assert (parts["m-plinth"]["length"], parts["m-plinth"]["width"]) == (600, 98)


def test_valores_editados_se_respetan():
    """Las medidas de plantilla son solo iniciales: un valor editado sustituye al de la plantilla."""
    snap = GOLDEN["modules"]["v1|valores_editados"]
    assert snap["outer"]["width"] == 1150 and snap["outer"]["height"] == 2350 and snap["outer"]["depth"] == 600
    side = next(p for p in snap["parts"] if p["id"] == "m-side")
    assert side["length"] == 2350 - 120  # alto menos zócalo editado
