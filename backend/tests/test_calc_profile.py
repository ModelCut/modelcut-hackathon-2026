"""Perfiles de cálculo por proyecto (fase 1, paso 1.1).

Comprueba que:
- los proyectos sin perfil (todos los existentes) y los de perfil "emergent-v1" dan EXACTAMENTE la foto golden;
- el perfil nuevo "ref-2026-11" aplica los fondos del paso 1.2 (ranura 4, inserción 3, 15 mm del borde trasero)
  y solo cambia las piezas que dependen del fondo; las medidas del despiece se comprueban con valores exactos;
- un perfil desconocido usa el cálculo original y lo avisa;
- las reglas de la empresa y del módulo siguen siendo editables y prevalecen sobre el perfil;
- las rutas reales de routes/projects.py: crear asigna el perfil nuevo, un PUT o una vista previa no lo cambian,
  duplicar lo conserva y restaurar una versión no lo toca;
- la decisión del carpintero de referencia sobre el redondeo CNC (hacia arriba) queda registrada y todavía no se aplica.
Datos ficticios; sin MongoDB, FastAPI ni credenciales (sustitutos en memoria).
"""
import asyncio
import copy
import importlib.util
import json
import re
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden_cases import GOLDEN_FILE, PROJECT_CASES, diff, project_snapshot  # noqa: E402
from engine import calc_profiles  # noqa: E402
from engine.calc_profiles import LEGACY_PROFILE, NEW_PROJECT_PROFILE, PROFILES  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
GOLDEN = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))


def with_profile(project, profile):
    p = copy.deepcopy(project)
    if profile is None:
        p.pop("calc_profile", None)
    else:
        p["calc_profile"] = profile
    return p


# ---------------------------------------------------------------- cálculo

@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
@pytest.mark.parametrize("profile", [None, LEGACY_PROFILE])
def test_proyectos_existentes_identicos_a_la_foto(name, profile):
    project, prefs = PROJECT_CASES[name]
    found = diff(GOLDEN["projects"][name], project_snapshot(with_profile(project, profile), prefs))
    assert not found, "El cálculo de un proyecto existente cambió:\n" + "\n".join(found)


# Piezas cuya medida depende del fondo (paso 1.2): el fondo, y lo que llega hasta su cara delantera.
BACK_DEPENDENT = ("-back", "-shelf", "-niche", "-dbs", "-dbb")


@pytest.mark.parametrize("name", sorted(PROJECT_CASES))
def test_perfil_nuevo_solo_cambia_piezas_que_dependen_del_fondo(name):
    project, prefs = PROJECT_CASES[name]
    snap = project_snapshot(with_profile(project, NEW_PROJECT_PROFILE), prefs)
    assert snap["calc_profile"] == NEW_PROJECT_PROFILE
    old = {p["id"]: p for p in GOLDEN["projects"][name]["parts"]}
    new = {p["id"]: p for p in snap["parts"]}
    assert set(old) == set(new)  # mismas piezas: el paso 1.2 no quita ni añade ninguna
    changed = {pid for pid in old if (old[pid]["length"], old[pid]["width"]) != (new[pid]["length"], new[pid]["width"])}
    # Paso 1.5 (H1/H2): también cambia el ALTO de las puertas de módulos con cajones o nicho; nunca su ancho.
    # Paso 1.4 (reparto entero): el alto de los frentes de cajón (253,7 -> 253) y, derivado de él, el de la caja.
    # (en puertas y frentes, length es el alto y width el ancho; en la trasera interior de la caja, width es el alto)
    fronts = {pid for pid in changed if re.search(r"-(door2?|df\d+)$", pid)}
    assert all(old[pid]["width"] == new[pid]["width"] for pid in fronts), sorted(fronts)
    boxes = {pid for pid in changed if pid.endswith("-dbf")}
    assert all(old[pid]["length"] == new[pid]["length"] for pid in boxes), sorted(boxes)
    changed -= fronts | boxes
    assert changed and all(pid.endswith(BACK_DEPENDENT) for pid in changed), sorted(changed)
    grooved = [pid for pid, p in old.items() if p["function"] == "Fondo ranurado"]
    assert grooved and all(pid in changed for pid in grooved)  # todos los fondos ranurados cambian
    assert not [pid for pid, p in old.items() if p["function"] == "Fondo clavado/atornillado" and pid in changed]


