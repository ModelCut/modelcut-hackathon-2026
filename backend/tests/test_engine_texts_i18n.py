"""DEV-028c: los textos que genera el motor (avisos y nombres de piezas) tienen traducción al inglés en el frontend.

El motor no cambia: los textos se traducen al mostrarlos con frontend/src/lib/i18n/engine.en.js. Esta prueba lee el
código del motor sin ejecutarlo contra datos reales (sin MongoDB ni credenciales) y comprueba:
- cada nombre y función de pieza (`_part`) está en `parts` / `functions`, o lo cubre un patrón de nombre;
- cada código de aviso del motor tiene al menos un ejemplo, y cada ejemplo (también todos los avisos de la foto
  golden) queda traducido por completo: tras aplicar los patrones no queda texto en español, salvo los nombres que
  escribe el usuario (aquí «M1», o el nombre de los módulos de la foto golden, sustituidos por los patrones).
"""
import ast
import json
import re
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
I18N = BACKEND.parent / "frontend" / "src" / "lib" / "i18n"
GOLDEN = BACKEND / "tests" / "fixtures" / "golden_engine.json"


def _js_object(path, name):
    src = path.read_text(encoding="utf-8")
    start = src.index("{", src.index(f"export const {name} ="))
    return json.loads(src[start:src.rindex("}") + 1])


ENGINE = _js_object(I18N / "engine.en.js", "ENGINE_EN")
SERVER = _js_object(I18N / "server.en.js", "SERVER_EN")
PATTERNS = [(re.compile(p), f) for p, f, _ in SERVER["patterns"] + ENGINE["patterns"]]
SPANISH_WORD = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{3,}")


def leftover(msg):
    """Texto que ningún patrón cubre (lo que el usuario seguiría viendo en español)."""
    out = msg
    for rx, flags in PATTERNS:
        out = rx.sub("§", out, count=0 if "g" in flags else 1)
    # Nombre del módulo al principio del aviso («base_drawers c2: …», «M1 supera …»): dato del usuario, no se traduce.
    # (En el navegador, el último patrón lo pasa por sysText; aquí el patrón anterior ya consumió el «: »).
    out = re.sub(r"^\S+(?: \S+){0,2}?(?=§)", "", out)
    return SPANISH_WORD.findall(out)


def _str(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in node.values)
    return None


def _engine_trees():
    return {f.name: ast.parse(f.read_text(encoding="utf-8")) for f in sorted((BACKEND / "engine").glob("*.py"))}


def part_texts():
    names, functions = set(), set()
    for tree in _engine_trees().values():
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_part" and len(n.args) >= 4:
                names.add(_str(n.args[1]))
                functions.add(_str(n.args[3]))
    return names, functions


def warning_codes():
    codes = set()
    for tree in _engine_trees().values():
        for n in ast.walk(tree):
            if isinstance(n, ast.Dict):
                d = {k.value: v for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant)}
                if "code" in d and "msg" in d:
                    c = _str(d["code"])
                    codes.update({"no_hinge", "no_slide"} if c == "no_{}" else {c})
    return codes - {"price_blocked", "price_confirmation_required"}  # comerciales: server.en.js (test_server_messages_i18n)


