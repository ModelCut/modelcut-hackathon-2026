"""DEV-028d: aptitud para fabricar, fabricación directa, aprobación manual y continuidad de las órdenes.

- fabrication.py: motivos concretos (espacio, módulo, piezas) a partir del resultado del motor, sin cambiarlo. Las
  medidas sin confirmar ya no impiden fabricar (decisión del 2026-11-25), tampoco en revisiones guardadas antes.
- Orden de fabricación: desde una cotización aprobada o directa (diseño guardado o el de una revisión no aprobada), con
  las mismas validaciones; sin cotizaciones ni aprobaciones ficticias; copia inmutable del diseño y de su despiece;
  origen y responsable; sin duplicados por diseño entre recorridos; aislamiento por empresa; CSV de la orden.
- Cotización: compartir una revisión no apta exige confirmarlo; aprobación registrada por el carpintero, distinta de la
  del portal, también desde un borrador (que queda congelado).
- Avisos de precio: nada que avisar de lo que el cliente suministra.
Sin MongoDB, FastAPI ni credenciales: rutas reales con sustitutos en memoria (test_calc_profile, test_quote_commercial).
"""
import csv
import io
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fabrication  # noqa: E402
from fabrication import drop_justified_price_warnings, effective, fabrication_check, not_fabricable_message  # noqa: E402
from test_calc_profile import USER, _HTTPException, run  # noqa: E402
from test_part_measures import _mo_setup  # noqa: E402
import test_quote_commercial as QC  # noqa: E402


# ---------------------------------------------------------------- motivos
SPACES = [{"id": "s1", "name": "Cocina", "measurements_confirmed": False, "modules": [{"id": "m1", "name": "Bajo"}]},
          {"id": "s2", "name": "Baño", "measurements_confirmed": True, "modules": [{"id": "m2", "name": "Lavamanos"}]}]
COMPUTE = {"parts": [{"id": "m2-shelf", "name": "Estante"}],
           "warnings": [{"level": "error", "code": "shelves_no_space", "module_id": "m2", "parts": ["m2-shelf"], "msg": "9 entrepaños…"},
                        {"level": "warning", "code": "cut_decimal", "module_id": "m1", "msg": "Bajo: medidas con decimales…"},
                        {"level": "warning", "code": "obstacle", "module_id": "m1", "msg": "no impide fabricar"},
                        {"level": "error", "code": "collision", "module_ids": ["m1", "m2"], "msg": "Colisión…"},
                        {"level": "error", "code": "no_fit", "msg": "«Lateral» (2500×600) no cabe…"}]}


def test_motivos_con_espacio_modulo_y_piezas_sin_medidas_sin_confirmar():
    chk = fabrication_check(SPACES, COMPUTE)
    got = [(i["code"], i["space_name"], i["module_name"], i["parts"]) for i in chk["issues"]]
    assert chk["ok"] is False and got == [("shelves_no_space", "Baño", "Lavamanos", ["Estante"]), ("cut_decimal", "Cocina", "Bajo", []),
                                          ("collision", "Cocina", "Bajo", []), ("no_fit", None, None, [])]
    assert fabrication_check(SPACES, {"warnings": [], "parts": []}) == {"ok": True, "issues": []}  # sin confirmar: apto


def test_la_comprobacion_de_medidas_se_conserva_desactivada(monkeypatch):
    monkeypatch.setattr(fabrication, "REQUIRE_CONFIRMED_MEASUREMENTS", True)
    chk = fabrication_check(SPACES, {"warnings": [], "parts": []})
    assert [i["msg"] for i in chk["issues"]] == ["Medidas sin confirmar en obra en «Cocina»."]


def test_revisiones_guardadas_sin_el_motivo_antiguo():
    old = {"ok": False, "issues": [{"code": "measurements_unconfirmed", "msg": "Medidas sin confirmar en obra en «Cocina»."}]}
    assert effective(old) == {"ok": True, "issues": []}
    mixed = {"ok": False, "issues": [*old["issues"], {"code": "collision", "msg": "x"}]}
    assert effective(mixed) == {"ok": False, "issues": [{"code": "collision", "msg": "x"}]}
    assert effective(None) is None


