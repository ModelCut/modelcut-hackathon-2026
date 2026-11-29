"""DEV-028: textos en inglés que el backend escribe directamente en documentos (PDF de la cotización y CSV del despiece).

Solo se traducen los textos predeterminados de ModelCut mientras conservan su texto original (medios de pago,
plantillas, catálogo genérico) y los nombres de pieza que genera el motor. Lo que escribió el carpintero, las medidas,
los importes y los identificadores no cambian. El motor no se modifica: se traduce al escribir el documento.

Debe coincidir con el frontend (lib/i18n/en.js, system.js y engine.en.js): lo comprueban
tests/test_server_messages_i18n.py y tests/test_engine_texts_i18n.py.
"""
import re

LANGS = ("es", "en")

SYSTEM_EN = {
    # Medios de pago (seed.py)
    "Transferencia": "Bank transfer", "Efectivo": "Cash", "Nequi": "Nequi", "Daviplata": "Daviplata", "Pago móvil": "Mobile payment",
    "Efectivo (divisas)": "Cash (foreign currency)", "Zelle": "Zelle",
    # Plantillas (engine/parametric.py, TEMPLATES): nombre predeterminado de los módulos
    "Mueble bajo con puertas": "Base cabinet with doors", "Cajonera baja": "Base drawer unit", "Mueble de fregadero": "Sink cabinet",
    "Mueble esquinero bajo": "Base corner cabinet", "Mueble superior": "Wall cabinet", "Torre de electrodomésticos": "Appliance tower",
    "Módulo abierto / biblioteca": "Open module / bookcase", "Módulo de clóset": "Closet module", "Zapatero": "Shoe cabinet",
    "Mueble suspendido (baño)": "Wall-hung cabinet (bathroom)", "Módulo personalizado": "Custom module",
    # Catálogo genérico (seed.py): tableros y cantos
    "Melamina Blanco 18 mm": "White melamine 18 mm", "Melamina Gris Grafito 18 mm": "Graphite gray melamine 18 mm",
    "Melamina Negro Mate 18 mm": "Matte black melamine 18 mm", "Melamina Roble Claro 18 mm": "Light oak melamine 18 mm",
    "Melamina Nogal 18 mm": "Walnut melamine 18 mm", "Melamina Blanco 15 mm": "White melamine 15 mm", "MDF Crudo 15 mm": "Raw MDF 15 mm",
    "HDF Blanco 3 mm (fondos)": "White HDF 3 mm (backs)", "Triplex 9 mm (fondos)": "Plywood 9 mm (backs)",
    "Canto PVC Blanco 0.45 mm": "White PVC edge banding 0.45 mm", "Canto PVC Blanco 2 mm": "White PVC edge banding 2 mm",
    "Canto PVC Roble Claro 1 mm": "Light oak PVC edge banding 1 mm", "Canto PVC Nogal 1 mm": "Walnut PVC edge banding 1 mm",
}

# Nombres de pieza del motor (igual que ENGINE_EN.parts de frontend/src/lib/i18n/engine.en.js).
PARTS_EN = {
    "Lateral": "Side panel", "Base": "Bottom", "Techo": "Top", "Fondo": "Back panel", "Estante": "Shelf", "Tubo colgador": "Hanging rail",
    "Lateral cajón": "Drawer side", "Frente/trasera interior cajón": "Drawer inner front/back", "Fondo cajón": "Drawer bottom",
    "Zócalo": "Plinth", "Travesaño superior delantero": "Front top rail", "Travesaño superior trasero": "Rear top rail",
    "Travesaño superior": "Top rail", "Frente cajón": "Drawer front", "Puerta inferior": "Lower door", "Repisa de nicho": "Niche shelf",
    "Puerta": "Door", "Puerta superior": "Upper door",
}

# Tipos de encimera (claves internas del espacio).
COUNTERTOP_EN = {"madera": "wood", "laminado": "laminate", "granito": "granite", "cuarzo": "quartz", "porcelanico": "porcelain", "otro": "other"}


def doc_lang(value) -> str:
    """Idioma del documento: "en" o "es" (predeterminado; un valor desconocido usa el español)."""
    return value if value in LANGS else "es"


def system_text(value, lang):
    return SYSTEM_EN.get(value, value) if lang == "en" and isinstance(value, str) else value


def part_name(name, lang):
    """Nombre de pieza del motor en el idioma del documento (como partName en lib/i18n.js); desconocido, tal cual."""
    if lang != "en" or not isinstance(name, str):
        return name
    if name in PARTS_EN:
        return PARTS_EN[name]
    m = re.fullmatch(r"Grupo de veta \((\d+) piezas\)", name)
    if m:
        return f"Grain group ({m.group(1)} parts)"
    m = re.fullmatch(r"(.+) (\d+)", name)
    if m and m.group(1) in PARTS_EN:
        return f"{PARTS_EN[m.group(1)]} {m.group(2)}"
    return name


def space_name(name, lang):
    """«Espacio 3» (nombre predeterminado) → «Space 3»; un nombre propio, tal cual."""
    m = re.fullmatch(r"Espacio (\d+)", name) if lang == "en" and isinstance(name, str) else None
    return f"Space {m.group(1)}" if m else name


def countertop_type(value, lang):
    return COUNTERTOP_EN.get(value, value) if lang == "en" and isinstance(value, str) else value


def localize_detail(detail, lang, carcass="Carcass", fronts="Fronts"):
    """Detalle de la partida («… mm · Estructura: X · Frentes: Y», guardado en español): etiquetas y nombres del
    catálogo genérico. Las medidas y los materiales del carpintero no cambian. Otra forma: solo las etiquetas."""
    if lang != "en" or not isinstance(detail, str):
        return detail
    m = re.fullmatch(r"(.*) · Estructura: (.*) · Frentes: (.*)", detail)
    if m:
        return f"{m.group(1)} · {carcass}: {system_text(m.group(2), lang)} · {fronts}: {system_text(m.group(3), lang)}"
    return detail.replace(" · Estructura: ", f" · {carcass}: ").replace(" · Frentes: ", f" · {fronts}: ")