def test_perfil_desconocido_usa_el_original_y_avisa():
    project, prefs = PROJECT_CASES["cocina"]
    snap = project_snapshot(with_profile(project, "perfil-que-no-existe"), prefs)
    first = snap["warnings"].pop(0)
    assert first["code"] == "calc_profile_unknown" and first["level"] == "warning"
    assert "calc_profile" not in snap
    assert not diff(GOLDEN["projects"]["cocina"], snap)


@pytest.mark.parametrize("profile", [None, NEW_PROJECT_PROFILE])
def test_reglas_de_empresa_y_modulo_siguen_siendo_editables(profile):
    """Los valores del perfil son iniciales: la empresa y el módulo los sustituyen, en los dos perfiles."""
    project, prefs = PROJECT_CASES["cocina"]
    edited_prefs = copy.deepcopy(prefs)
    edited_prefs["rules"] = {"door_gap": 2, "groove_depth": 6}
    edited = with_profile(project, profile)
    edited["spaces"][0]["modules"][0]["rules"] = {"edge_gap": 2.5}
    base = project_snapshot(with_profile(project, profile), prefs)
    snap = project_snapshot(edited, edited_prefs)
    door = lambda s: next(p for p in s["parts"] if p["id"] == "c1-door")  # noqa: E731
    back = lambda s: next(p for p in s["parts"] if p["id"] == "c1-back")  # noqa: E731
    assert door(snap)["width"] != door(base)["width"]  # cambia con door_gap y edge_gap editados
    if profile is None:
        assert back(snap)["width"] == back(base)["width"] - 2 * (8 - 6)  # cálculo original: ranura de 8 a 6 mm
    else:
        assert back(snap)["width"] == back(base)["width"]  # perfil nuevo: el fondo depende de la inserción (3 mm)


def test_perfiles_y_valores_aplicados():
    assert PROFILES[LEGACY_PROFILE]["rule_overrides"] == {}
    applied = {"groove_depth": 4, "back_insert": 3, "back_inset": 15, "edge_deduct_cut": False, "edge_thickness_source": "catalog",
               "front_gaps": "uniform", "integer_layout": True}
    assert PROFILES[NEW_PROJECT_PROFILE]["rule_overrides"] == applied
    for key in (*applied, "edge_applied_by"):
        assert key not in PROFILES[NEW_PROJECT_PROFILE]["planned"]
    assert calc_profiles.rules_for(LEGACY_PROFILE, {"door_gap": 2}) == {"door_gap": 2}
    assert calc_profiles.rules_for(LEGACY_PROFILE, None) == {}  # el original no añade claves que el motor no recibía
    assert calc_profiles.rules_for(NEW_PROJECT_PROFILE, {"back_inset": 20, "edge_deduct_cut": True}) == {
        **applied, "back_inset": 20, "edge_deduct_cut": True}


# ---------------------------------------------------------------- paso 1.2: medidas del despiece de fondos

from engine.parametric import build_module  # noqa: E402
from golden_cases import THICKNESS  # noqa: E402

MOD_A = {"id": "m", "template": "custom", "params": {}}  # 600 x 800 x 400, 1 puerta, 1 estante, techo completo
NEW_RULES = calc_profiles.rules_for(NEW_PROJECT_PROFILE, {})


def _parts(res):
    return {p["id"][2:]: p for p in res["parts"]}


def _dims(p):
    return (p["length"], p["width"])