def test_mensaje_del_servidor_resume_los_motivos():
    chk = {"issues": [{"msg": f"M{i}."} for i in range(7)]}
    assert not_fabricable_message(chk) == "El diseño no está listo para fabricar (7 motivo(s)): M0. M1. M2. M3. M4. (+2 más)"


# ---------------------------------------------------------------- avisos de precio de lo suministrado por el cliente
def test_sin_aviso_de_precio_de_lo_que_suministra_el_cliente():
    mats = {"m_a": {"name": "Tablero A"}, "m_b": {"name": "Tablero B"}}
    c = {"pricing": {"lines": [{"key": "board:m_a", "justification": "client_supplied"}, {"key": "board:m_b"},
                               {"key": "hw:h1", "justification": "not_applicable"}, {"key": "hw:h2", "justification": "pending"}]},
         "warnings": [{"code": "no_price", "msg": "El material «Tablero A» no tiene precio configurado."},
                      {"code": "no_price", "msg": "El material «Tablero B» no tiene precio configurado."},
                      {"code": "hardware_no_price", "hardware_id": "h1", "msg": "h1"},
                      {"code": "hardware_no_price", "hardware_id": "h2", "msg": "h2"},
                      {"code": "collision", "msg": "otro aviso"}]}
    drop_justified_price_warnings(c, mats)
    assert [w["msg"] for w in c["warnings"]] == ["El material «Tablero B» no tiene precio configurado.", "h2", "otro aviso"]


# ---------------------------------------------------------------- orden de fabricación
def test_desde_cotizacion_como_antes_y_sin_duplicados():
    routes, db = _mo_setup(600)
    mo = run(routes.create_mo("prj1", {"quote_id": "q1"}, USER))
    assert mo["source"] == "quote" and mo["quote_id"] == "q1" and mo["revision"] == 1 and mo["created_by"] == "u1"
    assert "parts" not in mo and db.manufacturing_orders.docs[0]["parts"]  # despiece guardado con la orden
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"quote_id": "q1"}, USER))
    assert e.value.status_code == 409 and len(db.manufacturing_orders.docs) == 1


def test_directa_sin_cotizacion_ni_aprobacion_y_sin_confirmar_medidas():
    routes, db = _mo_setup(600)
    db.projects.docs[0]["spaces"][0]["measurements_confirmed"] = False  # ya no bloquea
    quotes_before = [dict(q) for q in db.quotes.docs]
    mo = run(routes.create_mo("prj1", {"source": "direct"}, USER))
    assert mo["source"] == "direct" and mo["quote_id"] is None and mo["quote_number"] is None and mo["revision"] is None
    fp = mo["design_fingerprint"]
    assert mo["design_quote"] is None and mo["project_version"] == 1 and len(fp) == 32 and mo["dedupe_key"] == f"co:design:prj1:{fp}"
    assert db.quotes.docs == quotes_before  # ninguna cotización creada ni modificada
    assert db.projects.docs[0]["spaces"][0]["measurements_confirmed"] is False  # sin confirmaciones ficticias
    with pytest.raises(_HTTPException) as e:  # mismo diseño: no se duplica
        run(routes.create_mo("prj1", {"source": "direct"}, USER))
    assert e.value.status_code == 409
    db.projects.docs[0]["spaces"][0]["modules"][0]["params"]["width"] = 700  # cambio técnico real
    db.projects.docs[0]["version"] = 2
    mo2 = run(routes.create_mo("prj1", {"source": "direct"}, USER))
    assert mo2["design_fingerprint"] != fp and len(db.manufacturing_orders.docs) == 2
    assert db.manufacturing_orders.docs[0]["design"]["spaces"][0]["modules"][0]["params"]["width"] == 600  # copia inmutable


