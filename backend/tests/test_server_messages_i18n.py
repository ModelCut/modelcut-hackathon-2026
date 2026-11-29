"""DEV-028b: cada mensaje que el backend muestra al usuario tiene traducción en el frontend.

Los mensajes se traducen al mostrarlos (frontend/src/lib/i18n/server.en.js); el backend no cambia. Esta prueba lee el
código del backend (sin ejecutarlo: sin MongoDB, FastAPI ni credenciales) y comprueba:
- errores (HTTPException), textos de actividad del CRM, notificaciones y avisos comerciales: frase exacta o patrón;
- los mensajes armados con valores (f-strings y concatenaciones) están en la lista de abajo con un ejemplo; si aparece
  uno nuevo, la prueba falla hasta que se traduzca y se añada aquí;
- los textos predeterminados del sistema (frontend/src/lib/i18n/system.js) coinciden con seed.py, las plantillas del
  motor y las etapas de la orden de fabricación, y el PDF traduce los que imprime.
"""
import ast
import json
import re
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
FRONT_I18N = BACKEND.parent / "frontend" / "src" / "lib" / "i18n"
sys.path.insert(0, str(BACKEND))


def _js_object(path, name):
    """Objeto JSON estricto de un módulo JS `export const NAME = {...};`."""
    src = path.read_text(encoding="utf-8")
    start = src.index("{", src.index(f"export const {name} ="))
    return json.loads(src[start:src.rindex("}") + 1])


SERVER = _js_object(FRONT_I18N / "server.en.js", "SERVER_EN")
SYSTEM = _js_object(FRONT_I18N / "system.js", "SYSTEM_TEXTS")
PATTERNS = [(re.compile(p), flags, tpl) for p, flags, tpl in SERVER["patterns"]]


def translated(msg):
    """Réplica de tServer (lib/i18n.js) para comprobar cobertura: True si la frase exacta o algún patrón la cambia."""
    if msg in SERVER["exact"]:
        return True
    out = msg
    for rx, flags, tpl in PATTERNS:
        out = rx.sub(lambda m: "§", out, count=0 if "g" in flags else 1)
    return out != msg


FILES = sorted([*BACKEND.glob("routes/*.py"), BACKEND / "core/security.py", BACKEND / "ai/service.py",
                BACKEND / "engine/quote_checks.py", BACKEND / "engine/rule_values.py"])


def _kind(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return "const", node.value
    if isinstance(node, ast.JoinedStr):
        return "fstr", "".join(v.value if isinstance(v, ast.Constant) else "{" + ast.unparse(v.value) + "}" for v in node.values)
    return "other", ast.unparse(node)


def collect():
    found = []
    for f in FILES:
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                name = n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else ""
                if name == "HTTPException" and len(n.args) >= 2:
                    found.append((f.name, n.lineno, *_kind(n.args[1])))
                elif name == "log_activity" and len(n.args) >= 4:
                    found.append((f.name, n.lineno, *_kind(n.args[3])))
                elif (isinstance(n.func, ast.Attribute) and n.func.attr == "append" and f.name == "rule_values.py" and n.args
                      and isinstance(n.func.value, ast.Name) and n.func.value.id == "errors"):
                    found.append((f.name, n.lineno, *_kind(n.args[0])))
            elif isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values):
                    if isinstance(k, ast.Constant) and k.value in ("msg", "text", "message"):
                        found.append((f.name, n.lineno, *_kind(v)))
            elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id.endswith("_MSG"):
                found.append((f.name, n.lineno, *_kind(n.value)))
            elif isinstance(n, ast.Return) and f.name == "rule_values.py" and isinstance(n.value, ast.Tuple):
                for el in n.value.elts:
                    if isinstance(el, ast.List):
                        found += [(f.name, n.lineno, *_kind(x)) for x in el.elts]
    return found