def test_modulo_a_original_sin_cambios():
    parts = _parts(build_module(MOD_A, THICKNESS, {}))
    assert _dims(parts["back"]) == (778, 578)
    assert _dims(parts["shelf"]) == (562, 367)
    assert parts["back"]["boxes"] == [[10, 10, 10, 578, 778, 3]]


def test_modulo_a_perfil_nuevo_medidas_de_fondo():
    res = build_module(MOD_A, THICKNESS, NEW_RULES)
    parts = _parts(res)
    # Fondo: interior 564 x 764 + 2 x 3 mm de inserción = 570 x 770
    assert _dims(parts["back"]) == (770, 570)
    assert parts["back"]["boxes"] == [[15, 15, 15, 570, 770, 3]]
    # Estante: profundidad útil 400 - (15 + 3) = 382, menos 20 de retranqueo = 362; ancho sin cambios
    assert _dims(parts["shelf"]) == (562, 362)
    assert parts["shelf"]["boxes"][0][2] == 18
    # Lo que no depende del fondo no cambia
    assert _dims(parts["side"]) == (800, 400)
    assert _dims(parts["bottom"]) == (564, 400) and _dims(parts["top"]) == (564, 400)
    assert _dims(parts["door"]) == (797, 597)
    assert not [w for w in res["warnings"] if w["level"] == "error"]


def test_fondo_deja_1_mm_libre_en_cada_ranura():
    res = build_module(MOD_A, THICKNESS, NEW_RULES)
    x, y, _, w, h, _ = _parts(res)["back"]["boxes"][0]
    t, gd, W, H = 18, 4, 600, 800
    assert x - (t - gd) == 1 and (W - t + gd) - (x + w) == 1  # laterales
    assert y - (t - gd) == 1 and (H - t + gd) - (y + h) == 1  # base y techo


def test_valores_del_fondo_editables_en_el_modulo():
    mod = {**MOD_A, "rules": {"back_insert": 2, "back_inset": 20}}
    parts = _parts(build_module(mod, THICKNESS, NEW_RULES))
    assert _dims(parts["back"]) == (768, 568)
    assert parts["back"]["boxes"][0][2] == 20
    assert _dims(parts["shelf"]) == (562, 357)  # 400 - 23 - 20


def test_insercion_mayor_que_la_ranura_es_error():
    res = build_module({**MOD_A, "rules": {"back_insert": 5}}, THICKNESS, NEW_RULES)
    errs = [w for w in res["warnings"] if w["code"] == "back_insert_invalid"]
    assert errs and errs[0]["level"] == "error"


def test_fondo_clavado_y_sin_fondo_no_usan_la_insercion():
    for mount in ("overlay", "none"):
        old = build_module(MOD_A, THICKNESS, {"back_mount": mount, "back_inset": 15})
        new = build_module(MOD_A, THICKNESS, {**NEW_RULES, "back_mount": mount})
        assert [_dims(p) for p in old["parts"]] == [_dims(p) for p in new["parts"]]


def test_v2_explicito_acepta_el_fondo_de_3_mm_en_ranura_de_4():
    # Llamada explícita a v2 solo para la comprobación de interferencias; no activa v2 en la aplicación.
    res = build_module(MOD_A, THICKNESS, NEW_RULES, engine_version="v2", edge_thickness={"body": 0.45, "front": 2})
    assert not [w for w in res["warnings"] if w["level"] == "error"], res["warnings"]


def test_decision_redondeo_cnc_hacia_arriba_registrada_y_no_aplicada():
    planned = PROFILES[NEW_PROJECT_PROFILE]["planned"]
    assert planned["cut_rounding"]["value"] == "up"
    assert planned["cut_rounding"]["step"] == "1.4"
    assert "cut_rounding" not in PROFILES[NEW_PROJECT_PROFILE]["rule_overrides"]


# ---------------------------------------------------------------- rutas reales con sustitutos en memoria

def _match(doc, flt):
    return all(doc.get(k) == v for k, v in flt.items() if not isinstance(v, dict))