def test_sin_duplicados_entre_recorridos_aunque_suba_la_version():
    """Incidencia de la validación: orden desde Costes (versión 10) y otra desde Cotización (versión 14) del mismo
    diseño. Los guardados de precios, condiciones o etapa visitada suben la versión, pero no cambian el diseño."""
    routes, db = _mo_setup(600)
    db.projects.docs[0]["version"] = 10
    run(routes.create_mo("prj1", {"source": "direct"}, USER))
    db.projects.docs[0].update({"version": 14, "last_step": "quotes", "pricing": {"line_settings": {"labor": {"unit": 50000}}},
                                "commercial": {"margin_pct": 40}, "name": "Otro nombre"})
    db.quotes.docs[0]["project_version"] = 14
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"quote_id": "q1"}, USER))
    assert e.value.status_code == 409 and len(db.manufacturing_orders.docs) == 1
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"source": "direct"}, USER))
    assert e.value.status_code == 409


def test_cambio_de_ajustes_de_corte_es_un_cambio_tecnico():
    routes, db = _mo_setup(600)
    run(routes.create_mo("prj1", {"source": "direct"}, USER))
    db.projects.docs[0]["cut_settings"] = {"kerf": 3}
    assert run(routes.create_mo("prj1", {"source": "direct"}, USER))["source"] == "direct"


def test_ordenes_anteriores_sin_huella_tambien_cuentan():
    routes, db = _mo_setup(600)
    run(routes.create_mo("prj1", {"source": "direct"}, USER))
    db.manufacturing_orders.docs[0].pop("design_fingerprint")  # orden guardada antes de esta corrección (con despiece)
    db.manufacturing_orders.docs[0]["dedupe_key"] = "co:design:prj1:10"
    db.projects.docs[0]["version"] = 14
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"source": "direct"}, USER))
    assert e.value.status_code == 409
    listed = run(routes.list_mo("prj1", USER))[0]
    assert listed["design_fingerprint"] and "parts" not in listed  # la interfaz también la reconoce


def test_huella_ignora_orden_y_lo_no_tecnico():
    from fabrication import design_fingerprint
    a = [{"id": "p1", "length": 600, "width": 400, "qty": 2, "module_name": "Bajo"}, {"id": "p2", "length": 300, "width": 200, "qty": 1}]
    b = [{**a[1], "function": "x"}, {**a[0], "module_name": "Otro nombre"}]
    assert design_fingerprint(a) == design_fingerprint(b) == design_fingerprint(a, {"kerf": 4, "trim": 10, "priority": "min_waste"})
    assert design_fingerprint(a) != design_fingerprint([{**a[0], "length": 601}, a[1]])
    assert design_fingerprint(a) != design_fingerprint(a, {"trim": 12})


def test_directa_desde_una_revision_no_aprobada_usa_su_diseno():
    routes, db = _mo_setup(600)
    q = db.quotes.docs[0]
    q.update({"status": "sent", "project_version": 1})  # la versión solo se registra; los duplicados van por huella
    db.projects.docs[0].update({"version": 5})
    db.projects.docs[0]["spaces"][0]["modules"][0]["params"]["width"] = 800  # el proyecto cambió después
    mo = run(routes.create_mo("prj1", {"source": "direct", "quote_id": "q1"}, USER))
    assert mo["source"] == "direct" and mo["quote_id"] is None  # sin aprobación comercial
    assert mo["design_quote"] == {"id": "q1", "number": "C-1", "revision": 1} and mo["project_version"] == 1
    assert mo["design"]["spaces"][0]["modules"][0]["params"]["width"] == 600  # diseño de la revisión, no el actual
    assert db.quotes.docs[0]["status"] == "sent"  # la cotización no se aprueba
    q["status"] = "superseded"
    db.manufacturing_orders.docs.clear()
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"source": "direct", "quote_id": "q1"}, USER))
    assert e.value.status_code == 400


def test_directa_con_las_mismas_validaciones():
    routes, db = _mo_setup(601.5)  # perfil nuevo: corte con decimales
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"source": "direct"}, USER))
    assert e.value.status_code == 400 and "no está listo para fabricar" in e.value.detail and "milímetros enteros" in e.value.detail
    db.projects.docs[0]["spaces"] = [{"id": "s1", "name": "Vacío", "measurements_confirmed": True, "modules": []}]
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"source": "direct"}, USER))
    assert e.value.status_code == 400 and e.value.detail == "Agrega al menos un mueble antes de fabricar."
    assert not db.manufacturing_orders.docs


