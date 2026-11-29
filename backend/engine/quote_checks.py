"""Validación comercial de cotizaciones (fase 8C). Funciones puras: no tocan la base de datos ni los precios.

Se aplica a las líneas finales de precio (después de los ajustes manuales `overrides`), que es lo que ve el
cliente. Dos niveles:
- **Bloqueo:** precio unitario o costo negativo, o total negativo. No se puede enviar, exportar ni aprobar;
  no hay confirmación que lo omita.
- **Incompleto:** cualquier concepto con coste 0 sin justificar (materiales, cantos, herrajes, encimera y
  también servicios: corte, mecanizado, mano de obra, montaje, instalación, transporte, subcontrataciones),
  un precio de catálogo ausente o no válido, un concepto marcado «pendiente de definir» o un total 0.
  Se puede continuar solo con una confirmación explícita, ligada a una huella del contenido y a los conceptos
  confirmados: si cambian conceptos o precios, hay que confirmar de nuevo.

Un coste 0 justificado en el proyecto (no aplica, incluido en otro coste, suministrado por el cliente) no
pide confirmación. Antes (fase 8C), los servicios en 0 nunca se consideraban incompletos; se cambió a
petición del propietario (decisión 2 de la fase previa a los concursos).
"""
import hashlib
import json
import math

from engine.pricing import JUSTIFIED_ZERO

PROBLEM = {"zero", "missing", "invalid"}
CATALOG_PREFIXES = ("board:", "edge:", "hw:", "ct:")  # líneas con precio de catálogo
REASON_TEXT = {"negative": "precio unitario negativo", "negative_cost": "costo negativo", "negative_total": "total negativo",
               "zero": "precio 0", "missing": "sin precio", "invalid": "precio no válido", "pending": "pendiente de definir",
               "zero_total": "total 0"}


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else f


def price_issues(pricing: dict) -> dict:
    """Clasifica las líneas de una cotización. Devuelve bloqueos, incompletos y la huella del contenido."""
    blocking, incomplete = [], []
    for ln in (pricing or {}).get("lines", []):
        key, status = ln.get("key", ""), ln.get("price_status")
        unit, cost = _num(ln.get("unit")), _num(ln.get("cost"))
        concept = {"key": key, "label": ln.get("label", key), "group": ln.get("group", ""), "qty": ln.get("qty"),
                   "unit": ln.get("unit"), "cost": ln.get("cost")}
        if status == "negative" or (unit is not None and unit < 0):
            blocking.append({**concept, "reason": "negative"})
        elif cost is not None and cost < 0:
            blocking.append({**concept, "reason": "negative_cost"})
        else:
            just = ln.get("justification")
            if just in JUSTIFIED_ZERO:
                continue  # coste 0 justificado en el proyecto
            if just == "pending":
                incomplete.append({**concept, "reason": "pending"})
            elif cost is None or cost <= 0:
                # Coste final 0: un precio de catálogo en 0, ausente o no válido, un ajuste del proyecto a 0
                # (antes no se detectaba porque el precio unitario seguía siendo el del catálogo) o un servicio en 0.
                incomplete.append({**concept, "reason": status if status in PROBLEM else "zero"})
    lines = (pricing or {}).get("lines", [])
    for k in ("sale_subtotal", "total"):
        v = _num((pricing or {}).get(k))
        if v is not None and v < 0:
            blocking.append({"key": k, "label": "Subtotal de venta" if k == "sale_subtotal" else "Total", "group": "Totales",
                             "qty": None, "unit": None, "cost": v, "reason": "negative_total"})
    total = _num((pricing or {}).get("total"))
    if lines and total is not None and total == 0 and not any(b["key"] == "total" for b in blocking):
        incomplete.append({"key": "total", "label": "Total", "group": "Totales", "qty": None, "unit": None, "cost": 0.0,
                           "reason": "zero_total"})
    return {"blocking": blocking, "incomplete": incomplete, "fingerprint": fingerprint(pricing)}


def _is_zero(ln):
    v = _num(ln.get("unit")) if "unit" in ln else _num(ln.get("cost"))
    return v == 0


def fingerprint(pricing: dict) -> str:
    """Huella de los conceptos con precio: clave, cantidad, precio unitario, costo, estado y ajuste, más los totales."""
    p = pricing or {}
    # La justificación solo se añade si existe: las huellas de cotizaciones anteriores no cambian.
    lines = [[ln.get("key"), ln.get("qty"), ln.get("unit"), ln.get("cost"), ln.get("price_status"), bool(ln.get("overridden"))]
             + ([ln["justification"]] if ln.get("justification") else [])
             for ln in p.get("lines", [])]
    totals = [p.get(k) for k in ("internal_cost", "sale_subtotal", "discount", "tax", "total")]
    raw = json.dumps([lines, totals], sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def check_quote(quote: dict) -> dict:
    """Estado comercial de una cotización guardada: problemas y si la confirmación vigente sigue siendo válida."""
    res = price_issues(((quote or {}).get("snapshot") or {}).get("pricing") or {})
    conf = (quote or {}).get("price_confirmation") or {}
    # La confirmación vale para el contenido (huella) y para los conceptos que se confirmaron. Si una regla nueva
    # añade conceptos incompletos a una cotización ya confirmada, se pide confirmar de nuevo.
    concepts = conf.get("concepts")
    covered = concepts is None or {i["key"] for i in res["incomplete"]} <= set(concepts)
    res["confirmed"] = bool(res["incomplete"]) and conf.get("fingerprint") == res["fingerprint"] and covered
    res["can_proceed"] = not res["blocking"] and (not res["incomplete"] or res["confirmed"])
    return res


def _summary(items):
    return "; ".join(f"{i['label']} ({REASON_TEXT.get(i['reason'], i['reason'])})" for i in items[:6]) + ("…" if len(items) > 6 else "")


def commercial_gate(quote: dict, action: str):
    """None si la acción puede seguir; si no, el detalle del error HTTP 409 (bloqueo o confirmación pendiente)."""
    c = check_quote(quote)
    if c["blocking"]:
        return {"code": "price_blocked", "action": action, "blocking": c["blocking"], "incomplete": c["incomplete"],
                "fingerprint": c["fingerprint"],
                "msg": f"No se puede {action}: hay precios negativos. Corrígelos y actualiza la cotización. {_summary(c['blocking'])}"}
    if c["incomplete"] and not c["confirmed"]:
        return {"code": "price_confirmation_required", "action": action, "blocking": [], "incomplete": c["incomplete"],
                "fingerprint": c["fingerprint"],
                "msg": f"La cotización puede estar incompleta: confirma antes de {action}. {_summary(c['incomplete'])}"}
    return None


def portal_gate(quote: dict):
    """Portal del cliente: solo se bloquean los negativos (cotizaciones compartidas antes de esta validación)."""
    return bool(price_issues(((quote or {}).get("snapshot") or {}).get("pricing") or {})["blocking"])