# Mensajes con valores: plantilla → ejemplo real. Una plantilla nueva sin ejemplo hace fallar la prueba.
FSTRINGS = {
    "Has alcanzado el límite de {limit} consultas de IA de tu plan este mes. Puedes continuar manualmente.":
        "Has alcanzado el límite de 30 consultas de IA de tu plan este mes. Puedes continuar manualmente.",
    "Has alcanzado {plimit} generaciones de propuestas de tu plan este mes. Puedes diseñar manualmente.":
        "Has alcanzado 3 generaciones de propuestas de tu plan este mes. Puedes diseñar manualmente.",
    "No se puede {action}: hay precios negativos. Corrígelos y actualiza la cotización. {_summary(c['blocking'])}":
        "No se puede compartir la cotización: hay precios negativos. Corrígelos y actualiza la cotización. Herrajes (costo negativo)",
    "La cotización puede estar incompleta: confirma antes de {action}. {_summary(c['incomplete'])}":
        "La cotización puede estar incompleta: confirma antes de exportar el PDF. Tableros (precio 0)",
    "Etapa: {old.get('stage')} → {upd['stage']}": "Etapa: Cliente potencial → Visita programada",
    "Cotización {q['number']} creada": "Cotización COT-0001 creada",
    "Cotización {q['number']} R{q['revision']} enviada por {channel} (confirmado por el carpintero)":
        "Cotización COT-0001 R1 enviada por whatsapp (confirmado por el carpintero)",
    "{q['number']} R{q['revision']}: {STATUS_LABEL.get(status, 'comentario')}": "COT-0001 R1: Aprobada",
    "Cotización {q['number']} R{q['revision']} aprobada por el cliente vía {channel} (registrada por el carpintero)":
        "Cotización COT-0001 R1 aprobada por el cliente vía telefono (registrada por el carpintero)",
    "«{label}» debe ser un número.": "«Ancho» debe ser un número.",
    "«{label}» no puede ser negativo.": "«Separación entre puertas» no puede ser negativo.",
    "«{label}» es obligatorio.": "«Alto» es obligatorio.",
    "«{label}» debe ser mayor que 0.": "«Fondo» debe ser mayor que 0.",
}
# Expresiones (no f-string): ejemplos, o None si solo reenvían un texto ya cubierto o escrito por el usuario.
DYNAMIC = {
    "{'code': 'ai_unavailable', 'msg': UNAVAILABLE_MSG + (f' ({type(last_err).__name__})' if last_err else '')}": None,
    "UNAVAILABLE_MSG + (f' ({type(last_err).__name__})' if last_err else '')":
        ["El servicio de IA no está disponible en este momento. Tu trabajo está guardado; puedes continuar manualmente. (TimeoutError)"],
    "{'code': 'ai_not_configured', 'msg': NOT_CONFIGURED_MSG}": None,
    "NOT_CONFIGURED_MSG": None,
    "'Configuración de la empresa: ' + ' '.join(errors[:5])": ["Configuración de la empresa: «Holgura de correderas» debe ser un número."],
    "body.get('text', '')": None,  # nota escrita por el carpintero
    "f\"Pago registrado: {doc['amount']:,.0f} ({doc['kind']})\".replace(',', '.')": ["Pago registrado: 1.500.000 (anticipo)"],
    "text": None,  # texto de la actividad ya generado arriba
    "' '.join(errors[:5])": ["Mueble 1: «Ancho» es obligatorio. Mueble 1: «Separación entre puertas» debe ser un número."],
    "'El centro de corte requiere medidas en milímetros enteros. Corrige las medidas con decimales antes de crear la orden de fabricación. ' + ' '.join((w['msg'] for w in decimal[:3]))":
        ["El centro de corte requiere medidas en milímetros enteros. Corrige las medidas con decimales antes de crear la orden de fabricación. "],
    "detail": None,  # detalle de commercial_gate (quote_checks), cubierto por sus f-strings
    "dup_msg": None,  # MO_QUOTE_DUP_MSG / MO_DIRECT_DUP_MSG (constantes *_MSG, comprobadas arriba)
    "MO_QUOTE_DUP_MSG": None,
    # DEV-029a: accesos desactivados temporalmente (constantes *_MSG de routes/auth.py, comprobadas arriba)
    "RECOVERY_OFF_MSG": None,
    "REGISTRATION_OFF_MSG": None,  # DEV-029b
    "EMAIL_OFF_MSG": None,
    "GOOGLE_OFF_MSG": None,
    "MO_DIRECT_DUP_MSG": None,
    # DEV-028d: motivos de no fabricable (fabrication.py): prefijo + mensajes del motor (engine.en.js) + «Medidas sin confirmar…»
    "not_fabricable_message(c['fabrication'])": [
        "El diseño no está listo para fabricar (2 motivo(s)): Medidas sin confirmar en obra en «Cocina». Bajo: medidas con decimales en Puerta. "
        "El centro de corte trabaja en milímetros enteros: corrige estas medidas; mientras tanto no se puede crear la orden de fabricación.",
        "El diseño no está listo para fabricar (7 motivo(s)): Medidas sin confirmar en obra en «Espacio 1». (+2 más)"],
    "{'code': 'fabrication_confirmation_required', 'msg': 'El diseño de esta revisión no está listo para fabricar. Confirma que quieres compartirla igualmente.', 'issues': fab.get('issues') or []}": None,
    "{'code': 'price_blocked', 'msg': 'Hay precios negativos: no se puede confirmar. Corrígelos primero.', **c}": None,
    "{'code': 'price_changed', 'msg': 'Los precios cambiaron desde que los revisaste. Revísalos de nuevo.', **c}": None,
    "f\"El cliente {ACTION_TEXT[action]} la cotización {q['number']} R{q['revision']}\" + (f\": {evidence['comment']}\" if evidence['comment'] else '')":
        ["El cliente aprobó la cotización COT-0001 R1", "El cliente solicitó cambios en la cotización COT-0001 R1: más alto"],
}
FOUND = collect()