# Ejemplos con la forma exacta de cada mensaje del motor (los valores son ficticios). «M1»: nombre escrito por el usuario.
SAMPLES = {
    "calc_profile_unknown": ["Perfil de cálculo «x-perfil» desconocido: se usa el cálculo original (emergent-v1)."],
    "outside_module": ["«Lateral 2» sale del módulo (eje x, z)."],
    "interference": ["«Puerta» y «Lateral 2» se superponen (18.0 × 700.0 × 3.5 mm)."],
    "no_fit": ["«Lateral» (2500×600) no cabe en el tablero 2440×1830.",
               "«Grupo de veta (3 piezas)» (2600×400) no cabe en el tablero 2440×1830. No es posible mantener la continuidad de veta: revisa antes del corte definitivo."],
    "too_small": ["Medidas demasiado pequeñas para el espesor del tablero."],
    "module_dims_decimal": ["Medidas exteriores con decimales (601.5 × 870 × 560 mm, zócalo 100): se conservan, pero algunas piezas pueden quedar con decimales. La fabricación es en milímetros enteros."],
    "edge_thickness_missing": ["Cantos aplicados en taller: falta el espesor del canto de frentes en el catálogo. No se puede calcular la medida de corte de: Puerta, Frente cajón 1."],
    "edge_thickness_default": ["Canto sin grosor conocido: se usa 0.45 mm."],
    "precision_rounded": ["Medidas con más de 3 decimales redondeadas a 0,001 mm: Estante, Frente cajón 2."],
    "hardware_pending": ["Herraje pendiente: soportes para 2 estante(s) regulable(s). Cantidad y tipo sin regla verificada (validaciones-carpintero.md V10); no se incluye en la cotización.",
                         "Herraje pendiente: fijaciones de las uniones del cuerpo. Cantidad y tipo sin regla verificada (validaciones-carpintero.md V10); no se incluye en la cotización.",
                         "Herraje pendiente: clavos o tornillos del fondo clavado. Cantidad y tipo sin regla verificada (validaciones-carpintero.md V10); no se incluye en la cotización.",
                         "Herraje pendiente: herrajes de suspensión del mueble colgado a 1450 mm. Cantidad y tipo sin regla verificada (validaciones-carpintero.md V10); no se incluye en la cotización."],
    "shelf_span": ["Estante de 964 mm con 18 mm puede flectar. Considera un divisor.", "Estante de 1164 mm: recomendable divisor central o refuerzo."],
    "slide_depth": ["Corredera de 450 mm no cabe en profundidad útil 300 mm.",
                    "Corredera de 450 mm no cabe en profundidad útil 300 mm. Los 450 mm de corredera son el valor predeterminado del motor, no un dato verificado del fabricante: no hay corredera asignada."],
    "drawer_low": ["Frentes de cajón de 80 mm: muy bajos para la caja."],
    "door_wide": ["Puerta de 650 mm de ancho: considera dividir en más puertas."],
    "non_positive_dimension": ["«Estante» tiene una medida nula o negativa (0 × 300 mm)."],
    "shelf_in_niche": ["Entrepaño(s) 2, 3 dentro del nicho del electrodoméstico (de 800 a 1400 mm). Reparto alrededor del nicho pendiente de definir."],
    "back_insert_invalid": ["El fondo entra 5 mm en una ranura de 4 mm: la inserción debe estar entre 0 y la profundidad de la ranura."],
    "shelves_no_space": ["9 entrepaños de 18 mm (162 mm) no caben en 120 mm de alto libre.", "9 entrepaños de 18 mm no caben en 120 mm de alto libre."],
    "hardware_not_in_catalog": ["M1: la bisagra asignada («hw_x») no existe en el catálogo. 4 unidad(es) quedan fuera de la cotización, que está incompleta."],
    "hardware_no_price": ["El herraje «Bisagra cazoleta 35 mm recta» tiene precio 0 (4 unidad(es) en 2 mueble(s)): su costo no está incluido. La cotización está incompleta hasta configurar su precio en el catálogo."],
    "legs_not_quoted": ["M1: el despiece lleva 4 patas, pero no hay ninguna pata asignada en los herrajes. La cotización no incluye su costo y está incompleta."],
    "slide_no_fit": ["M1: ninguna longitud de «Corredera telescópica 450 mm (par)» cabe (450, 500 mm). Límite 420 mm: el menor entre la profundidad útil (430 mm) y el fondo menos 10 mm (420 mm)."],
    "rule_invalid": ["Configuración de la empresa: «Separación entre puertas» debe ser un número. Se usa el valor heredado.",
                     "M1: «Holgura de correderas» no puede ser negativo. Se usa el valor heredado."],
    "no_price": ["El material «Melamina Blanco 18 mm» no tiene precio configurado."],
    "no_edge": ["3.2 m de canto sin tipo asignado."],
    "module_dims_missing": ["M1: falta ancho, alto o no es un número. Escribe la medida del mueble; mientras tanto no se calcula su despiece."],
    "slide_unverified": ["M1: corredera sin especificaciones verificadas; se usa la holgura del perfil.",
                         "M1: corredera sin especificaciones verificadas; se usa la holgura del perfil. Los 450 mm de corredera vienen de la configuración (slide_length), no de datos del fabricante."],
    "exceeds_space": ["M1 supera el ancho disponible (2700 > 2400 mm)."],
    "exceeds_height": ["M1 supera la altura disponible."],
    "no_material": ["M1: falta material «back»."],
    "cut_decimal": ["M1: medidas con decimales en Frente cajón 1, Puerta. El centro de corte trabaja en milímetros enteros: corrige estas medidas; mientras tanto no se puede crear la orden de fabricación.",
                    "M1: medidas con decimales en A, B, C, D, E, F y otras. El centro de corte trabaja en milímetros enteros: corrige estas medidas; mientras tanto no se puede crear la orden de fabricación."],
    "obstacle": ["M1 coincide con «Ventana». Verifica en obra."],
    "collision": ["Colisión entre «M1» y «Mueble bajo con puertas»."],
    "no_hinge": ["M1: sin bisagra seleccionada."],
    "no_slide": ["M1: sin corredera seleccionada."],
}


