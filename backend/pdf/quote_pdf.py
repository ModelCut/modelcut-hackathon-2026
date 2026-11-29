"""Quote PDF (client-facing: never includes internal costs)."""
import io
import base64
from datetime import datetime, timedelta
from xml.sax.saxutils import escape as xml_escape
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from doc_i18n import SYSTEM_EN, countertop_type, space_name, system_text  # noqa: F401 (SYSTEM_EN: pruebas de idioma)
from doc_i18n import localize_detail as _localize_detail

CHESTNUT = colors.HexColor("#8B5A3C")
DARK = colors.HexColor("#111827")
ORANGE = colors.HexColor("#FF7300")
MUTED = colors.HexColor("#64748B")


# DEV-028: textos fijos del PDF por idioma. Español por defecto; un idioma desconocido usa el español.
# Solo cambian las etiquetas: importes (formato del país), medidas, nombres y textos del carpintero no se traducen.
LABELS = {
    "es": {"quote": "Cotización", "revision": "Revisión", "date": "Fecha", "valid": "Válida hasta", "client": "Cliente",
           "description": "Descripción", "subtotal": "Subtotal", "discount": "Descuento", "tax": "Impuesto", "total": "TOTAL",
           "sketch": "boceto orientativo", "ct_visual": "Encimera ({type}) solo para visualización: no incluida en esta cotización.",
           "payment_terms": "Forma de pago", "deposit": "Anticipo", "payment_methods": "Medios de pago", "delivery": "Entrega estimada",
           "included": "Incluye", "excluded": "No incluye", "warranty": "Garantía", "conditions": "Condiciones",
           "footer": "Colores orientativos hasta confirmar muestra física. Documento generado con ModelCut.",
           "carcass": "Estructura", "fronts": "Frentes"},
    "en": {"quote": "Quote", "revision": "Revision", "date": "Date", "valid": "Valid until", "client": "Client",
           "description": "Description", "subtotal": "Subtotal", "discount": "Discount", "tax": "Tax", "total": "TOTAL",
           "sketch": "approximate sketch", "ct_visual": "Countertop ({type}) for display only: not included in this quote.",
           "payment_terms": "Payment terms", "deposit": "Deposit", "payment_methods": "Payment methods", "delivery": "Estimated delivery",
           "included": "Includes", "excluded": "Does not include", "warranty": "Warranty", "conditions": "Conditions",
           "footer": "Colors are approximate until a physical sample is confirmed. Document generated with ModelCut.",
           "carcass": "Carcass", "fronts": "Fronts"},
}


# DEV-028b/d: textos predeterminados de ModelCut que pueden aparecer en el PDF (medios de pago, nombres de plantilla
# usados como nombre de módulo, materiales del catálogo genérico, «Espacio N», tipo de encimera). Se traducen solo si
# conservan el texto original; lo que escribió el carpintero queda igual (doc_i18n.py, compartido con el CSV).

def labels(lang):
    return LABELS.get(lang if isinstance(lang, str) else "es", LABELS["es"])


def localize_detail(detail, lang):
    """Detalle de la partida («… mm · Estructura: X · Frentes: Y», guardado en español): etiquetas y materiales genéricos."""
    if labels(lang) is LABELS["es"]:
        return detail
    L = labels(lang)
    return _localize_detail(detail, lang, L["carcass"], L["fronts"])


def money(v, country):
    d = int(country.get("decimals", 0))
    s = f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{country.get('currency_symbol', '$')} {s}"


def _elevation(c, x0, y0, w, h, geometry, space, L=LABELS["es"], lang="es"):
    mods = [g for g in geometry if g["space_id"] == space["id"] and g["visible"]]
    if not mods:
        return
    sw = float(space.get("width") or max(g["x"] + g["outer"]["width"] for g in mods))
    sh = float(space.get("height") or max(g["elevation"] + g["outer"]["height"] for g in mods) + 100)
    s = min(w / sw, h / sh)
    c.setStrokeColor(MUTED)
    c.setLineWidth(0.4)
    c.rect(x0, y0, sw * s, sh * s)
    for g in mods:
        for bx in g["boxes"]:
            x, y, z, dx, dy, dz = bx["b"]
            if bx["role"] in ("front", "plinth"):
                c.setFillColor(colors.HexColor("#F5EBE4") if bx["role"] == "front" else colors.HexColor("#E2E8F0"))
                c.setStrokeColor(DARK)
                c.rect(x0 + (g["x"] + x) * s, y0 + (g["elevation"] + y) * s, dx * s, dy * s, fill=1)
        c.setStrokeColor(CHESTNUT)
        c.rect(x0 + g["x"] * s, y0 + g["elevation"] * s, g["outer"]["width"] * s, g["outer"]["height"] * s)
        c.setFillColor(DARK)
        c.setFont("Helvetica", 6)
        c.drawCentredString(x0 + (g["x"] + g["outer"]["width"] / 2) * s, y0 + (g["elevation"] + g["outer"]["height"]) * s + 2, f"{g['outer']['width']:.0f}")
    c.setFont("Helvetica", 7)
    c.drawString(x0, y0 - 9, f"{space_name(space['name'], lang)} — {sw:.0f} × {sh:.0f} mm ({L['sketch']})")
    ct = space.get("countertop") or {}
    if ct.get("mode") == "visual":
        c.setFillColor(ORANGE)
        c.drawString(x0, y0 - 18, L["ct_visual"].format(type=countertop_type(ct.get("type", ""), lang)))