def test_aislamiento_entre_empresas():
    routes, db = _mo_setup(600)
    other = {"id": "u9", "company_id": "otra"}
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"source": "direct"}, other))
    assert e.value.status_code == 404
    db.projects.docs.append({**db.projects.docs[0], "company_id": "otra"})
    with pytest.raises(_HTTPException) as e:
        run(routes.create_mo("prj1", {"quote_id": "q1"}, other))
    assert e.value.status_code == 400 and not db.manufacturing_orders.docs
    mo = run(routes.create_mo("prj1", {"source": "direct"}, USER))
    for call in (routes.get_mo(mo["id"], other), routes.export_mo_parts(mo["id"], user=other)):
        with pytest.raises(_HTTPException) as e:
            run(call)
        assert e.value.status_code == 404


def test_ver_y_csv_de_la_orden_usan_su_copia():
    routes, db = _mo_setup(600)
    mo = run(routes.create_mo("prj1", {"source": "direct"}, USER))
    db.projects.docs[0]["spaces"][0]["modules"][0]["params"]["width"] = 900  # el diseño editable cambia
    full = run(routes.get_mo(mo["id"], USER))
    assert full["parts_source"] == "stored" and full["project_name"] == "P"
    assert full["parts"] == db.manufacturing_orders.docs[0]["parts"]
    assert all(p["module_id"] == "m1" for p in full["parts"]) and max(p["length"] for p in full["parts"]) < 900
    assert "parts" not in run(routes.list_mo("prj1", USER))[0]


def test_orden_anterior_sin_despiece_guardado_se_recalcula_de_su_copia():
    routes, db = _mo_setup(600)
    mo = run(routes.create_mo("prj1", {"quote_id": "q1"}, USER))
    db.manufacturing_orders.docs[0].pop("parts")
    db.manufacturing_orders.docs[0].pop("names")
    full = run(routes.get_mo(mo["id"], USER))
    assert full["parts_source"] == "recomputed" and full["parts"]


def test_el_calculo_incluye_los_motivos():
    routes, db = _mo_setup(600)
    db.projects.docs[0]["spaces"][0]["measurements_confirmed"] = False
    res = run(routes.get_project("prj1", USER))
    fab = res["compute"]["fabrication"]
    assert fab["ok"] is True and fab["issues"] == [] and len(fab["design_fingerprint"]) == 32


# ---------------------------------------------------------------- cotización: aviso y aprobación manual
NOT_FAB = {"ok": False, "issues": [{"code": "collision", "msg": "Colisión entre «A» y «B»."}]}


def _quotes(status="draft", fab=None):
    R, db = QC.setup(status=status)

    async def _audit(*a, **k):
        return None
    R.audit = _audit
    if fab is not None:
        db.quotes.docs[0]["snapshot"]["fabrication"] = fab
    return R, db


def test_compartir_una_revision_no_apta_exige_confirmacion():
    R, db = _quotes(fab=NOT_FAB)
    for call in (lambda: R.share("q1", user=QC.USER), lambda: R.mark_sent("q1", {"channel": "otro"}, user=QC.USER),
                 lambda: R.quote_pdf("q1", user=QC.USER)):
        d = QC.expect_409(call(), "fabrication_confirmation_required")
        assert d["issues"] == NOT_FAB["issues"]
    with pytest.raises(QC._HTTPException) as e:
        run(R.fabrication_confirm("q1", {}, user=QC.USER))
    assert e.value.status_code == 400
    q = run(R.fabrication_confirm("q1", {"acknowledged": True}, user=QC.USER))
    assert q["fabrication_ack"]["user_id"] == "u1" and q["history"][-1]["event"] == "fabrication_warning_confirmed"
    assert run(R.share("q1", user=QC.USER))["status"] == "shared"


def test_revision_antigua_solo_con_medidas_sin_confirmar_no_pide_confirmacion():
    R, _ = _quotes(fab={"ok": False, "issues": [{"code": "measurements_unconfirmed", "msg": "Medidas sin confirmar en obra en «Cocina»."}]})
    assert run(R.share("q1", user=QC.USER))["status"] == "shared"


