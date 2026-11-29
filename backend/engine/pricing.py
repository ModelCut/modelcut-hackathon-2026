"""Deterministic pricing: internal cost vs sale price vs profit."""


def sale_from_cost(cost: float, pct: float, mode: str) -> float:
    if mode == "margin_on_sale":
        if pct >= 100:
            raise ValueError("El margen sobre venta debe ser menor a 100%")
        return cost / (1 - pct / 100)
    return cost * (1 + pct / 100)  # markup_on_cost


JUSTIFIED_ZERO = {"not_applicable", "included", "client_supplied"}  # coste 0 aceptado sin confirmación
JUSTIFICATIONS = JUSTIFIED_ZERO | {"pending"}  # "pending": pendiente de definir (sigue contando como incompleto)


def _num(v):
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f or f in (float("inf"), float("-inf")) else f


def _status_of(unit):
    if unit == 0:
        return "zero"
    if unit < 0:
        return "negative"
    return None


def _apply(ln: dict, overrides: dict, settings: dict) -> dict:
    """Precio final de una línea para ESTE proyecto. El catálogo no se modifica.

    Orden: justificación de coste cero > precio unitario del proyecto > ajuste del total (formato anterior) > catálogo.
    - `line_settings[key].unit`: precio unitario propio del proyecto. Con cantidad (tableros, cantos, herrajes) el
      coste es cantidad × precio, así sigue siendo correcto si cambia la cantidad. Sin cantidad (servicios,
      encimera) es el importe del concepto.
    - `line_settings[key].justification`: no_aplica | incluido | suministrado por el cliente -> coste 0 justificado;
      "pending" no cambia el coste, pero la línea queda pendiente.
    - `overrides[key]`: ajuste del total de la línea (proyectos anteriores). Se sigue respetando tal cual.
    Las líneas sin ajuste quedan exactamente igual que antes (más el campo `overridden: False`).
    """
    key = ln["key"]
    s = settings.get(key) if isinstance(settings.get(key), dict) else {}
    just = s.get("justification") if s.get("justification") in JUSTIFICATIONS else None
    unit_ov = _num(s.get("unit"))
    out = {**ln}
    if just in JUSTIFIED_ZERO or unit_ov is not None:
        out["catalog_cost"] = ln.get("cost")
        if "unit" in ln:
            out["catalog_unit"] = ln.get("unit")
        if ln.get("price_status"):
            out["catalog_price_status"] = ln["price_status"]
    if just in JUSTIFIED_ZERO:
        if "unit" in ln:
            out["unit"] = 0.0
        out["cost"] = 0.0
        out.pop("price_status", None)
        out["overridden"] = True
    elif unit_ov is not None:
        qty = _num(ln.get("qty"))
        if "unit" in ln and qty is not None:
            out["unit"], cost = unit_ov, qty * unit_ov
        else:
            cost = unit_ov
        out["cost"] = round(cost, 2)
        out.pop("price_status", None)
        st = _status_of(unit_ov)
        if st:
            out["price_status"] = st
        out["overridden"] = True
        out["unit_overridden"] = True
    else:
        c = overrides.get(key, ln["cost"])
        out["cost"] = round(float(c or 0), 2)
        out["overridden"] = key in overrides
    out["cost"] = round(float(out["cost"] or 0), 2)
    if just:
        out["justification"] = just
    return out


def compute_price(lines: list[dict], commercial: dict, overrides: dict | None = None, settings: dict | None = None) -> dict:
    """lines: [{key,label,cost}]; commercial: margin_mode, margin_pct, tax_pct, discount_pct.

    overrides: ajustes del total por línea (formato anterior); settings: precio unitario y justificación por línea.
    """
    overrides = overrides or {}
    settings = settings if isinstance(settings, dict) else {}
    out = [_apply(ln, overrides, settings) for ln in lines]
    cost = sum(l["cost"] for l in out)
    mode = commercial.get("margin_mode", "markup_on_cost")
    pct = float(commercial.get("margin_pct", 30))
    # Un subtotal ajustado a 0 es un valor válido (no vuelve al cálculo automático); vacío o no numérico sí.
    sub_ov = overrides.get("sale_subtotal")
    try:
        sub_ov = float(sub_ov) if sub_ov is not None and sub_ov != "" else None
    except (TypeError, ValueError):
        sub_ov = None
    subtotal = sub_ov if sub_ov is not None else sale_from_cost(cost, pct, mode)
    discount = subtotal * float(commercial.get("discount_pct", 0)) / 100
    taxable = subtotal - discount
    tax = taxable * float(commercial.get("tax_pct", 0)) / 100
    profit = taxable - cost
    return {"lines": out, "internal_cost": round(cost, 2), "margin_mode": mode, "margin_pct": pct,
            "sale_subtotal": round(subtotal, 2), "discount": round(discount, 2), "tax_pct": float(commercial.get("tax_pct", 0)),
            "tax": round(tax, 2), "total": round(taxable + tax, 2), "profit": round(profit, 2),
            "profit_pct_on_sale": round(100 * profit / taxable, 1) if taxable else 0}