def para_text(value) -> str:
    """Texto del usuario para un Paragraph de reportlab (DEV-029b, R5). Paragraph interpreta marcado XML: sin escapar, una
    etiqueta mal formada rompe el PDF (también el del portal público) y <img src="..."> incrustaría archivos del servidor.
    Se escapa todo y solo se convierten los saltos de línea."""
    return xml_escape(str(value if value is not None else "")).replace("\r\n", "\n").replace("\n", "<br/>")


def build_pdf(q, company, client, country, logo_b64=None, lang="es") -> bytes:
    L = labels(lang)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W, H = A4
    st = getSampleStyleSheet()["BodyText"]
    st.fontSize, st.leading = 8.5, 11
    y = H - 20 * mm
    if logo_b64:
        try:
            c.drawImage(ImageReader(io.BytesIO(base64.b64decode(logo_b64))), 18 * mm, y - 12 * mm, 40 * mm, 16 * mm, preserveAspectRatio=True, mask="auto")
        except Exception:
            pass
    c.setFillColor(DARK)
    c.setFont("Helvetica-Bold", 13)
    c.drawRightString(W - 18 * mm, y, company.get("name") or "")
    c.setFont("Helvetica", 8)
    c.setFillColor(MUTED)
    for i, line in enumerate(filter(None, [company.get("tax_id"), company.get("phone"), company.get("email"), ", ".join(filter(None, [company.get("address"), company.get("city")]))])):
        c.drawRightString(W - 18 * mm, y - (11 + i * 10), line)
    y -= 34 * mm
    c.setFillColor(CHESTNUT)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(18 * mm, y, f"{L['quote']} {q['number']}")
    c.setFont("Helvetica", 9)
    c.setFillColor(DARK)
    issued = (q.get("shared_at") or q["created_at"])[:10]
    valid = (datetime.fromisoformat(issued) + timedelta(days=int(q.get("validity_days") or 15))).date().isoformat()
    c.drawString(18 * mm, y - 13, f"{L['revision']} R{q['revision']} · {L['date']} {issued} · {L['valid']} {valid}")
    if client:
        c.drawString(18 * mm, y - 25, f"{L['client']}: {client.get('name','')}  {client.get('phone') or ''}  {client.get('address') or ''}")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(18 * mm, y - 42, q.get("title") or "")
    y -= 50
    if q.get("intro"):
        p = Paragraph(para_text(q["intro"]), st)
        _, ph = p.wrap(W - 36 * mm, 200)
        p.drawOn(c, 18 * mm, y - ph)
        y -= ph + 8
    vis = q.get("visibility", {})
    rows = [["#", L["description"]]] + [[str(i + 1), Paragraph(f"<b>{para_text(system_text(it['description'], lang))}</b><br/>{para_text(localize_detail(it['detail'], lang)) if vis.get('item_detail', True) else ''}", st)] for i, it in enumerate(q["items"])]
    t = Table(rows, colWidths=[10 * mm, W - 46 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), DARK), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8),
                           ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#E2E8F0")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    _, th = t.wrap(W, H)
    if y - th < 120:
        c.showPage()
        y = H - 20 * mm
    t.drawOn(c, 18 * mm, y - th)
    y -= th + 14
    tot = q["totals"]
    for key, label, val, bold in (("subtotal", L["subtotal"], tot["sale_subtotal"], False), ("discount", L["discount"], -tot["discount"], False),
                                  ("tax", f"{L['tax']} ({tot['tax_pct']:g}%)", tot["tax"], False), ("total", L["total"], tot["total"], True)):
        if key == "discount" and not tot["discount"]:
            continue
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 11 if bold else 9)
        c.setFillColor(CHESTNUT if bold else DARK)
        c.drawRightString(W - 60 * mm, y, label)
        c.drawRightString(W - 18 * mm, y, money(val, country))
        y -= 14
    if vis.get("drawing_2d", True):
        for sp in q["snapshot"]["spaces"]:
            if y < 110:
                c.showPage()
                y = H - 20 * mm
            _elevation(c, 18 * mm, y - 75 * mm, W - 36 * mm, 70 * mm, q["snapshot"]["geometry"], sp, L, "en" if L is LABELS["en"] else "es")
            y -= 85 * mm
    terms = [(L["payment_terms"], q.get("payment_terms")), (L["deposit"], f"{q['deposit_pct']}%" if q.get("deposit_pct") else ""),
             (L["payment_methods"], ", ".join(system_text(m, lang) for m in (q.get("payment_methods") or []))), (L["delivery"], q.get("delivery_estimate")),
             (L["included"], q.get("included")), (L["excluded"], q.get("excluded")), (L["warranty"], q.get("warranty")), (L["conditions"], q.get("conditions"))]
    for label, val in terms:
        if not val:
            continue
        p = Paragraph(f"<b>{para_text(label)}:</b> {para_text(val)}", st)
        _, ph = p.wrap(W - 36 * mm, 300)
        if y - ph < 30:
            c.showPage()
            y = H - 20 * mm
        p.drawOn(c, 18 * mm, y - ph)
        y -= ph + 5
    c.setFont("Helvetica", 7)
    c.setFillColor(MUTED)
    c.drawString(18 * mm, 12 * mm, L["footer"])
    c.save()
    return buf.getvalue()