def test_revision_apta_o_anterior_sin_aviso():
    R, _ = _quotes(fab={"ok": True, "issues": []})
    assert run(R.share("q1", user=QC.USER))["status"] == "shared"
    R, _ = _quotes()  # cotización anterior a DEV-028d: sin datos de fabricación
    assert run(R.share("q1", user=QC.USER))["status"] == "shared"


def test_aprobacion_manual_desde_borrador_lo_congela():
    R, db = _quotes(status="draft")
    q = run(R.approve_manual("q1", {"channel": "telefono", "name": "Ana", "acknowledged": True}, user=QC.USER))
    assert q["status"] == "approved" and q["formalized_at"] and q["response"]["formalized"] is True
    with pytest.raises(QC._HTTPException) as e:  # ya no se edita
        run(R.update_quote("q1", {"title": "otro"}, user=QC.USER))
    assert e.value.status_code == 409


@pytest.mark.parametrize("body, code", [({"channel": "fax", "name": "Ana", "acknowledged": True}, 400),
                                        ({"channel": "correo", "name": "  ", "acknowledged": True}, 400),
                                        ({"channel": "correo", "name": "Ana"}, 400)])
def test_aprobacion_manual_valida_los_datos(body, code):
    R, db = _quotes(status="sent")
    with pytest.raises(QC._HTTPException) as e:
        run(R.approve_manual("q1", body, user=QC.USER))
    assert e.value.status_code == code and db.quotes.docs[0]["status"] == "sent"


def test_aprobacion_manual_registrada_y_distinta_del_portal():
    R, db = _quotes(status="sent")
    user = {**QC.USER, "name": "Carpintero Uno"}
    q = run(R.approve_manual("q1", {"channel": "presencial", "name": " Ana ", "note": "Firmó en el taller", "acknowledged": True}, user=user))
    r = q["response"]
    assert q["status"] == "approved" and "formalized_at" not in q
    assert (r["source"], r["channel"], r["name"], r["revision"], r["user_id"], r["user_name"], r["comment"]) == \
        ("carpenter", "presencial", "Ana", 1, "u1", "Carpintero Uno", "Firmó en el taller")
    assert "ip" not in r and "user_agent" not in r
    assert q["history"][-1]["event"] == "approved_manual" and q["history"][-1]["channel"] == "presencial"
    assert db.projects.docs[0]["status"] == "cotizacion_aprobada"
    pub = R._public_response(r)  # el portal no ve la nota interna ni el usuario
    assert pub["comment"] == "" and pub["source"] == "carpenter" and "user_id" not in pub and "channel" not in pub
    with pytest.raises(QC._HTTPException) as e:  # no se aprueba dos veces
        run(R.approve_manual("q1", {"channel": "whatsapp", "name": "Ana", "acknowledged": True}, user=user))
    assert e.value.status_code == 409


def test_cotizar_despues_de_fabricar_no_retrocede_el_proyecto():
    R, db = _quotes(status="sent")
    db.projects.docs[0]["status"] = "fabricacion"
    run(R.approve_manual("q1", {"channel": "correo", "name": "Ana", "acknowledged": True}, user=QC.USER))
    assert db.projects.docs[0]["status"] == "fabricacion"


def test_aprobacion_del_portal_sin_cambios():
    R, _ = _quotes()
    r = {"action": "approve", "name": "Ana", "comment": "ok", "at": "x", "revision": 1, "ip": "1.2.3.4", "user_agent": "UA"}
    assert R._public_response(r) == {"action": "approve", "name": "Ana", "comment": "ok", "at": "x", "revision": 1}


def test_csv_de_la_orden_en_el_formato_del_proyecto():
    routes, db = _mo_setup(600)
    mo = run(routes.create_mo("prj1", {"source": "direct"}, USER))
    stored = db.manufacturing_orders.docs[0]
    txt = routes.parts_csv(stored["parts"], stored["names"]["materials"], stored["names"]["edgebands"], "en")
    rows = list(csv.reader(io.StringIO(txt), delimiter=";"))
    assert rows[0][:2] == ["Module", "Part"] and len(rows) == 1 + len(stored["parts"])
    assert mo["id"]