class _Cursor:
    def __init__(self, docs):
        self.docs = docs

    def sort(self, *a, **k):
        return self

    def skip(self, n):
        return _Cursor(self.docs[n:])

    async def to_list(self, n):
        return [copy.deepcopy(d) for d in self.docs][:n]


class _Coll:
    def __init__(self):
        self.docs = []

    async def find_one(self, flt=None, *a, **k):
        hits = [d for d in self.docs if _match(d, flt or {})]
        return copy.deepcopy(hits[0]) if hits else None

    def find(self, flt=None, *a, **k):
        return _Cursor([d for d in self.docs if _match(d, flt or {})])

    async def insert_one(self, doc):
        self.docs.append(copy.deepcopy(doc))

    async def update_one(self, flt, upd, upsert=False):
        for d in self.docs:
            if _match(d, flt):
                d.update(copy.deepcopy(upd.get("$set", {})))
                return

    async def delete_many(self, flt):
        return None


class _DB:
    def __init__(self):
        self._c = {}

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self._c.setdefault(name, _Coll())


class _HTTPException(Exception):
    def __init__(self, status_code, detail=None):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail


class _Router:
    def __init__(self, **kw):
        pass

    def _deco(self, *a, **kw):
        return lambda f: f
    get = post = put = delete = _deco


