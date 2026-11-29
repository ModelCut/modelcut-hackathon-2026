"""Paso 1.5: holguras de frentes, desviaciones H1 y H2 (regla front_gaps="uniform" del perfil ref-2026-11).

H1: la puerta superior de las torres con nicho llega al borde superior del módulo (holgura 0). Esperado en el perfil
    ref-2026-11: holgura superior = edge_gap (configurable en empresa y módulo).
H2: entre una puerta y el frente de cajón de encima quedan 2 x edge_gap + door_gap (6 mm con los valores actuales).
    Esperado en el perfil ref-2026-11: door_gap, como entre dos puertas.

Se escribieron antes de la corrección (xfail estricto, 13 fallaban por el comportamiento original) y se retiró la
marca cuando pasaron. Los proyectos sin perfil conservan H1 y H2 sin corregir.
Prioridad de configuración: módulo > empresa > perfil.

Valores actuales sin cambios: edge_gap 1,5 y door_gap 3. Medidas en mm. Datos ficticios; sin base de datos.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import GOLDEN_FILE, PROJECT_CASES, THICKNESS, project_snapshot  # noqa: E402
from engine.calc_profiles import LEGACY_PROFILE, NEW_PROJECT_PROFILE, rules_for  # noqa: E402
from engine.parametric import TEMPLATES, build_module  # noqa: E402

GOLDEN = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
ETH = {"body": 0.45, "front": 2}

TOWER = {"id": "m", "template": "tall", "params": {}}  # 600 x 2100, zócalo 100, nicho 600 desde 800, 2 + 2 puertas
MIXED = {"id": "m", "template": "base", "params": {"doors": 2, "drawers": 2}}  # 600 x 870, zócalo 100
CLOSET = {"id": "m", "template": "closet", "params": {"width": 1150, "height": 2350, "depth": 600, "plinth": 120,
                                                       "doors": 3, "drawers": 3, "shelves": 2}}


def build(mod, company_rules=None, profile=NEW_PROJECT_PROFILE, module_rules=None):
    """Estas pruebas aíslan H1/H2 del reparto en milímetros enteros del paso 1.4 (integer_layout), que reparte el
    sobrante de decimales en las holguras; ese reparto se prueba en test_cnc_layout.py."""
    m = copy.deepcopy(mod)
    if module_rules:
        m["rules"] = module_rules
    rules = rules_for(profile, company_rules or {})
    if "integer_layout" in rules and "integer_layout" not in (company_rules or {}):
        rules["integer_layout"] = False
    return build_module(m, THICKNESS, rules, edge_thickness=ETH)


def fronts(res, kind=None):
    """(id, x0, y0, x1, y1) de cada frente; kind: "door" (puertas), "df" (frentes de cajón) o None (todos)."""
    out = []
    for p in res["parts"]:
        if p["role"] != "front" or (kind and f"-{kind}" not in p["id"]):
            continue
        for b in p["boxes"]:
            out.append((p["id"], b[0], b[1], b[0] + b[3], b[1] + b[4]))
    return out


def top_gap(res):
    return round(res["outer"]["height"] - max(f[4] for f in fronts(res)), 3)


def door_drawer_gap(res):
    return round(min(f[2] for f in fronts(res, "df")) - max(f[4] for f in fronts(res, "door")), 3)


def part(res, suffix):
    return next(p for p in res["parts"] if p["id"] == f"m-{suffix}")


# ---------------------------------------------------------------- comportamiento actual (documentado, pasa hoy)

def test_original_h1_torre_sin_holgura_superior():
    """Cálculo original (proyectos sin perfil): se conserva sin corregir."""
    res = build(TOWER, profile=LEGACY_PROFILE)
    assert top_gap(res) == 0
    assert (part(res, "door2")["length"], part(res, "door2")["width"]) == (597, 297)


def test_original_h2_junta_puerta_cajon_de_6():
    res = build(MIXED, profile=LEGACY_PROFILE)
    assert door_drawer_gap(res) == 6  # 2 x 1,5 + 3
    assert part(res, "door")["length"] == 404


# ---------------------------------------------------------------- proyectos antiguos: resultados exactos (pasa hoy)

@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_proyectos_antiguos_identicos_a_la_foto(name):
    project, prefs = PROJECT_CASES[name]
    p = copy.deepcopy(project)
    p.pop("calc_profile", None)
    assert project_snapshot(p, prefs) == GOLDEN["projects"][name]


def test_proyecto_antiguo_conserva_h1_y_h2():
    """Sin perfil, la torre sigue sin holgura superior y el módulo mixto con 6 mm (no se corrige el pasado)."""
    assert top_gap(build(TOWER, profile=LEGACY_PROFILE)) == 0
    assert door_drawer_gap(build(MIXED, profile=LEGACY_PROFILE)) == 6
    assert door_drawer_gap(build(CLOSET, profile=LEGACY_PROFILE)) == 6


# ---------------------------------------------------------------- H1 esperado (falla hoy)

@pytest.mark.parametrize("module_eg, expected_gap, door2_height, door_height", [
    (None, 1.5, 595.5, 797),  # valores del perfil: 2000 - 600 - 800 - 3 - 1,5
    (2, 2, 595, 796),
    (3, 3, 594, 794),
])
def test_h1_torre_holgura_superior_igual_a_edge_gap(module_eg, expected_gap, door2_height, door_height):
    res = build(TOWER, module_rules={"edge_gap": module_eg} if module_eg is not None else None)
    assert top_gap(res) == expected_gap
    assert part(res, "door2")["length"] == door2_height
    assert part(res, "door")["length"] == door_height  # puerta inferior: nicho_bottom - 2 x edge_gap
    assert part(res, "door2")["width"] == part(res, "door")["width"]


def test_h1_holgura_superior_de_la_empresa_prevalece_sobre_el_perfil():
    assert top_gap(build(TOWER, company_rules={"edge_gap": 2.5})) == 2.5


def test_h1_holgura_superior_del_modulo_prevalece_sobre_la_empresa():
    assert top_gap(build(TOWER, company_rules={"edge_gap": 2.5}, module_rules={"edge_gap": 1})) == 1


# ---------------------------------------------------------------- H2 esperado (falla hoy)

@pytest.mark.parametrize("mod, door_height, drawer_height", [
    (MIXED, 407, 177),     # alto del cuerpo 770 - zona de cajones 360 - door_gap 3
    (CLOSET, 1687, 177),   # 2230 - 540 - 3
])
def test_h2_junta_puerta_cajon_igual_a_door_gap(mod, door_height, drawer_height):
    res = build(mod)
    assert door_drawer_gap(res) == 3
    assert part(res, "door")["length"] == door_height
    assert part(res, "df1")["length"] == drawer_height  # los frentes de cajón no cambian


@pytest.mark.parametrize("module_dg, door_height, drawer_height", [(2, 408, 177.5), (4, 406, 176.5)])
def test_h2_sigue_al_door_gap_del_modulo(module_dg, door_height, drawer_height):
    res = build(MIXED, module_rules={"door_gap": module_dg})
    assert door_drawer_gap(res) == module_dg
    assert part(res, "door")["length"] == door_height
    assert part(res, "df1")["length"] == drawer_height


def test_h2_door_gap_de_la_empresa_y_del_modulo_prevalecen():
    assert door_drawer_gap(build(MIXED, company_rules={"door_gap": 2})) == 2
    assert door_drawer_gap(build(MIXED, company_rules={"door_gap": 2}, module_rules={"door_gap": 5})) == 5


def test_h2_no_depende_de_edge_gap():
    """La junta puerta-cajón es door_gap aunque cambie la holgura perimetral."""
    assert door_drawer_gap(build(MIXED, module_rules={"edge_gap": 3})) == 3


# ---------------------------------------------------------------- coherencia en todas las plantillas

def _vertical_joints(res):
    """Juntas entre frentes uno encima de otro con solape horizontal."""
    fr = fronts(res)
    joints = []
    for a in fr:
        for b in fr:
            if b[2] >= a[4] and min(a[3], b[3]) > max(a[1], b[1]):
                above = [c for c in fr if c[2] >= a[4] and min(a[3], c[3]) > max(a[1], c[1])]
                if b[2] == min(c[2] for c in above):
                    joints.append(round(b[2] - a[4], 3))
    return joints


def _has_niche(tpl):
    return bool(TEMPLATES[tpl]["defaults"].get("niche_height"))


@pytest.mark.parametrize("tpl", sorted(t for t in TEMPLATES if TEMPLATES[t]["defaults"].get("doors")
                                      and (TEMPLATES[t]["defaults"].get("drawers") or _has_niche(t))))
def test_plantillas_con_frentes_apilados_holguras_coherentes(tpl):
    """Perfil nuevo: holgura perimetral = edge_gap en los 4 lados y juntas entre frentes apilados = door_gap
    (salvo el hueco del nicho, que no es una junta)."""
    res = build({"id": "m", "template": tpl, "params": {}})
    fr = fronts(res)
    W, H = res["outer"]["width"], res["outer"]["height"]
    plinth = float(res["params"].get("plinth") or 0)
    eg, dg = res["rules"]["edge_gap"], res["rules"]["door_gap"]
    assert round(min(f[1] for f in fr), 3) == eg and round(W - max(f[3] for f in fr), 3) == eg
    assert round(min(f[2] for f in fr) - plinth, 3) == eg and round(H - max(f[4] for f in fr), 3) == eg
    niche = float(res["params"].get("niche_height") or 0)
    joints = [j for j in _vertical_joints(res) if not (niche and j > niche)]
    assert (joints or niche) and all(j == dg for j in joints), joints


@pytest.mark.parametrize("tpl", sorted(TEMPLATES))
def test_frentes_sin_solapes_y_dentro_del_modulo(tpl):
    """Pasa hoy y debe seguir pasando tras la corrección (perfil nuevo)."""
    res = build({"id": "m", "template": tpl, "params": {}})
    fr = fronts(res)
    W, H = res["outer"]["width"], res["outer"]["height"]
    for i, a in enumerate(fr):
        assert a[1] >= 0 and a[3] <= W + 1e-6 and a[2] >= 0 and a[4] <= H + 1e-6, a
        for b in fr[i + 1:]:
            overlap = min(a[3], b[3]) - max(a[1], b[1]) > 1e-6 and min(a[4], b[4]) - max(a[2], b[2]) > 1e-6
            assert not overlap, (a, b)


# ---------------------------------------------------------------- prioridad de reglas que no depende de H1/H2 (pasa hoy)

def test_anchos_de_puerta_siguen_empresa_y_modulo():
    two = {"id": "m", "template": "custom", "params": {"doors": 2}}
    assert part(build(two), "door")["width"] == 297                                   # (600 - 3 - 3) / 2
    assert part(build(two, company_rules={"door_gap": 4}), "door")["width"] == 296.5  # (600 - 3 - 4) / 2
    assert part(build(two, company_rules={"door_gap": 4}, module_rules={"edge_gap": 2}), "door")["width"] == 296
