"""Deterministic parametric furniture engine. All units in millimetres."""
import math
from copy import deepcopy
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP

from engine.interference import EPS, check as check_interference

# v1: comportamiento original (por defecto). v2: experimental, medidas exactas (ver
# .kiro/specs/integracion-motor-parametrico/design.md, fase 1). Las reglas constructivas son las mismas.
ENGINE_VERSIONS = ("v1", "v2")
DEFAULT_ENGINE_VERSION = "v1"
_MM = Decimal("0.001")  # resolución de las medidas de v2
_M = Decimal("0.000001")  # resolución de los metros de canto de v2 (0,001 mm)
_MM_CUT = Decimal("0.1")  # paso 1.3: medida de corte con canto real, redondeada hacia arriba a 0,1 mm


def _catalog_edge(edge_thickness: dict | None, kind: str):
    """Espesor real del canto (Decimal) o None si falta, no es un número o no es mayor que 0. Nunca se inventa."""
    val = (edge_thickness or {}).get(kind)
    if val is None or isinstance(val, bool) or val == "":
        return None
    try:
        d = Decimal(repr(float(val))) if isinstance(val, float) else Decimal(str(val).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() and d > 0 else None

DRAWER_POSITIONS = ("top", "bottom")  # params.drawer_position; sin valor = "top" (cálculo original)
DRAWER_BOTTOM = ("bottom",)

TEMPLATES = {
    "base": {"label": "Mueble bajo con puertas", "category": "cocinas", "defaults": {"width": 600, "height": 870, "depth": 560, "plinth": 100, "doors": 2, "drawers": 0, "shelves": 1, "top": "rails"}},
    "base_drawers": {"label": "Cajonera baja", "category": "cocinas", "defaults": {"width": 600, "height": 870, "depth": 560, "plinth": 100, "doors": 0, "drawers": 3, "shelves": 0, "top": "rails"}},
    "sink": {"label": "Mueble de fregadero", "category": "cocinas", "defaults": {"width": 800, "height": 870, "depth": 560, "plinth": 100, "doors": 2, "drawers": 0, "shelves": 0, "top": "rails"}},
    "corner": {"label": "Mueble esquinero bajo", "category": "cocinas", "defaults": {"width": 900, "height": 870, "depth": 560, "plinth": 100, "doors": 1, "drawers": 0, "shelves": 1, "top": "rails"}},
    "wall": {"label": "Mueble superior", "category": "cocinas", "defaults": {"width": 600, "height": 700, "depth": 330, "plinth": 0, "doors": 2, "drawers": 0, "shelves": 2, "top": "full", "elevation": 1450}},
    "tall": {"label": "Torre de electrodomésticos", "category": "cocinas", "defaults": {"width": 600, "height": 2100, "depth": 560, "plinth": 100, "doors": 2, "drawers": 0, "shelves": 2, "top": "full", "niche_height": 600, "niche_bottom": 800}},
    "open": {"label": "Módulo abierto / biblioteca", "category": "bibliotecas", "defaults": {"width": 800, "height": 1800, "depth": 300, "plinth": 0, "doors": 0, "drawers": 0, "shelves": 4, "top": "full"}},
    "closet": {"label": "Módulo de clóset", "category": "closets", "defaults": {"width": 1000, "height": 2200, "depth": 580, "plinth": 80, "doors": 2, "drawers": 2, "shelves": 1, "top": "full", "rod": 1}},
    "shoe": {"label": "Zapatero", "category": "closets", "defaults": {"width": 800, "height": 1000, "depth": 350, "plinth": 60, "doors": 2, "drawers": 0, "shelves": 3, "top": "full"}},
    "floating": {"label": "Mueble suspendido (baño)", "category": "banos", "defaults": {"width": 800, "height": 500, "depth": 460, "plinth": 0, "doors": 0, "drawers": 2, "shelves": 0, "top": "full", "elevation": 400}},
    "custom": {"label": "Módulo personalizado", "category": "personalizado", "defaults": {"width": 600, "height": 800, "depth": 400, "plinth": 0, "doors": 1, "drawers": 0, "shelves": 1, "top": "full"}},
}

DEFAULT_RULES = {
    "assembly": "between",      # between: base/top between sides | over: sides between base/top
    "back_mount": "groove",     # groove | overlay | none
    "groove_depth": 8, "back_inset": 10, "shelf_setback": 20, "shelf_clearance": 1,
    "door_gap": 3, "edge_gap": 1.5, "rail_width": 100,
    "slide_clearance": 26, "slide_length": 450, "drawer_height_clearance": 50,
    "edge_deduct_cut": False, "front_grain": "vertical", "grain_continuity": True,
}


def _is_int(x) -> bool:
    return abs(float(x) - round(float(x))) < 1e-9


def floor_mm(x) -> int:
    """Milímetros enteros hacia abajo, tolerando el error de coma flotante (253.99999999 -> 254)."""
    return math.floor(float(x) + 1e-9)


def integer_split(total, n):
    """Reparte `total` mm en `n` huecos de milímetros enteros iguales; el sobrante va al PRIMERO (el inferior).

    Paso 1.4 (el carpintero de referencia): «dejando uno ligeramente mayor si corresponde». Si `total` tiene decimales, el hueco
    inferior conserva también la parte decimal, para que la suma sea exacta.
    """
    base = floor_mm(total / n) if n else 0
    first = total - base * (n - 1)
    return [first] + [base] * (n - 1)


def _part(pid, name, role, func, length, width, qty=1, edges=(0, 0, 0, 0), grain="length", box=None, group=None, order=0, visible=True):
    return {"id": pid, "name": name, "role": role, "function": func, "length": round(length, 1), "width": round(width, 1),
            "qty": qty, "edges": {"L1": edges[0], "L2": edges[1], "W1": edges[2], "W2": edges[3]}, "grain": grain,
            "boxes": box or [], "grain_group": group, "group_order": order, "visible": visible,
            "_raw_length": length, "_raw_width": width}


def _dec(x) -> Decimal:
    """Número -> Decimal. Un float se lee por su repr (el decimal más corto que lo reproduce): 556.55 -> 556.55."""
    if isinstance(x, Decimal):
        return x
    return Decimal(repr(float(x))) if isinstance(x, float) else Decimal(str(x))


def _q(x) -> Decimal:
    return _dec(x).quantize(_MM, rounding=ROUND_HALF_UP)


def _finish_v2(pt: dict, edge_th: Decimal, deduct: bool) -> bool:
    """Medidas de v2 sobre una pieza. Devuelve True si la medida nominal tenía más de 3 decimales."""
    raw_l, raw_w = _dec(pt.pop("_raw_length")), _dec(pt.pop("_raw_width"))
    L, W = _q(raw_l), _q(raw_w)
    ed = pt["edges"]
    n_len = ed["W1"] + ed["W2"]  # cantos en los extremos: afectan al largo
    n_wid = ed["L1"] + ed["L2"]  # cantos en los lados largos: afectan al ancho
    ded = edge_th if deduct else Decimal(0)
    cut_l, cut_w = L - ded * n_len, W - ded * n_wid
    pt["length"], pt["width"] = float(L), float(W)
    pt["cut_length"], pt["cut_width"] = float(cut_l), float(cut_w)
    pt["finished_length"], pt["finished_width"] = float(cut_l + edge_th * n_len), float(cut_w + edge_th * n_wid)
    pt["edge_thickness"] = float(edge_th) if (n_len or n_wid) else 0.0
    # Metros de canto: misma regla que v1 (sobre la medida nominal), sin redondeo a milímetros.
    pt["edge_m"] = float((pt["qty"] * (L * n_wid + W * n_len) / 1000).quantize(_M, rounding=ROUND_HALF_UP))
    pt["boxes"] = [[float(_q(v)) for v in b] for b in pt["boxes"]]
    return raw_l != L or raw_w != W


def usable_depth(depth, back_thickness, rules: dict | None = None, engine_version: str | None = None) -> float:
    """Profundidad útil interior: del frente del cuerpo a la cara delantera del fondo (mm).

    Única fuente para el motor (estantes, repisas de nicho, comprobación de corredera) y para la selección de
    correderas en project_calc.py (fase 7B). Las expresiones son las mismas que usaba build_module, en el mismo
    orden de operaciones, para que v1 dé exactamente el mismo número.
    """
    r = {**DEFAULT_RULES, **(rules or {})}
    D, bt = float(depth), float(back_thickness)
    mount = r["back_mount"]
    back_space = bt if mount == "overlay" else (r["back_inset"] + bt if mount == "groove" else 0)
    if (engine_version or DEFAULT_ENGINE_VERSION) == "v2":
        return D - (bt if mount == "overlay" else back_space)  # D04: el fondo clavado se resta una vez
    side_depth = D - bt if mount == "overlay" else D
    return side_depth - back_space


def build_module(module: dict, thickness: dict, rules: dict | None = None, *,
                 engine_version: str | None = None, edge_thickness: dict | None = None) -> dict:
    """module: {id, template, params}. thickness: {carcass, back, front, drawer}. Returns parts + warnings.

    engine_version: "v1" (por defecto, resultado original) o "v2" (experimental: decimales exactos a 0,001 mm,
    grosor real del canto por pieza y medida terminada). edge_thickness (solo v2): {"body": mm, "front": mm},
    grosor del canto asignado al cuerpo y a los frentes; si falta, se usa rules["edge_thickness"] (0,45).
    En v1, edge_thickness solo se usa con rules["edge_thickness_source"] == "catalog" (perfil ref-2026-11, paso
    1.3); entonces un canto sin espesor con cantos en taller es un error, sin valor por defecto.
    """
    version = engine_version or DEFAULT_ENGINE_VERSION
    if version not in ENGINE_VERSIONS:
        raise ValueError(f"engine_version desconocida: {version!r}")
    tpl = TEMPLATES.get(module.get("template"), TEMPLATES["custom"])
    p = {**tpl["defaults"], **(module.get("params") or {})}
    r = {**DEFAULT_RULES, **(rules or {}), **(module.get("rules") or {})}
    mid = module.get("id", "m")
    W, H, D = float(p["width"]), float(p["height"]), float(p["depth"])
    t, bt = float(thickness["carcass"]), float(thickness["back"])
    ft, dt = float(thickness["front"]), float(thickness.get("drawer", t))
    plinth = float(p.get("plinth") or 0)
    Hc = H - plinth
    parts, warnings = [], []

    if W < 2 * t + 50 or Hc < 2 * t + 50 or D < 100:
        warnings.append({"level": "error", "code": "too_small", "msg": "Medidas demasiado pequeñas para el espesor del tablero."})
        small = {"parts": [], "warnings": warnings, "params": p, "rules": r, "outer": {"width": W, "height": H, "depth": D, "total_depth": D}}
        if version == "v2":
            small["engine_version"] = "v2"
        return small

    back_space = bt if r["back_mount"] == "overlay" else (r["back_inset"] + bt if r["back_mount"] == "groove" else 0)
    side_depth = D - bt if r["back_mount"] == "overlay" else D
    y0 = plinth
    inner_w = W - 2 * t
    v2 = version == "v2"
    v2_errors = []  # validación geométrica de v2 (fase 3); se añade a warnings al final
    overlay_v2 = v2 and r["back_mount"] == "overlay"
    # z de la trasera del cuerpo. v2 (D06): con fondo clavado detrás, el cuerpo empieza delante del fondo.
    cz = bt if overlay_v2 else 0
    # z de la cara delantera del fondo = límite trasero de entrepaños, repisas y cajones.
    # v2 (D04): con fondo clavado, esa cara es la trasera del cuerpo; el fondo ya se restó de los laterales.
    zb = cz if overlay_v2 else back_space
    usable = usable_depth(D, bt, r, version)  # profundidad útil interior (misma función que la selección de correderas)

    # Sides
    side_len = Hc if r["assembly"] == "between" else Hc - 2 * t
    sy = y0 if r["assembly"] == "between" else y0 + t
    parts.append(_part(f"{mid}-side", "Lateral", "carcass", "Lateral izquierdo/derecho", side_len, side_depth, 2, (1, 0, 0, 0), "length",
                       [[0, sy, cz, t, side_len, side_depth], [W - t, sy, cz, t, side_len, side_depth]]))
    hz_len = inner_w if r["assembly"] == "between" else W
    hx = t if r["assembly"] == "between" else 0
    parts.append(_part(f"{mid}-bottom", "Base", "carcass", "Base del cuerpo", hz_len, side_depth, 1, (1, 0, 0, 0), "length",
                       [[hx, y0, cz, hz_len, t, side_depth]]))
    if p.get("top") == "rails":
        rw = r["rail_width"]
        rail_front = [hx, y0 + Hc - t, side_depth - rw + cz, hz_len, t, rw]
        rail_back = [hx, y0 + Hc - t, cz, hz_len, t, rw]
        if v2:
            # D13: el travesaño delantero lleva canto en su borde frontal (L1), como todas las piezas del cuerpo que
            # llegan al frente. El trasero no: Emergent no cantea bordes traseros. Por eso son dos piezas.
            parts.append(_part(f"{mid}-rail", "Travesaño superior delantero", "carcass", "Amarre superior (encimera)", hz_len, rw, 1,
                               (1, 0, 0, 0), "length", [rail_front]))
            parts.append(_part(f"{mid}-railb", "Travesaño superior trasero", "carcass", "Amarre superior (encimera)", hz_len, rw, 1,
                               (0, 0, 0, 0), "length", [rail_back]))
        else:
            parts.append(_part(f"{mid}-rail", "Travesaño superior", "carcass", "Amarre superior (encimera)", hz_len, rw, 2, (0, 0, 0, 0), "length",
                               [rail_front, rail_back]))
    else:
        parts.append(_part(f"{mid}-top", "Techo", "carcass", "Techo del cuerpo", hz_len, side_depth, 1, (1, 0, 0, 0), "length",
                           [[hx, y0 + Hc - t, cz, hz_len, t, side_depth]]))

    # Back
    if r["back_mount"] == "groove":
        gd = r["groove_depth"]
        ins = r.get("back_insert")
        if ins is None:
            # Cálculo original (proyectos sin back_insert): el fondo mide la ranura menos 1 mm por lado.
            bw, bh = inner_w + 2 * gd - 2, Hc - 2 * t + 2 * gd - 2
            bx, by = t - gd, y0 + t - gd
        else:
            # Paso 1.2 (el carpintero de referencia, regla 5): el fondo entra `back_insert` mm en cada ranura, centrado; el resto de la
            # ranura (groove_depth - back_insert) queda libre en el fondo de cada ranura.
            ins = float(ins)
            bw, bh = inner_w + 2 * ins, Hc - 2 * t + 2 * ins
            bx, by = t - ins, y0 + t - ins
            if ins > gd or ins < 0:
                warnings.append({"level": "error", "code": "back_insert_invalid",
                                 "msg": f"El fondo entra {ins:g} mm en una ranura de {gd:g} mm: la inserción debe estar entre 0 y la profundidad de la ranura."})
        parts.append(_part(f"{mid}-back", "Fondo", "back", "Fondo ranurado", bh, bw, 1, (0, 0, 0, 0), "none",
                           [[bx, by, r["back_inset"], bw, bh, bt]]))
    elif r["back_mount"] == "overlay":
        parts.append(_part(f"{mid}-back", "Fondo", "back", "Fondo clavado/atornillado", Hc, W, 1, (0, 0, 0, 0), "none",
                           [[0, y0, 0, W, Hc, bt]]))

    # Shelves
    n_sh = int(p.get("shelves") or 0)
    niche_h = float(p.get("niche_height") or 0)
    # Paso 1.4 (parcial): reparto en milímetros enteros de frentes y huecos de entrepaños. Solo en v1 y solo con la
    # regla explícita integer_layout (perfil ref-2026-11). No redondea fondos, cajas, estructura ni el corte en taller.
    int_layout = not v2 and r.get("integer_layout") is True
    if int_layout and any(not _is_int(v) for v in (W, H, D, plinth)):
        warnings.append({"level": "warning", "code": "module_dims_decimal",
                         "msg": f"Medidas exteriores con decimales ({W:g} × {H:g} × {D:g} mm, zócalo {plinth:g}): se conservan, "
                                "pero algunas piezas pueden quedar con decimales. La fabricación es en milímetros enteros."})
    if n_sh > 0:
        sw = inner_w - 2 * r["shelf_clearance"]
        sd = usable - r["shelf_setback"]
        if int_layout:
            # Huecos enteros descontando el espesor de los entrepaños; el sobrante va al hueco inferior.
            free = Hc - 2 * t - n_sh * t
            gaps = integer_split(free, n_sh + 1)
            ys, y = [], y0 + t
            for i in range(n_sh):
                y += gaps[i]
                ys.append(y)
                y += t
            if gaps[-1] < 1:
                warnings.append({"level": "error", "code": "shelves_no_space", "parts": [f"{mid}-shelf"],
                                 "msg": f"{n_sh} entrepaños de {t:g} mm no caben en {Hc - 2 * t:g} mm de alto libre."})
        elif v2:
            # D05: huecos iguales descontando el espesor de los entrepaños. Reparto exacto, sin redondear el hueco
            # a milímetros (Kiro lo redondea hacia abajo; pendiente de validar, ver validaciones-carpintero.md V1).
            gap = (Hc - 2 * t - n_sh * t) / (n_sh + 1)
            ys = [y0 + t + gap * (i + 1) + t * i for i in range(n_sh)]
            if gap <= 0:  # D11: el espesor de los entrepaños llena (o supera) el alto libre
                free = Hc - 2 * t
                v2_errors.append({"level": "error", "code": "shelves_no_space", "parts": [f"{mid}-shelf"],
                                  "msg": f"{n_sh} entrepaños de {t:g} mm ({n_sh * t:g} mm) no caben en {free:g} mm de alto libre."})
        else:
            step = (Hc - 2 * t) / (n_sh + 1)
            ys = [y0 + t + step * (i + 1) for i in range(n_sh)]
        boxes = [[t + r["shelf_clearance"], ys[i], zb, sw, t, sd] for i in range(n_sh)]
        parts.append(_part(f"{mid}-shelf", "Estante", "carcass", "Estante regulable", sw, sd, n_sh, (1, 0, 0, 0), "length", boxes))
        if sw > 900 and t <= 15:
            warnings.append({"level": "warning", "code": "shelf_span", "msg": f"Estante de {sw:.0f} mm con {t:.0f} mm puede flectar. Considera un divisor."})
        elif sw > 1000:
            warnings.append({"level": "warning", "code": "shelf_span", "msg": f"Estante de {sw:.0f} mm: recomendable divisor central o refuerzo."})

    if p.get("rod"):
        parts.append(_part(f"{mid}-rod", "Tubo colgador", "accessory", "Barra de colgar (no se corta en tablero)", inner_w - 4, 25, 1, grain="none", visible=False))

    # Fronts
    eg, dg = r["edge_gap"], r["door_gap"]
    front_zone_h = Hc - niche_h
    n_dr = int(p.get("drawers") or 0)
    n_doors = int(p.get("doors") or 0)
    drawer_zone = 0.0
    if n_dr and n_doors:
        drawer_zone = min(front_zone_h * 0.5, n_dr * 180.0)
    elif n_dr:
        drawer_zone = front_zone_h
    fz = D  # fronts sit in front of the carcass
    grain_fr = "length" if r["front_grain"] == "vertical" else "width"
    # Posición de la zona de cajones (autorizado 2026-11-26): "top" (predeterminado, el cálculo de siempre) o "bottom"
    # (cajones sobre el zócalo y puertas encima). Solo cambia DÓNDE van los frentes, no sus medidas: piezas, cantidades,
    # bisagras, correderas y costes son los mismos. Sin el parámetro, o con un valor desconocido, es "top". En módulos
    # con nicho de electrodoméstico no se aplica (la zona de puertas está partida por el nicho).
    drawers_bottom = p.get("drawer_position") in DRAWER_BOTTOM and not niche_h

    if n_dr:
        fh = (drawer_zone - 2 * eg - dg * (n_dr - 1)) / n_dr
        fw = W - 2 * eg
        fx = eg
        if int_layout:
            # Cada frente hacia abajo a mm enteros; el sobrante queda en la holgura inferior del grupo (bajo el cajón
            # más bajo): la parte superior y las juntas entre cajones no cambian. El ancho, igual que las puertas.
            fh = floor_mm(fh)
            fw = floor_mm(fw)
            fx = eg + (W - 2 * eg - fw) / 2
        if drawers_bottom:
            # Abajo: el grupo arranca en edge_gap sobre el zócalo (Frente cajón 1 sigue siendo el de arriba). Con mm
            # enteros, el sobrante queda en la holgura superior del grupo (entre el último cajón y la puerta).
            boxes = [[fx, y0 + eg + (n_dr - 1 - i) * (fh + dg), fz, fw, fh, ft] for i in range(n_dr)]
        else:
            top_y = y0 + Hc - eg
            boxes = [[fx, top_y - (i + 1) * fh - i * dg, fz, fw, fh, ft] for i in range(n_dr)]
        grp = f"{mid}-df" if r["grain_continuity"] else None
        for i in range(n_dr):
            parts.append(_part(f"{mid}-df{i+1}", f"Frente cajón {i+1}", "front", "Frente de cajón", fh, fw, 1, (1, 1, 1, 1), grain_fr,
                               [boxes[i]], grp, i))
        slide_cl = r["slide_clearance"]
        bw = inner_w - slide_cl
        bh = max(60.0, fh - r["drawer_height_clearance"])
        bl = r["slide_length"]
        if bl > usable:
            warnings.append({"level": "error", "code": "slide_depth", "msg": f"Corredera de {bl:.0f} mm no cabe en profundidad útil {usable:.0f} mm."})
        parts.append(_part(f"{mid}-dbs", "Lateral cajón", "drawer", "Caja de cajón", bl, bh, 2 * n_dr, (0, 0, 1, 0), "length", visible=False))
        parts.append(_part(f"{mid}-dbf", "Frente/trasera interior cajón", "drawer", "Caja de cajón", bw - 2 * dt, bh, 2 * n_dr, (0, 0, 0, 0), "length", visible=False))
        parts.append(_part(f"{mid}-dbb", "Fondo cajón", "back", "Fondo de cajón", bl, bw, n_dr, grain="none", visible=False))
        if fh < 100:
            warnings.append({"level": "warning", "code": "drawer_low", "msg": f"Frentes de cajón de {fh:.0f} mm: muy bajos para la caja."})

    # Juntas uniformes (correcciones H1 y H2): siempre en v2; en v1 solo con la regla explícita front_gaps="uniform"
    # (perfil ref-2026-11, paso 1.5). Sin la regla, v1 conserva el cálculo original.
    uniform_gaps = v2 or r.get("front_gaps") == "uniform"
    if n_doors:
        if uniform_gaps and drawer_zone:
            # H2: entre la puerta y el frente de cajón de encima queda door_gap, como entre dos puertas. La zona de
            # cajones ya incluye su holgura perimetral, así que la puerta no resta otra vez 2 × edge_gap (v1: 6 mm).
            dh = front_zone_h - drawer_zone - dg
        else:
            dh = front_zone_h - drawer_zone - 2 * eg - (dg if drawer_zone else 0)
        dw = (W - 2 * eg - dg * (n_doors - 1)) / n_doors
        # x0: holgura lateral izquierda. lift: lo que sube la puerta (sobrante a la holgura inferior). Paso 1.4.
        x0, lift = eg, 0.0
        if int_layout:
            # Ancho hacia abajo a mm enteros; el sobrante de la fila se reparte entre las dos holguras laterales.
            row = W - 2 * eg - dg * (n_doors - 1)  # ancho disponible para las puertas
            dw = floor_mm(dw)
            x0 = eg + (row - n_doors * dw) / 2
            dh_exact, dh = dh, floor_mm(dh)
            lift = dh_exact - dh
        # Cajones abajo: la puerta queda arriba con edge_gap bajo el borde superior (simétrico del caso "top"); con mm
        # enteros, el sobrante va a su holgura inferior (sobre los cajones), igual que en "top".
        door_y = y0 + front_zone_h - eg - dh if drawers_bottom and drawer_zone else y0 + eg + lift
        boxes = [[x0 + i * (dw + dg), door_y, fz, dw, dh, ft] for i in range(n_doors)]
        if niche_h:
            nb = float(p.get("niche_bottom") or 0)
            dh_full = dh + lift  # alto exacto de la zona de puertas (sin el redondeo)
            dh_low, low_lift = max(0.0, nb - 2 * eg), 0.0
            # H1 (v2): la puerta superior deja edge_gap bajo el borde superior del módulo, como la inferior sobre el
            # zócalo. v1 la lleva hasta el borde (holgura 0).
            dh_high, high_lift = max(0.0, dh_full - dh_low - dg - (eg if uniform_gaps else 0)), 0.0
            if int_layout:
                # Cada puerta hacia abajo; su sobrante a su holgura inferior (la superior, sobre el nicho).
                low_lift, dh_low = dh_low - floor_mm(dh_low), floor_mm(dh_low)
                high_lift, dh_high = dh_high - floor_mm(dh_high), floor_mm(dh_high)
            parts.append(_part(f"{mid}-door", "Puerta inferior", "front", "Puerta abatible", dh_low, dw, n_doors, (1, 1, 1, 1), grain_fr,
                               [[x0 + i * (dw + dg), y0 + eg + low_lift, fz, dw, dh_low, ft] for i in range(n_doors)]))
            if dh_high > 50:
                parts.append(_part(f"{mid}-door2", "Puerta superior", "front", "Puerta abatible", dh_high, dw, n_doors, (1, 1, 1, 1), grain_fr,
                                   [[x0 + i * (dw + dg), y0 + nb + niche_h + dg + high_lift, fz, dw, dh_high, ft] for i in range(n_doors)]))
            parts.append(_part(f"{mid}-niche", "Repisa de nicho", "carcass", "Base de hueco electrodoméstico", inner_w, usable, 2, (1, 0, 0, 0), "length",
                               [[t, y0 + nb, zb, inner_w, t, usable], [t, y0 + nb + niche_h, zb, inner_w, t, usable]]))
        else:
            parts.append(_part(f"{mid}-door", "Puerta", "front", "Puerta abatible", dh, dw, n_doors, (1, 1, 1, 1), grain_fr, boxes))
        if dw > 600:
            warnings.append({"level": "warning", "code": "door_wide", "msg": f"Puerta de {dw:.0f} mm de ancho: considera dividir en más puertas."})

    if plinth > 0:
        parts.append(_part(f"{mid}-plinth", "Zócalo", "plinth", "Zócalo frontal", W, plinth - 2, 1, (1, 0, 0, 0), "length",
                           [[0, 0, max(0.0, D - 50), W, plinth - 2, t]]))

    v2_default_edge, v2_rounded = False, []
    missing_edge = {}  # paso 1.3: canto sin espesor en el catálogo con cantos aplicados en taller
    for pt in parts:
        pt["thickness"] = {"carcass": t, "back": bt, "front": ft, "drawer": dt, "plinth": t, "accessory": 0}[pt["role"]]
        pt["module_id"] = mid
        ed = pt["edges"]
        ded = r["edge_deduct_cut"]
        if version == "v2":
            given = (edge_thickness or {}).get("front" if pt["role"] == "front" else "body")
            if given is None:
                given = r.get("edge_thickness", 0.45)
                v2_default_edge = v2_default_edge or any(ed.values())
            if _finish_v2(pt, _dec(given), bool(ded)):
                v2_rounded.append(pt["name"])
            continue
        pt.pop("_raw_length"), pt.pop("_raw_width")
        if r.get("edge_thickness_source") == "catalog":
            # Paso 1.3 (perfil ref-2026-11): length/width son la medida final del diseño y no cambian.
            # Proveedor (edge_deduct_cut False): corte = final. Taller: corte = final - espesor REAL del canto
            # asignado (frentes: edge_front; resto: edge), redondeado hacia arriba a 0,1 mm de forma exacta.
            n_len, n_wid = ed["W1"] + ed["W2"], ed["L1"] + ed["L2"]
            cut_l, cut_w = pt["length"], pt["width"]
            if ded and (n_len or n_wid):
                kind = "front" if pt["role"] == "front" else "body"
                e_th = _catalog_edge(edge_thickness, kind)
                if e_th is None:
                    missing_edge.setdefault(kind, []).append(pt["name"])
                else:
                    cut_l = float((_dec(pt["length"]) - e_th * n_len).quantize(_MM_CUT, rounding=ROUND_CEILING))
                    cut_w = float((_dec(pt["width"]) - e_th * n_wid).quantize(_MM_CUT, rounding=ROUND_CEILING))
            pt["cut_length"], pt["cut_width"] = cut_l, cut_w
            pt["edge_m"] = round(pt["qty"] * (pt["length"] * (ed["L1"] + ed["L2"]) + pt["width"] * (ed["W1"] + ed["W2"])) / 1000, 3)
            continue
        e_th = float(r.get("edge_thickness", 0.45)) if ded else 0
        pt["cut_length"] = round(pt["length"] - e_th * (ed["W1"] + ed["W2"]), 1)
        pt["cut_width"] = round(pt["width"] - e_th * (ed["L1"] + ed["L2"]), 1)
        pt["edge_m"] = round(pt["qty"] * (pt["length"] * (ed["L1"] + ed["L2"]) + pt["width"] * (ed["W1"] + ed["W2"])) / 1000, 3)
    for kind, names in missing_edge.items():
        label = "de frentes" if kind == "front" else "del cuerpo"
        warnings.append({"level": "error", "code": "edge_thickness_missing", "edge": kind,
                         "msg": f"Cantos aplicados en taller: falta el espesor del canto {label} en el catálogo. "
                                f"No se puede calcular la medida de corte de: {', '.join(sorted(set(names)))}."})
    if v2_default_edge:
        warnings.append({"level": "info", "code": "edge_thickness_default",
                         "msg": f"Canto sin grosor conocido: se usa {r.get('edge_thickness', 0.45)} mm."})
    if v2_rounded:
        warnings.append({"level": "info", "code": "precision_rounded",
                         "msg": f"Medidas con más de 3 decimales redondeadas a 0,001 mm: {', '.join(sorted(set(v2_rounded)))}."})

    hardware = {"doors": n_doors * (2 if niche_h else 1), "door_heights": [x["length"] for x in parts if x["id"].startswith(f"{mid}-door")],
                "drawers": n_dr, "fronts": n_doors * (2 if niche_h else 1) + n_dr, "legs": 4 if plinth > 0 else 0}
    total_depth = D + (ft if (n_doors or n_dr) else 0)
    out = {"parts": parts, "warnings": warnings, "params": p, "rules": r, "hardware": hardware,
           "outer": {"width": W, "height": H, "depth": D, "total_depth": total_depth}}
    if version == "v2":
        warnings += v2_errors + _geometry_errors_v2(parts, mid, t, {
            "width": W, "height": H, "depth_total": total_depth, "back_mount": r["back_mount"],
            "back_thickness": bt, "groove_depth": r["groove_depth"]}, shelves_overfull=bool(v2_errors))
        warnings += _pending_hardware_v2(parts, mid, r, float(p.get("elevation") or 0), plinth)
        out["engine_version"] = "v2"
    return out


_PENDING_REF = "Cantidad y tipo sin regla verificada (validaciones-carpintero.md V10); no se incluye en la cotización."


def _pending_hardware_v2(parts, mid, r, elevation, plinth):
    """Herrajes que las piezas del módulo necesitan pero que el motor no cuenta (fase 5).

    Solo avisa (level "warning", no bloquea la fabricación). No da cantidades ni precios: esas reglas están
    pendientes del carpintero de referencia. Cada aviso sale de un hecho que el motor ya conoce, no de una regla nueva.
    """
    out = []

    def pending(key, what, part_ids):
        out.append({"level": "warning", "code": "hardware_pending", "hardware": key, "parts": part_ids,
                    "msg": f"Herraje pendiente: {what}. {_PENDING_REF}"})

    shelf = next((x for x in parts if x["id"] == f"{mid}-shelf"), None)
    if shelf:  # los estantes de Emergent son regulables ("Estante regulable"): descansan en soportes
        pending("soportes_entrepano", f"soportes para {shelf['qty']} estante(s) regulable(s)", [shelf["id"]])
    carcass = [x["id"] for x in parts if x["role"] == "carcass"]
    if len(carcass) > 1:  # piezas del cuerpo unidas entre sí
        pending("fijacion_uniones", "fijaciones de las uniones del cuerpo", carcass)
    back = next((x for x in parts if x["id"] == f"{mid}-back"), None)
    if back and r["back_mount"] == "overlay":  # la propia pieza es "Fondo clavado/atornillado"
        pending("fijacion_fondo", "clavos o tornillos del fondo clavado", [back["id"]])
    if elevation > 0 and plinth == 0:  # mueble elevado sin zócalo: va colgado
        pending("suspension", f"herrajes de suspensión del mueble colgado a {elevation:g} mm", [])
    return out


def _geometry_errors_v2(parts, mid, t, ctx, shelves_overfull):
    """Fase 3: medidas no positivas, entrepaños dentro del nicho e interferencias entre piezas."""
    errors = []
    for pt in parts:
        dims = (pt["length"], pt["width"], pt["cut_length"], pt["cut_width"])
        if pt["role"] != "accessory" and min(dims) <= 0:
            errors.append({"level": "error", "code": "non_positive_dimension", "parts": [pt["id"]],
                           "msg": f"«{pt['name']}» tiene una medida nula o negativa ({pt['length']:g} × {pt['width']:g} mm)."})

    shelf = next((x for x in parts if x["id"] == f"{mid}-shelf"), None)
    niche = next((x for x in parts if x["id"] == f"{mid}-niche"), None)
    if shelf and niche:
        # Zona reservada al electrodoméstico: de la cara inferior de la repisa baja a la cara superior de la alta.
        lo = min(b[1] for b in niche["boxes"])
        hi = max(b[1] + b[4] for b in niche["boxes"])
        inside = [i + 1 for i, b in enumerate(shelf["boxes"]) if b[1] < hi - EPS and b[1] + b[4] > lo + EPS]
        if inside:
            errors.append({"level": "error", "code": "shelf_in_niche", "parts": [shelf["id"], niche["id"]],
                           "msg": f"Entrepaño(s) {', '.join(map(str, inside))} dentro del nicho del electrodoméstico "
                                  f"(de {lo:g} a {hi:g} mm). Reparto alrededor del nicho pendiente de definir."})

    skip = [("-shelf", "-niche")]  # ya informado por shelf_in_niche
    # Si los entrepaños no caben, su posición no tiene sentido: solo se informa shelves_no_space.
    skip_ids = [f"{mid}-shelf"] if shelves_overfull else []
    return errors + check_interference(parts, ctx, skip_pairs=skip, skip_ids=skip_ids)


def hinges_per_door(h: float) -> int:
    """Guía orientativa general; verificar con el fabricante."""
    return 2 if h <= 900 else 3 if h <= 1600 else 4 if h <= 2000 else 5


def default_module(template: str, prefs: dict | None = None) -> dict:
    tpl = TEMPLATES.get(template, TEMPLATES["custom"])
    return {"template": template, "name": tpl["label"], "params": deepcopy(tpl["defaults"])}