def _load_project_routes():
    db = _DB()
    counter = {"n": 0}

    def new_id(prefix=""):
        counter["n"] += 1
        return f"{prefix}{counter['n']}"
    stubs = {
        "fastapi": types.SimpleNamespace(APIRouter=_Router, Depends=lambda *a, **k: None, HTTPException=_HTTPException),
        "fastapi.responses": types.SimpleNamespace(StreamingResponse=object),
        "core": types.ModuleType("core"),
        "core.db": types.SimpleNamespace(db=db, now_iso=lambda: "2026-11-22T00:00:00+00:00", new_id=new_id,
                                         clean=lambda d: {k: v for k, v in d.items() if k != "_id"} if d else d,
                                         audit=lambda *a, **k: None),
        "core.security": types.SimpleNamespace(require_member=None),
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location("projects_under_test", BACKEND / "routes" / "projects.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    db.companies.docs.append({"id": "co", "prefs": {"rules": {}}, "commercial": {}})
    return mod, db


USER = {"id": "u1", "company_id": "co"}


def run(coro):
    return asyncio.run(coro)


def test_crear_proyecto_asigna_el_perfil_nuevo():
    routes, db = _load_project_routes()
    doc = run(routes.create_project({"name": "Proyecto nuevo"}, USER))
    assert doc["calc_profile"] == NEW_PROJECT_PROFILE
    assert db.projects.docs[0]["calc_profile"] == NEW_PROJECT_PROFILE
    res = run(routes.get_project(doc["id"], USER))
    assert res["compute"]["calc_profile"] == NEW_PROJECT_PROFILE


def test_put_y_vista_previa_no_cambian_el_perfil():
    routes, db = _load_project_routes()
    doc = run(routes.create_project({"name": "P"}, USER))
    res = run(routes.update_project(doc["id"], {"name": "Editado", "calc_profile": LEGACY_PROFILE, "base_version": 1}, USER))
    assert res["project"]["name"] == "Editado"
    assert res["project"]["calc_profile"] == NEW_PROJECT_PROFILE  # calc_profile no es editable por PUT
    prev = run(routes.preview_project(doc["id"], {"calc_profile": LEGACY_PROFILE}, USER))
    assert prev["calc_profile"] == NEW_PROJECT_PROFILE


def test_proyecto_existente_sin_perfil_sigue_igual():
    routes, db = _load_project_routes()
    db.projects.docs.append({"id": "prj_old", "company_id": "co", "name": "Antiguo", "version": 3,
                             "spaces": [{"id": "s", "measurements_confirmed": True, "modules": []}]})
    res = run(routes.get_project("prj_old", USER))
    assert "calc_profile" not in res["project"]
    assert "calc_profile" not in res["compute"]  # cálculo original, sin la clave nueva
    upd = run(routes.update_project("prj_old", {"name": "Antiguo editado", "base_version": 3}, USER))
    assert "calc_profile" not in upd["project"]  # editar no le asigna perfil
    dup = run(routes.duplicate("prj_old", USER))
    assert "calc_profile" not in dup  # duplicar conserva "sin perfil"


def test_duplicar_y_restaurar_conservan_el_perfil_nuevo():
    routes, db = _load_project_routes()
    doc = run(routes.create_project({"name": "P"}, USER))
    dup = run(routes.duplicate(doc["id"], USER))
    assert dup["calc_profile"] == NEW_PROJECT_PROFILE
    run(routes.update_project(doc["id"], {"name": "v2", "base_version": 1}, USER))
    vid = db.project_versions.docs[0]["id"]
    restored = run(routes.restore_version(doc["id"], vid, USER))
    assert restored["project"]["calc_profile"] == NEW_PROJECT_PROFILE
    assert "calc_profile" not in routes.EDITABLE


# ---------------------------------------------------------------- paso 1.3: cantos (proveedor o taller)

ETH = {"body": 0.45, "front": 2}  # cantos ficticios del catálogo de prueba
TALLER = {"edge_deduct_cut": True}  # configuración existente «Descontar canto en medida de corte»
MOD_B = {"id": "m", "template": "custom", "params": {"doors": 2}}
MOD_C = {"id": "m", "template": "base_drawers", "params": {}}


def _cut(p):
    return (p["cut_length"], p["cut_width"])


def _build(mod, rules=None, eth=ETH):
    return build_module(mod, THICKNESS, {**NEW_RULES, **(rules or {})}, edge_thickness=eth)


def test_proveedor_por_defecto_corte_igual_a_medida_final():
    for mod in (MOD_A, MOD_B, MOD_C):
        res = _build(mod)
        for p in res["parts"]:
            assert _cut(p) == _dims(p), p["id"]
        assert not [w for w in res["warnings"] if w["level"] == "error"]


@pytest.mark.parametrize("mod, expected", [
    (MOD_A, {"side": (800, 399.6), "bottom": (564, 399.6), "top": (564, 399.6), "back": (770, 570),
             "shelf": (562, 361.6), "door": (793, 593)}),
    (MOD_B, {"door": (793, 293), "side": (800, 399.6)}),
    # Paso 1.4 (reparto entero): frentes de 253 (no 253,7) y caja de 203 de alto (derivada del frente).
    (MOD_C, {"side": (770, 559.6), "bottom": (564, 559.6), "rail": (564, 100), "df1": (249, 593), "df3": (249, 593),
             "dbs": (449.6, 203), "dbf": (508, 203), "dbb": (450, 538), "plinth": (600, 97.6)}),
])
def test_taller_descuenta_el_espesor_real_y_redondea_hacia_arriba(mod, expected):
    prov, taller = _parts(_build(mod)), _parts(_build(mod, TALLER))
    for pid, cut in expected.items():
        assert _cut(taller[pid]) == cut, pid
    for pid in prov:  # la medida final del diseño no cambia
        assert _dims(taller[pid]) == _dims(prov[pid]), pid
        assert taller[pid]["edge_m"] == prov[pid]["edge_m"], pid
        assert taller[pid]["boxes"] == prov[pid]["boxes"], pid


def test_taller_usa_el_canto_seleccionado_no_un_valor_fijo():
    door = lambda eth: _parts(_build(MOD_A, TALLER, eth))["door"]  # noqa: E731
    assert _cut(door({"body": 0.45, "front": 1})) == (795, 595)
    assert _cut(door({"body": 0.45, "front": "2"})) == (793, 593)  # espesor guardado como texto
    assert _cut(_parts(_build(MOD_A, TALLER, {"body": 1, "front": 2}))["side"]) == (800, 399)


def test_configuracion_por_modulo():
    mod = {**MOD_A, "rules": TALLER}
    assert _cut(_parts(_build(mod))["door"]) == (793, 593)
    mod = {**MOD_A, "rules": {"edge_deduct_cut": False}}  # empresa en taller, este módulo con proveedor
    assert _cut(_parts(_build(mod, TALLER))["door"]) == (797, 597)


@pytest.mark.parametrize("eth, kind", [({"body": 0.45}, "front"), ({"front": 2}, "body"), ({}, None),
                                       ({"body": 0.45, "front": ""}, "front"), ({"body": 0.45, "front": "x"}, "front"),
                                       ({"body": 0.45, "front": 0}, "front")])
def test_taller_sin_espesor_es_error_de_fabricacion(eth, kind):
    res = _build(MOD_A, TALLER, eth)
    errs = [w for w in res["warnings"] if w["code"] == "edge_thickness_missing"]
    assert errs and all(w["level"] == "error" for w in errs)
    if kind:
        assert [w["edge"] for w in errs] == [kind]
    parts = _parts(res)
    if kind == "front":
        assert _cut(parts["door"]) == (797, 597)  # sin espesor no se descuenta nada (no se inventa)
        assert _cut(parts["side"]) == (800, 399.6)


def test_proveedor_sin_espesor_no_es_error():
    res = _build(MOD_A, None, {})
    assert not [w for w in res["warnings"] if w["level"] == "error"]


def test_perfil_original_ignora_el_catalogo():
    res = build_module(MOD_A, THICKNESS, TALLER, edge_thickness=ETH)
    assert _cut(_parts(res)["door"]) == (796.1, 596.1)  # 0,45 fijo, como siempre
    assert _cut(_parts(build_module(MOD_A, THICKNESS, {}, edge_thickness=ETH))["door"]) == (797, 597)


def test_proyecto_taller_por_empresa_y_canto_faltante():
    project, prefs = PROJECT_CASES["bano"]  # la empresa del baño tiene «Descontar canto» activado
    snap = project_snapshot(with_profile(project, NEW_PROJECT_PROFILE), prefs)
    door = next(p for p in snap["parts"] if p["id"] == "b2-door")
    assert (door["cut_length"], door["cut_width"]) == (door["length"] - 4, door["width"] - 4)  # canto de frente 2 mm
    errors = lambda s: sorted(w["code"] for w in s["warnings"] if w["level"] == "error")  # noqa: E731
    assert errors(snap) == errors(GOLDEN["projects"]["bano"])  # con canto real no aparece ningún error nuevo
    broken = copy.deepcopy(prefs)
    broken["default_materials"]["edge_front"] = "canto_inexistente"
    snap = project_snapshot(with_profile(project, NEW_PROJECT_PROFILE), broken)
    assert "edge_thickness_missing" in errors(snap)
    assert snap["fabricable"] is False
    # Proyecto sin otros errores (cocina) en taller: el canto faltante es lo único que lo vuelve no fabricable
    cocina, cprefs = PROJECT_CASES["cocina"]
    cprefs = copy.deepcopy(cprefs)
    cprefs["rules"] = {"edge_deduct_cut": True}
    ok = project_snapshot(with_profile(cocina, NEW_PROJECT_PROFILE), cprefs)
    cprefs["default_materials"]["edge_front"] = "canto_inexistente"
    ko = project_snapshot(with_profile(cocina, NEW_PROJECT_PROFILE), cprefs)
    assert ok["fabricable"] is True and "edge_thickness_missing" not in errors(ok)
    assert ko["fabricable"] is False and set(errors(ko)) == {"edge_thickness_missing"}
    old = project_snapshot(with_profile(project, None), broken)  # proyecto antiguo: sin error nuevo
    assert not any(w["code"] == "edge_thickness_missing" for w in old["warnings"])
