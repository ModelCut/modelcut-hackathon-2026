"""Paridad del motor de Emergent con los casos de referencia de Kiro.

Compara `build_module` con los valores exactos de Kiro (docs/architecture/motor-despiece.md §5),
guardados en `fixtures/kiro_reference_cases.json`. Las mismas 300 comprobaciones se ejecutan
con el motor v1 (producción) y con el v2 (experimental).

Cada comprobación tiene un id `version:caso:pieza:campo`. Las diferencias conocidas están en
`KNOWN` (v1) y se marcan como fallo esperado estricto. Para v2 se quitan los códigos de
`FIXED_IN["v2"]`; una comprobación sin códigos restantes debe pasar. Si una corrección futura
arregla algo, la prueba avisa (XPASS) y hay que actualizar `KNOWN` o `FIXED_IN`.

Uso:
  pytest tests/test_kiro_parity.py          (si pytest está instalado)
  python tests/test_kiro_parity.py          (sin pytest; imprime el informe)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.parametric import build_module, hinges_per_door  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "kiro_reference_cases.json"
DATA = json.loads(FIXTURE.read_text(encoding="utf-8"))
TOL = 1e-6  # mm; solo absorbe ruido de coma flotante, no redondeos
VERSIONS = ("v1", "v2")

# Diferencias conocidas (ver .kiro/specs/integracion-motor-parametrico/auditoria.md).
# D = error o carencia de Emergent que se corregirá; C = convención de Emergent que se mantiene.
DIFFS = {
    "D01": "medidas redondeadas a 0,1 mm en float (556,55 -> 556,5)",
    "D02": "grosor de canto global 0,45 mm; no lee el canto de 2 mm de las puertas",
    "D03": "sin medida terminada real prevista",
    "D04": "fondo clavado (overlay) restado dos veces en la profundidad del entrepaño",
    "D05": "reparto de entrepaños sin descontar su espesor (huecos desiguales, alturas no enteras)",
    "D06": "fondo clavado desplazado en 3D: cuerpo en z=0 en vez de z=espesor del fondo",
    "D07": "no hay entrepaño fijo (ancho interior completo); todos son regulables",
    "D08": "sin tornillos de unión, clips de zócalo, soportes, colgadores ni anclajes",
    "D09": "siempre 4 patas; Kiro usa 6 por encima de 1000 mm",
    "D10": "bisagras por alto de puerta; Kiro usa 3 por encima de 600 mm de ancho",
    "D11": "sin error cuando los entrepaños no caben en el alto libre",
    "D12": "umbrales de aviso distintos (estante > 1000 mm frente a 800; puerta > 600 frente a 650)",
    "D13": "travesaño delantero sin canto",
    "D14": "lateral de mueble suspendido sin canto inferior",
    "D15": "baño: entrepaño sin hueco de 100 mm para tuberías ni reparto bajo el sifón (ni sus errores)",
    "D16": "metros de canto sobre la medida solicitada en vez de la de corte",
    "D17": "las patas generan un zócalo de tablero",
    "D18": "mínimo 2 × espesor + 50 mm de alto interior bloquea casos que Kiro calcula",
    "C01": "zócalo de Emergent: 98 mm (2 mm al suelo), canto frontal y frente a 32 mm del cuerpo",
    "P01": "pendiente de validar (validaciones-carpintero.md V1): Kiro redondea el hueco entre entrepaños a mm "
           "enteros hacia abajo y deja el sobrante arriba; Emergent v2 reparte huecos exactos",
}

_KNOWN_BY_CODE = {
    "D01": ["K1:lateral:corte", "K1:techo:corte", "K1:piso:corte", "K1:entrepano:corte", "K2:techo:corte", "K2:piso:corte",
            "C1:lateral:corte", "C1:piso:corte", "C1:entrepano:corte", "C-L-801:puerta:corte",
            "B1:lateral:corte", "B1:piso:corte", "B1:entrepano:corte",
            "E1:lateral:corte", "E1:techo:corte", "E1:piso:corte", "E1:entrepano_regulable:corte"],
    "D02": ["C1:puerta:corte", "C1:puerta:canto", "C2:puerta:corte", "C-L-801:puerta:corte", "B1:puerta:corte", "B2:puerta:corte"],
    "D03": ["K1:lateral:terminada", "K1:techo:terminada", "K1:piso:terminada", "K1:entrepano:terminada", "K1:fondo:terminada",
            "K1-sin-descuento:lateral:terminada",
            "C1:lateral:terminada", "C1:piso:terminada", "C1:travesano_delantero:terminada", "C1:travesano_trasero:terminada",
            "C1:entrepano:terminada", "C1:fondo:terminada", "C1:puerta:terminada", "C1:zocalo:terminada",
            "C1-sin-descuento:puerta:terminada",
            "B1:lateral:terminada", "B1:piso:terminada", "B1:travesano_delantero:terminada", "B1:travesano_trasero:terminada",
            "B1:entrepano:terminada", "B1:fondo:terminada", "B1:puerta:terminada"],
    # Las medidas terminadas de entrepaños y zócalo heredan la diferencia de la medida nominal
    # (se ve desde v2, que ya calcula la terminada; en v1 fallaban antes por D03).
    "D04": ["K1:entrepano:sol", "K1:entrepano:corte", "K1:entrepano:terminada",
            "C1:entrepano:sol", "C1:entrepano:corte", "C1:entrepano:terminada",
            "E1:entrepano_regulable:sol", "E1:entrepano_regulable:corte"],
    "D05": ["K1:entrepano:y", "C1:entrepano:pos", "E1:entrepano_regulable:y", "E3:entrepano_fijo:y"],
    "D06": ["K1:lateral:pos", "K1:techo:pos", "K1:piso:pos",
            "C1:lateral:pos", "C1:piso:pos", "C1:travesano_delantero:pos", "C1:travesano_trasero:pos",
            "B1:lateral:pos", "B1:piso:pos", "B1:travesano_delantero:pos", "B1:travesano_trasero:pos",
            "E1:lateral:pos", "E1:techo:pos", "E1:piso:pos"],
    "D07": ["K1:entrepano:sol", "K1:entrepano:corte", "K1:entrepano:terminada", "K1:entrepano:canto",
            "E1:entrepano_fijo:existe", "E1:entrepano_fijo:cantidad", "E1:entrepano_fijo:sol", "E1:entrepano_fijo:corte",
            "E1:entrepano_fijo:canto", "E1:entrepano_fijo:pos",
            "E1:entrepano_regulable:cantidad", "E1:entrepano_regulable:canto", "E1:entrepano_regulable:x", "E1:entrepano_regulable:y"],
    "D08": ["K1:herraje:tornillos_union", "K2:herraje:tornillos_union", "K3:herraje:tornillos_union",
            "C1:herraje:tornillos_union", "C1:herraje:clips_zocalo", "C1:herraje:soportes_entrepano",
            "C2:herraje:clips_zocalo", "C3:herraje:clips_zocalo",
            "B1:herraje:tornillos_union", "B1:herraje:colgadores", "B1:herraje:soportes_entrepano",
            "E1:herraje:tornillos_union", "E1:herraje:soportes_entrepano", "E1:herraje:anclajes_antivuelco",
            "E2:herraje:tornillos_union", "E3:herraje:tornillos_union"],
    "D09": ["C3:herraje:patas_niveladoras", "C-L-patas-1001:herraje:patas_niveladoras", "B3:herraje:patas_niveladoras"],
    "D10": ["C3:herraje:bisagras", "C-L-puerta-601:herraje:bisagras"],
    "D11": ["K-L-30-entrepanos:error"],
    "D12": ["K1:aviso:advertencia_luz_entrepano", "C3:aviso:advertencia_ancho_puerta", "E3:aviso:advertencia_luz_entrepano"],
    "D13": ["C1:travesano_delantero:corte", "C1:travesano_delantero:canto", "B1:travesano_delantero:corte"],
    "D14": ["B1:lateral:corte", "B1:lateral:canto"],
    # B-L-13 y B-L-fondo-120 eran D11 hasta la fase 3: los errores de Kiro vienen de la zona del sifón y del
    # hueco de tuberías (reglas de baño), no de que los entrepaños no quepan en el alto libre.
    "D15": ["B1:entrepano:sol", "B1:entrepano:corte", "B1:entrepano:terminada", "B1:entrepano:pos",
            "B-L-13-entrepanos:error", "B-L-fondo-120:error"],
    "D16": ["C1:puerta:canto"],
    "D17": ["B2:piezas_extra"],
    "D18": ["K-L-55:error"],
    "C01": ["C1:zocalo:sol", "C1:zocalo:corte", "C1:zocalo:terminada", "C1:zocalo:canto", "C1:zocalo:pos"],
    # Hueco no entero (K1 502,5; E1 338,4; E3 642,67): en v1 también fallan por esto, además de D05.
    "P01": ["K1:entrepano:y", "E1:entrepano_regulable:y", "E3:entrepano_fijo:y"],
}

# Códigos corregidos por cada versión (solo se añaden cuando la versión demuestra que pasan).
FIXED_IN = {"v1": set(), "v2": {"D01", "D02", "D03", "D04", "D05", "D06", "D11", "D13"}}

# id de comprobación (sin versión) -> "D04+D07" (todas las causas que explican la diferencia en v1)
KNOWN_V1 = {}
for _code, _ids in _KNOWN_BY_CODE.items():
    for _cid in _ids:
        KNOWN_V1[_cid] = f"{KNOWN_V1[_cid]}+{_code}" if _cid in KNOWN_V1 else _code

# Comprobaciones que pasan en una versión aunque su causa siga abierta, porque el resultado coincide
# con Kiro por otra regla. Se listan con el motivo para no confundirlas con una corrección.
COINCIDENT = {
    "v1": {},
    "v2": {
        # Kiro da error por falta de sitio tras las tuberías (D15, sin implementar). v2 da error porque los
        # dos travesaños de 100 mm se solapan 83 mm en 117 mm de fondo útil (validación geométrica, fase 3).
        "B-L-fondo-120:error": "D15",
    },
}

# id con versión -> códigos que siguen pendientes en esa versión
KNOWN = {}
for _v in VERSIONS:
    for _cid, _codes in KNOWN_V1.items():
        if _cid in COINCIDENT[_v]:
            continue
        _left = [c for c in _codes.split("+") if c not in FIXED_IN[_v]]
        if _left:
            KNOWN[f"{_v}:{_cid}"] = "+".join(_left)


def describe(codes):
    return "; ".join(f"{c}: {DIFFS[c]}" for c in codes.split("+"))


# ---------------------------------------------------------------- Emergent

def run_case(case, version):
    th = {**DATA["thickness"], **case.get("thickness", {})}
    rules = {**DATA["base_rules"], **case.get("rules", {})}
    module = {"id": "m", "template": case["template"], "params": case["params"]}
    if version == "v1":
        return build_module(module, th, rules)
    return build_module(module, th, rules, engine_version=version, edge_thickness=DATA["edge_thickness"])


def find_part(res, suffix):
    return next((p for p in res["parts"] if p["id"] == "m" + suffix), None)


def emergent_hardware(res, key):
    """Valor de Emergent para un herraje de Kiro, o None si Emergent no lo modela."""
    hw = res.get("hardware") or {}
    if key == "bisagras":
        # Regla del motor (hinges_per_door por alto), por copia de puerta. No usa params.doors.
        return sum(hinges_per_door(p["length"]) * p["qty"] for p in res["parts"] if p["id"].startswith("m-door"))
    if key == "manillas":
        return hw.get("fronts", 0)
    if key == "patas_niveladoras":
        return hw.get("legs", 0)
    return None


def close(a, b):
    return a is not None and b is not None and abs(float(a) - float(b)) <= TOL


def close_list(a, b):
    return a is not None and len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))


# ---------------------------------------------------------------- comprobaciones

def emergent_suffix(pc, version):
    """Pieza de Emergent equivalente. `emergent_v2` permite otra pieza en v2 (p. ej. travesaños separados)."""
    return pc.get(f"emergent_{version}", pc.get("emergent"))


def piece_checks(case, res, pc, version):
    cid = f"{version}:{case['id']}:{pc['kiro']}"
    suffix = emergent_suffix(pc, version)
    part = find_part(res, suffix) if suffix else None
    sel = pc.get(f"boxes_{version}", pc.get("boxes"))  # una clave por versión, si la pieza cambió de forma
    boxes = None
    if part is not None:
        boxes = [part["boxes"][i] for i in sel] if sel is not None else part["boxes"]

    def dims(kind, want):
        if part is None:
            return False, "sin pieza"
        if kind == "sol":
            got = [part["length"], part["width"]]
        elif kind == "corte":
            got = [part["cut_length"], part["cut_width"]]
        else:
            got = [part.get("finished_length"), part.get("finished_width")]
        ok = all(w is None or close(g, w) for g, w in zip(got, want))
        return ok, f"{got} != {want}"

    checks = [(f"{cid}:existe", lambda: (part is not None, "Emergent no tiene la pieza"))]
    if "qty" in pc:
        checks.append((f"{cid}:cantidad", lambda: (
            part is not None and (len(boxes) if sel is not None else part["qty"]) == pc["qty"],
            f"{None if part is None else (len(boxes) if sel is not None else part['qty'])} != {pc['qty']}")))
    for kind in ("sol", "corte", "terminada"):
        if kind in pc:
            checks.append((f"{cid}:{kind}", lambda k=kind: dims(k, pc[k])))
    if "canto" in pc:
        def canto():
            if part is None:
                return False, "sin pieza"
            total = part["edge_m"] * 1000
            got = total / part["qty"] * len(sel) if sel is not None else total
            return close(got, pc["canto"]), f"{round(got, 3)} != {pc['canto']}"
        checks.append((f"{cid}:canto", canto))
    if "pos" in pc:
        def pos():
            if part is None:
                return False, "sin pieza"
            got = sorted([[round(v, 3) for v in b[:3]] for b in boxes])
            want = sorted(pc["pos"])
            return all(close_list(g, w) for g, w in zip(got, want)) and len(got) == len(want), f"{got} != {want}"
        checks.append((f"{cid}:pos", pos))
    for axis, idx in (("x", 0), ("y", 1)):
        if axis in pc:
            def coord(a=axis, i=idx):
                if part is None:
                    return False, "sin pieza"
                got = sorted(round(b[i], 3) for b in boxes)
                return close_list(got, sorted(pc[a])), f"{got} != {pc[a]}"
            checks.append((f"{cid}:{axis}", coord))
    return checks


def case_checks(case, version):
    res = run_case(case, version)
    pre = f"{version}:{case['id']}"
    checks = []
    for pc in case.get("pieces", []):
        checks += piece_checks(case, res, pc, version)
    for key, want in case.get("hardware", {}).items():
        got = emergent_hardware(res, key)
        if got is None and want == 0:
            continue  # Emergent no lo modela y Kiro espera 0: nada que comparar
        checks.append((f"{pre}:herraje:{key}", lambda g=got, w=want: (g == w, f"{g} != {w}")))
    codes = {w["code"] for w in res["warnings"]}
    for kcode, want in case.get("warnings", {}).items():
        ecode = DATA["warning_map"][kcode]
        checks.append((f"{pre}:aviso:{kcode}", lambda e=ecode, w=want: ((e in codes) == w, f"{e} {'presente' if e in codes else 'ausente'}, Kiro {'sí' if w else 'no'}")))
    if "error" in case:
        has_err = any(w["level"] == "error" for w in res["warnings"])
        checks.append((f"{pre}:error", lambda: (has_err == case["error"], f"Emergent error={has_err}, Kiro error={case['error']}")))
    if case.get("complete"):
        mapped = {emergent_suffix(pc, version) for pc in case["pieces"] if emergent_suffix(pc, version)}
        extra = sorted(p["id"][1:] for p in res["parts"] if p["id"][1:] not in mapped and p["role"] != "accessory")
        checks.append((f"{pre}:piezas_extra", lambda: (not extra, f"Emergent añade {extra}")))
    return checks


ALL_CHECKS = [c for v in VERSIONS for case in DATA["cases"] for c in case_checks(case, v)]


# ---------------------------------------------------------------- pytest

try:
    import pytest
except ImportError:  # el arnés también corre sin pytest
    pytest = None

if pytest is not None:
    def _param(cid, fn):
        if cid in KNOWN:
            return pytest.param(fn, id=cid, marks=pytest.mark.xfail(strict=True, reason=describe(KNOWN[cid])))
        return pytest.param(fn, id=cid)

    @pytest.mark.parametrize("check", [_param(cid, fn) for cid, fn in ALL_CHECKS])
    def test_kiro_parity(check):
        ok, detail = check()
        assert ok, detail

    def test_known_ids_exist():
        ids = {cid for cid, _ in ALL_CHECKS}
        assert not (set(KNOWN) - ids), f"KNOWN con ids inexistentes: {sorted(set(KNOWN) - ids)}"


# ---------------------------------------------------------------- informe sin pytest

def report():
    ids = {cid for cid, _ in ALL_CHECKS}
    stale = sorted(set(KNOWN) - ids)
    rows = []
    counts = {v: {"PASS": 0, "XFAIL": 0, "FAIL": 0, "XPASS": 0} for v in VERSIONS}
    by_code = {v: {} for v in VERSIONS}
    cases = {}
    for cid, fn in ALL_CHECKS:
        v, case = cid.split(":")[:2]
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"excepción: {exc!r}"
        known = KNOWN.get(cid)
        status = ("XPASS" if known else "PASS") if ok else ("XFAIL" if known else "FAIL")
        counts[v][status] += 1
        cases.setdefault(case, {x: [0, 0] for x in VERSIONS})
        cases[case][v][1] += 1
        cases[case][v][0] += ok
        if known and not ok:
            for code in known.split("+"):
                by_code[v].setdefault(code, []).append(cid)
        if status != "PASS":
            rows.append(f"{status:<6} {cid:<48} {known or '':<9} {detail}")
    for v in VERSIONS:
        n = sum(counts[v].values())
        print(f"{v}: {n} comprobaciones  " + "  ".join(f"{k}={c}" for k, c in counts[v].items()))
    if stale:
        print("KNOWN con ids inexistentes:", stale)
    print("\nPor diferencia conocida (una comprobación puede tener varias causas):")
    for code in sorted(DIFFS):
        n1, n2 = len(by_code["v1"].get(code, [])), len(by_code["v2"].get(code, []))
        if n1 or n2:
            print(f"  {code}  v1={n1:<3} v2={n2:<3} {DIFFS[code]}")
    print("\nPor caso (coinciden / total):")
    for case, per in cases.items():
        print(f"  {case:<20} " + "  ".join(f"{v} {per[v][0]}/{per[v][1]}" for v in VERSIONS))
    print("\nDetalle (no PASS):")
    print("\n".join(rows))
    bad = sum(counts[v]["FAIL"] + counts[v]["XPASS"] for v in VERSIONS)
    return 0 if bad == 0 and not stale else 1


if __name__ == "__main__":
    sys.exit(report())
