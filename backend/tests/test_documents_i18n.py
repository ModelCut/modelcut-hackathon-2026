"""DEV-028d: documentos que escribe el backend (CSV del despiece y PDF de la cotización) en español o en inglés.

Solo cambian encabezados, etiquetas y los textos predeterminados de ModelCut (nombres de pieza del motor, plantillas,
catálogo genérico, «Espacio N», tipo de encimera). Medidas, cantos, importes, identificadores y lo que escribió el
carpintero no cambian. Sin MongoDB ni credenciales.
"""
import csv
import io
import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import doc_i18n  # noqa: E402
from test_calc_profile import _load_project_routes  # noqa: E402

ENGINE = (lambda s: json.loads(s[s.index("{", s.index("export const ENGINE_EN =")):s.rindex("}") + 1]))(
    (BACKEND.parent / "frontend" / "src" / "lib" / "i18n" / "engine.en.js").read_text(encoding="utf-8"))
R, _ = _load_project_routes()

MATS = {"m1": {"name": "Melamina Blanco 18 mm"}, "m2": {"name": "Roble del carpintero"}}
EDGES = {"e1": {"name": "Canto PVC Blanco 0.45 mm"}}
PARTS = [
    {"id": "p1", "module_name": "Mueble bajo con puertas", "name": "Lateral", "qty": 2, "length": 720, "width": 560, "cut_length": 720,
     "cut_width": 560, "thickness": 18, "material_id": "m1", "grain": "length", "edges": {"L1": 1, "L2": 0, "W1": 0, "W2": 0}, "edgeband_id": "e1"},
    {"id": "p2", "module_name": "Mi cocina", "name": "Frente cajón 2", "qty": 1, "length": 596.5, "width": 254, "cut_length": 596.5,
     "cut_width": 254, "thickness": 18, "material_id": "m2", "grain": "none", "edges": {"L1": 1, "L2": 1, "W1": 1, "W2": 1}, "edgeband_id": None},
]


def rows(lang):
    return list(csv.reader(io.StringIO(R.parts_csv(PARTS, MATS, EDGES, lang)), delimiter=";"))


@pytest.mark.parametrize("lang", [None, "", "es", "fr", "EN"])
def test_csv_espanol_por_defecto(lang):
    r = rows(lang)
    assert r[0][:3] == ["Módulo", "Pieza", "Cant."] and r[0][9] == "Veta"
    assert r[1][:2] == ["Mueble bajo con puertas", "Lateral"] and r[1][8] == "Melamina Blanco 18 mm" and r[1][9] == "Largo"
    assert r[2][9] == "Sin veta"


def test_csv_ingles_sin_cambiar_medidas_ni_datos_propios():
    es, en = rows("es"), rows("en")
    assert en[0] == ["Module", "Part", "Qty", "Final length", "Final width", "Cut length", "Cut width", "Thickness", "Material",
                     "Grain", "Edge L1", "Edge L2", "Edge W1", "Edge W2", "Edge banding", "ID"]
    assert len(en[0]) == len(es[0])
    assert en[1][:2] == ["Base cabinet with doors", "Side panel"]
    assert en[1][8] == "White melamine 18 mm" and en[1][9] == "Length" and en[1][14] == "White PVC edge banding 0.45 mm"
    assert en[2][:2] == ["Mi cocina", "Drawer front 2"]  # nombre del carpintero intacto
    assert en[2][8] == "Roble del carpintero" and en[2][9] == "No grain"
    for a, b in zip(es[1:], en[1:]):  # medidas, cantos e identificadores idénticos
        assert [a[i] for i in (2, 3, 4, 5, 6, 7, 10, 11, 12, 13, 15)] == [b[i] for i in (2, 3, 4, 5, 6, 7, 10, 11, 12, 13, 15)]


def test_nombres_de_pieza_iguales_que_el_frontend():
    assert doc_i18n.PARTS_EN == ENGINE["parts"]
    assert doc_i18n.part_name("Grupo de veta (3 piezas)", "en") == "Grain group (3 parts)"
    assert doc_i18n.part_name("Pieza propia 2", "en") == "Pieza propia 2"
    assert doc_i18n.part_name("Lateral", "es") == "Lateral"


def test_pdf_textos_predeterminados():
    d = "600 × 870 × 560 mm · Estructura: Melamina Blanco 18 mm · Frentes: Roble del carpintero"
    assert doc_i18n.localize_detail(d, "en") == "600 × 870 × 560 mm · Carcass: White melamine 18 mm · Fronts: Roble del carpintero"
    assert doc_i18n.localize_detail(d, "es") == d
    assert doc_i18n.space_name("Espacio 2", "en") == "Space 2" and doc_i18n.space_name("Cocina", "en") == "Cocina"
    assert doc_i18n.space_name("Espacio 2", "es") == "Espacio 2"
    assert doc_i18n.countertop_type("granito", "en") == "granite" and doc_i18n.countertop_type("granito", "es") == "granito"