def test_nombres_y_funciones_de_piezas_traducidos():
    names, functions = part_texts()
    assert len(names) > 15
    for n in names:
        base = n.replace(" {}", "")  # «Frente cajón {}» → patrón de nombre con número
        assert base in ENGINE["parts"], f"pieza sin traducción: {n!r}"
    for f in functions:
        assert f in ENGINE["functions"], f"función sin traducción: {f!r}"


def test_cada_codigo_de_aviso_tiene_ejemplo():
    falta = sorted(warning_codes() - set(SAMPLES))
    assert not falta, f"Avisos nuevos del motor: tradúcelos en engine.en.js y añade un ejemplo aquí: {falta}"


@pytest.mark.parametrize("code", sorted(SAMPLES))
def test_ejemplos_traducidos_por_completo(code):
    for msg in SAMPLES[code]:
        assert not leftover(msg), f"{code}: queda sin traducir {leftover(msg)} en {msg!r}"


def _golden_warnings():
    data = json.loads(GOLDEN.read_text(encoding="utf-8"))
    out = set()

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("msg"), str) and "code" in x:
                out.add((x["code"], x["msg"]))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return sorted(out)


GOLDEN_WARNINGS = _golden_warnings()


def test_foto_golden_tiene_avisos():
    assert len(GOLDEN_WARNINGS) > 20


@pytest.mark.parametrize("item", GOLDEN_WARNINGS, ids=lambda x: x[0])
def test_avisos_de_la_foto_golden_traducidos(item):
    code, msg = item
    assert not leftover(msg), f"{code}: queda sin traducir {leftover(msg)} en {msg!r}"


# ---------------------------------------------------------------- DEV-028d: conceptos de coste del motor
EN_KEYS = set(re.findall(r'^\s*"((?:[^"\\]|\\.)*)":|, "((?:[^"\\]|\\.)*)":', (I18N / "en.js").read_text(encoding="utf-8"), re.M))
EN_KEYS = {a or b for a, b in EN_KEYS}
COST_PATTERNS = [re.compile(p) for p, _, _ in ENGINE["cost_patterns"]]


def cost_translated(label):
    """Réplica de costLabel (lib/i18n.js): frase exacta del diccionario o algún patrón de cost_patterns."""
    return label in EN_KEYS or any(rx.search(label) for rx in COST_PATTERNS)


def _golden_cost_lines():
    data = json.loads(GOLDEN.read_text(encoding="utf-8"))
    out = set()

    def walk(x):
        if isinstance(x, dict):
            if {"key", "group", "label", "cost"} <= set(x):
                out.add((x["group"], x["label"]))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return sorted(out)


GOLDEN_COSTS = _golden_cost_lines()
COST_SAMPLES = [("Tableros", "Melamina Blanco 18 mm — 3 tablero(s)"), ("Cantos", "Canto PVC Blanco 0.45 mm — 12.4 m"),
                ("Herrajes", "Bisagra cazoleta 35 mm recta × 8"), ("Encimera", "Encimera granito — 2.5 m"), ("Encimera", "Encimera  — 2 m"),
                ("Servicios", "Corte"), ("Servicios", "Mecanizado"), ("Servicios", "Mano de obra"), ("Servicios", "Montaje"),
                ("Servicios", "Instalación"), ("Servicios", "Transporte"), ("Servicios", "Subcontrataciones"),
                ("Totales", "Subtotal de venta"), ("Totales", "Total")]


def test_foto_golden_tiene_conceptos_de_coste():
    assert len(GOLDEN_COSTS) > 10
    assert {"Tableros", "Servicios"} <= {g for g, _ in GOLDEN_COSTS}


@pytest.mark.parametrize("item", GOLDEN_COSTS + COST_SAMPLES, ids=lambda x: f"{x[0]}:{x[1]}")
def test_conceptos_de_coste_traducidos(item):
    group, label = item
    assert group in EN_KEYS, f"grupo sin traducción: {group!r}"
    assert cost_translated(label), f"concepto sin traducción: {label!r}"
