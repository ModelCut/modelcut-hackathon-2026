"""Paso 1.4, parte 1: reparto en milímetros enteros de frentes y entrepaños (regla integer_layout, perfil
ref-2026-11). Reglas del carpintero de referencia:
- frentes de cajón: cada uno hacia abajo; el sobrante en la holgura inferior del grupo;
- puertas en fila: ancho hacia abajo; el sobrante repartido entre las dos holguras laterales;
- puertas con alto decimal: hacia abajo; el sobrante en su holgura inferior;
- entrepaños: huecos enteros descontando el espesor; el sobrante en el hueco inferior;
- medidas exteriores con decimales: se conservan y se avisa;
- sin redondeos universales en fondos ni cajas (el alto de la caja sale del frente ya entero);
- sin cambios en el corte de piezas de estructura con canto en modo taller.
Valores calculados a mano (holgura perimetral 1,5; separación 3; tablero 18). Datos ficticios.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import GOLDEN_FILE, PROJECT_CASES, THICKNESS, project_snapshot  # noqa: E402
from engine.calc_profiles import LEGACY_PROFILE, NEW_PROJECT_PROFILE, rules_for  # noqa: E402
from engine.interference import check as check_interference  # noqa: E402
from engine.parametric import TEMPLATES, build_module, integer_split  # noqa: E402

GOLDEN = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
ETH = {"body": 0.45, "front": 2}
T = 18


def build(template, params=None, profile=NEW_PROJECT_PROFILE, rules=None, module_rules=None):
    mod = {"id": "m", "template": template, "params": params or {}}
    if module_rules:
        mod["rules"] = module_rules
    return build_module(mod, THICKNESS, {**rules_for(profile, {}), **(rules or {})}, edge_thickness=ETH)


def part(res, suffix):
    return next(p for p in res["parts"] if p["id"] == f"m-{suffix}")


def boxes(res, prefix):
    return sorted((b for p in res["parts"] if p["id"].startswith(f"m-{prefix}") for b in p["boxes"]), key=lambda b: (b[1], b[0]))


def codes(res):
    return [w["code"] for w in res["warnings"]]


# ---------------------------------------------------------------- función de reparto

@pytest.mark.parametrize("total, n, expected", [
    (746, 2, [373, 373]), (2158, 3, [720, 719, 719]), (1928, 3, [644, 642, 642]),
    (1674, 6, [279] * 6), (727.25, 3, [243.25, 242, 242]), (10, 4, [4, 2, 2, 2]),
])
def test_integer_split(total, n, expected):
    gaps = integer_split(total, n)
    assert gaps == expected and sum(gaps) == total


# ---------------------------------------------------------------- tres frentes de cajón

def test_tres_frentes_de_cajon_hacia_abajo_y_sobrante_abajo():
    res = build("base_drawers")  # 600 x 870, zócalo 100: alto del cuerpo 770
    df = boxes(res, "df")
    assert [b[4] for b in df] == [253, 253, 253]  # 253,667 hacia abajo
    assert [b[3] for b in df] == [597, 597, 597] and all(b[0] == 1.5 for b in df)
    assert df[0][1] - 100 == 3.5  # holgura inferior: 1,5 + 2 mm de sobrante
    assert [round(df[i + 1][1] - (df[i][1] + df[i][4]), 6) for i in range(2)] == [3, 3]  # juntas sin cambio
    assert 870 - (df[-1][1] + df[-1][4]) == 1.5  # holgura superior sin cambio
    assert 3.5 + 3 * 253 + 2 * 3 + 1.5 == 770
    assert [(part(res, f"df{i}")["length"], part(res, f"df{i}")["width"]) for i in (1, 2, 3)] == [(253, 597)] * 3


def test_caja_de_cajon_sale_del_frente_entero_sin_redondeo_propio():
    res = build("base_drawers")
    assert (part(res, "dbs")["length"], part(res, "dbs")["width"]) == (450, 203)  # 253 - 50
    assert (part(res, "dbf")["length"], part(res, "dbf")["width"]) == (508, 203)
    assert (part(res, "dbb")["length"], part(res, "dbb")["width"]) == (450, 538)  # sin cambio


# ---------------------------------------------------------------- tres puertas

def test_tres_puertas_sobrante_en_holguras_laterales():
    res = build("custom", {"width": 1150, "height": 800, "doors": 3})
    d = boxes(res, "door")
    assert [b[3] for b in d] == [380, 380, 380]  # 380,333 hacia abajo
    assert [b[0] for b in d] == [2, 385, 768]  # izquierda: 1,5 + 0,5
    assert 1150 - (d[-1][0] + d[-1][3]) == 2  # derecha: 1,5 + 0,5
    assert [d[i + 1][0] - (d[i][0] + d[i][3]) for i in range(2)] == [3, 3]
    assert part(res, "door")["length"] == 797 and part(res, "door")["width"] == 380


def test_closet_tres_puertas_y_tres_cajones():
    res = build("closet", {"width": 1150, "height": 2350, "depth": 600, "plinth": 120, "doors": 3, "drawers": 3, "shelves": 2})
    assert (part(res, "door")["length"], part(res, "door")["width"]) == (1687, 380)
    assert [part(res, f"df{i}")["length"] for i in (1, 2, 3)] == [177, 177, 177]
    assert part(res, "df1")["width"] == 1147


# ---------------------------------------------------------------- puerta superior de torre

def test_puerta_superior_de_torre_hacia_abajo_y_sobrante_abajo():
    res = build("tall")  # 600 x 2100, zócalo 100, nicho de 600 desde 800
    up, low = part(res, "door2"), part(res, "door")
    assert (up["length"], up["width"]) == (595, 297)  # 595,5 hacia abajo
    assert (low["length"], low["width"]) == (797, 297)
    b = up["boxes"][0]
    assert b[1] == 100 + 800 + 600 + 3 + 0.5  # el 0,5 sobrante en su holgura inferior (sobre el nicho)
    assert 2100 - (b[1] + b[4]) == 1.5  # holgura superior (H1) sin cambio


def test_puerta_con_alto_decimal_sobrante_abajo():
    res = build("custom", {"height": 800.5})
    d = boxes(res, "door")[0]
    assert d[4] == 797 and d[1] == 1.5 + 0.5 and 800.5 - (d[1] + d[4]) == 1.5


# ---------------------------------------------------------------- entrepaños

@pytest.mark.parametrize("template, params, gaps", [
    ("custom", {}, [373, 373]),                                                      # 600 x 800, 1 estante
    ("closet", {"width": 1150, "height": 2350, "depth": 600, "plinth": 120, "doors": 3, "drawers": 3, "shelves": 2}, [720, 719, 719]),
    ("tall", {}, [644, 642, 642]),
    ("open", {"shelves": 5}, [279] * 6),                                             # biblioteca 800 x 1800
])
def test_entrepanos_huecos_enteros_descontando_espesor(template, params, gaps):
    res = build(template, params)
    ys = sorted(b[1] for b in part(res, "shelf")["boxes"])
    plinth = float(res["params"].get("plinth") or 0)
    inner_bottom, inner_top = plinth + T, res["outer"]["height"] - T
    found = [ys[0] - inner_bottom] + [ys[i + 1] - (ys[i] + T) for i in range(len(ys) - 1)] + [inner_top - (ys[-1] + T)]
    assert [round(g, 6) for g in found] == gaps
    assert gaps[0] == max(gaps)  # el hueco mayor, abajo


def test_medida_de_los_estantes_sin_cambio():
    res = build("custom")
    assert (part(res, "shelf")["length"], part(res, "shelf")["width"]) == (562, 362)


def test_entrepanos_que_no_caben_es_error():
    res = build("custom", {"height": 200, "shelves": 10})
    assert "shelves_no_space" in codes(res)


# ---------------------------------------------------------------- medidas exteriores con decimales

def test_medidas_exteriores_decimales_se_conservan_y_avisan():
    res = build("custom", {"width": 601.5, "height": 799.25, "depth": 401.75, "doors": 2, "shelves": 2})
    assert res["outer"]["width"] == 601.5 and res["outer"]["height"] == 799.25 and res["outer"]["depth"] == 401.75
    assert "module_dims_decimal" in codes(res)
    d = boxes(res, "door")
    assert [(b[3], b[4]) for b in d] == [(297, 796), (297, 796)]  # 297,75 x 796,25 hacia abajo
    assert d[0][0] == 2.25 and 601.5 - (d[1][0] + d[1][3]) == 2.25  # 1,5 mm sobrante: 0,75 por lado
    assert d[0][1] == 1.75  # 0,25 sobrante en la holgura inferior
    ys = sorted(b[1] for b in part(res, "shelf")["boxes"])
    assert ys[0] - T == 243.25 and round(ys[1] - (ys[0] + T), 6) == 242  # el decimal queda en el hueco inferior
    # Sin redondeos universales: fondo y estructura conservan sus medidas
    assert part(res, "back")["width"] == 571.5 and part(res, "bottom")["length"] == 565.5


def test_sin_aviso_con_medidas_enteras():
    assert "module_dims_decimal" not in codes(build("custom"))


# ---------------------------------------------------------------- sumas y holguras en todas las plantillas

@pytest.mark.parametrize("tpl", sorted(TEMPLATES))
@pytest.mark.parametrize("variant", ["plantilla", "tres_puertas", "decimales"])
def test_frentes_enteros_dentro_del_modulo_y_holguras_minimas(tpl, variant):
    d = TEMPLATES[tpl]["defaults"]
    params = {"plantilla": {}, "tres_puertas": {"width": 1150, "doors": 3},
              "decimales": {"width": d["width"] + 1.5, "height": d["height"] + 0.25}}[variant]  # sobre las medidas de la plantilla
    res = build(tpl, {**d, **params})
    W, H = res["outer"]["width"], res["outer"]["height"]
    plinth = float(res["params"].get("plinth") or 0)
    eg, dg = res["rules"]["edge_gap"], res["rules"]["door_gap"]
    fronts = [b for p in res["parts"] if p["role"] == "front" for b in p["boxes"]]
    for p in res["parts"]:
        if p["role"] == "front":
            assert float(p["length"]).is_integer() and float(p["width"]).is_integer(), p["id"]
    for b in fronts:
        assert b[0] >= eg - 1e-6 and W - (b[0] + b[3]) >= eg - 1e-6  # holguras laterales >= edge_gap
        assert b[1] - plinth >= eg - 1e-6 and H - (b[1] + b[4]) >= eg - 1e-6
    for i, a in enumerate(fronts):
        for c in fronts[i + 1:]:
            ox = min(a[0] + a[3], c[0] + c[3]) - max(a[0], c[0])
            oy = min(a[1] + a[4], c[1] + c[4]) - max(a[1], c[1])
            assert not (ox > 1e-6 and oy > 1e-6), (a, c)  # sin solapes
            if ox > 1e-6:  # uno sobre otro: junta mínima door_gap
                assert max(a[1], c[1]) - min(a[1] + a[4], c[1] + c[4]) >= dg - 1e-6
            if oy > 1e-6:  # lado a lado
                assert max(a[0], c[0]) - min(a[0] + a[3], c[0] + c[3]) >= dg - 1e-6
    # Sobrante acotado: la fila de puertas y la pila de cajones ocupan el hueco con menos de 1 mm por pieza perdido
    doors = [b for p in res["parts"] if p["id"].startswith("m-door") for b in p["boxes"]]
    if doors:
        row = [b for b in doors if abs(b[1] - doors[0][1]) < 1e-6]
        used = sum(b[3] for b in row) + dg * (len(row) - 1) + 2 * eg
        assert 0 <= W - used < len(row) + 1e-6


@pytest.mark.parametrize("tpl", sorted(TEMPLATES))
def test_sin_interferencias_nuevas(tpl):
    """El reparto entero no crea interferencias ni piezas fuera del módulo respecto al cálculo sin reparto."""
    def errors(res):
        ctx = {"width": res["outer"]["width"], "height": res["outer"]["height"], "depth_total": res["outer"]["total_depth"],
               "back_mount": res["rules"]["back_mount"], "back_thickness": 3, "groove_depth": res["rules"]["groove_depth"]}
        return {(e["code"], tuple(sorted(e["parts"]))) for e in check_interference(res["parts"], ctx)}
    with_layout = errors(build(tpl))
    without = errors(build(tpl, rules={"integer_layout": False}))
    assert with_layout <= without, sorted(with_layout - without)


# ---------------------------------------------------------------- lo que no cambia

def test_taller_corte_de_estructura_sin_cambios():
    res = build("custom", rules={"edge_deduct_cut": True})
    side = part(res, "side")
    assert (side["cut_length"], side["cut_width"]) == (800, 399.6)  # canto 0,45: redondeo del paso 1.3, sin cambio
    door = part(res, "door")
    assert (door["cut_length"], door["cut_width"]) == (793, 593)


def test_fondos_sin_cambio():
    assert (part(build("custom"), "back")["length"], part(build("custom"), "back")["width"]) == (770, 570)


def test_regla_desactivable_en_el_modulo():
    res = build("base_drawers", module_rules={"integer_layout": False})
    assert part(res, "df1")["length"] == 253.7  # cálculo sin reparto entero (redondeo de lista a 0,1)


@pytest.mark.parametrize("tpl", sorted(TEMPLATES))
def test_perfil_original_sin_reparto_entero(tpl):
    assert "integer_layout" not in rules_for(LEGACY_PROFILE, {})
    assert "module_dims_decimal" not in codes(build(tpl, {"width": 601.5}, profile=LEGACY_PROFILE))
    golden = GOLDEN["modules"][f"v1|plantilla:{tpl}"]
    res = build(tpl, profile=LEGACY_PROFILE)
    assert json.loads(json.dumps(res["parts"])) == golden["parts"]  # mismas piezas que la foto golden


@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_proyectos_antiguos_identicos_a_la_foto(name):
    project, prefs = PROJECT_CASES[name]
    p = copy.deepcopy(project)
    p.pop("calc_profile", None)
    assert project_snapshot(p, prefs) == GOLDEN["projects"][name]