def test_se_encuentran_los_mensajes():
    assert len([x for x in FOUND if x[2] == "const"]) > 60


@pytest.mark.parametrize("item", [x for x in FOUND if x[2] == "const"], ids=lambda x: f"{x[0]}:{x[1]}")
def test_mensaje_fijo_traducido(item):
    assert translated(item[3]), f"{item[0]}:{item[1]} sin traducción: {item[3]!r}"


def test_mensajes_con_valores_conocidos_y_traducidos():
    nuevos = sorted({x[3] for x in FOUND if x[2] == "fstr"} - set(FSTRINGS))
    assert not nuevos, f"Mensajes nuevos con valores: tradúcelos en server.en.js y añade un ejemplo aquí: {nuevos}"
    for tpl, sample in FSTRINGS.items():
        assert translated(sample), f"sin traducción: {sample!r} ({tpl})"


def test_expresiones_conocidas_y_traducidas():
    nuevas = sorted({x[3] for x in FOUND if x[2] == "other"} - set(DYNAMIC))
    assert not nuevas, f"Mensajes nuevos armados con expresiones: tradúcelos y añádelos aquí: {nuevas}"
    for expr, samples in DYNAMIC.items():
        for s in samples or []:
            assert translated(s), f"sin traducción: {s!r} ({expr})"


def test_valores_de_mensajes_tienen_traduccion():
    from engine.rule_values import NUMERIC_RULES, REQUIRED_DIMS
    en = (FRONT_I18N / "en.js").read_text(encoding="utf-8")
    from engine.quote_checks import REASON_TEXT
    for v in [*NUMERIC_RULES.values(), *REQUIRED_DIMS.values(), *REASON_TEXT.values()]:
        assert f'"{v}":' in en, f"falta en en.js: {v}"
    src = (BACKEND / "routes" / "quotes.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    consts = {t.id: ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
              if isinstance(t, ast.Name) and t.id in ("ACTION_TEXT", "STATUS_LABEL")}
    for v in [*consts["ACTION_TEXT"].values(), *consts["STATUS_LABEL"].values()]:
        assert f'"{v}":' in en, f"falta en en.js: {v}"


# ---------------------------------------------------------------- textos predeterminados del sistema
def _seed_constants():
    tree = ast.parse((BACKEND / "seed.py").read_text(encoding="utf-8"))
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ("COUNTRIES", "PLANS", "MATERIALS", "EDGES", "HARDWARE"):
            out[n.targets[0].id] = ast.literal_eval(n.value)
    for n in ast.walk(tree):
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and k.value == "pipeline_stages":
                    out["pipeline_stages"] = ast.literal_eval(v)
    return out


def test_textos_del_sistema_coinciden_con_el_backend():
    from engine.parametric import TEMPLATES
    s = _seed_constants()
    assert SYSTEM["pipeline_stages"] == s["pipeline_stages"]
    assert sorted(SYSTEM["payment_methods"]) == sorted({m for c in s["COUNTRIES"] for m in c["payment_methods"]})
    assert SYSTEM["plans"] == [p["name"] for p in s["PLANS"]]
    assert SYSTEM["materials"] == [m[0] for m in s["MATERIALS"]]
    assert SYSTEM["edgebands"] == [e[0] for e in s["EDGES"]]
    assert SYSTEM["hardware"] == [h[0] for h in s["HARDWARE"]]
    assert SYSTEM["templates"] == [v["label"] for v in TEMPLATES.values()]
    tree = ast.parse((BACKEND / "routes" / "projects.py").read_text(encoding="utf-8"))
    stages = next(ast.literal_eval(n.value) for n in ast.walk(tree)
                  if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "stages")
    assert SYSTEM["manufacturing_stages"] == stages


def test_textos_del_sistema_con_traduccion_en_frontend_y_pdf():
    en = (FRONT_I18N / "en.js").read_text(encoding="utf-8")
    for v in (x for group in SYSTEM.values() for x in group):
        assert f'"{v}":' in en, f"falta en en.js: {v}"
    from pdf.quote_pdf import SYSTEM_EN
    # DEV-028d: el PDF y el CSV (doc_i18n.py) traducen medios de pago, plantillas y el catálogo genérico de tableros y
    # cantos, con la misma traducción que la interfaz.
    assert set(SYSTEM_EN) == set(SYSTEM["payment_methods"]) | set(SYSTEM["templates"]) | set(SYSTEM["materials"]) | set(SYSTEM["edgebands"])
    for k, v in SYSTEM_EN.items():
        assert f'"{k}": "{v}"' in en, f"traducción distinta en en.js: {k} → {v}"
