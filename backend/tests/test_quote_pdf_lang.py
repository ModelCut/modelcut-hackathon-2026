"""DEV-028a: idioma del PDF de la cotización (parámetro `lang`, español por defecto).

Solo cambian las etiquetas fijas del PDF. Importes, medidas, nombres y textos del carpintero no se traducen.
Datos ficticios; sin MongoDB, FastAPI ni credenciales.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pdf import quote_pdf  # noqa: E402
from test_quote_commercial import USER, run, setup  # noqa: E402

DETAIL = "600 × 870 × 560 mm · Estructura: Melamina blanca 18 · Frentes: Roble 18"
QUOTE = {"number": "COT-0001", "revision": 2, "created_at": "2026-11-24T10:00:00+00:00", "validity_days": 15, "title": "Cocina",
         "items": [{"description": "Mueble bajo", "detail": DETAIL}], "visibility": {"item_detail": True, "drawing_2d": True},
         "totals": {"sale_subtotal": 1000000, "discount": 50000, "tax_pct": 19, "tax": 180500, "total": 1130500},
         "snapshot": {"spaces": [], "geometry": []}, "payment_terms": "50 % anticipo", "warranty": "1 año"}
COMPANY = {"name": "Taller ficticio"}
COUNTRY = {"decimals": 0, "currency_symbol": "$"}


def _texts(monkeypatch, lang):
    """Textos dibujados en el PDF (drawString/drawRightString y párrafos), capturados sin descomprimir el archivo."""
    seen = []
    base = quote_pdf.canvas.Canvas

    class Capture(base):
        def drawString(self, x, y, text, *a, **k):
            seen.append(text)
            return super().drawString(x, y, text, *a, **k)

        def drawRightString(self, x, y, text, *a, **k):
            seen.append(text)
            return super().drawRightString(x, y, text, *a, **k)

    real_par = quote_pdf.Paragraph

    def par(text, *a, **k):
        seen.append(text)
        return real_par(text, *a, **k)

    monkeypatch.setattr(quote_pdf.canvas, "Canvas", Capture)
    monkeypatch.setattr(quote_pdf, "Paragraph", par)
    pdf = quote_pdf.build_pdf(QUOTE, COMPANY, {"name": "Cliente ficticio"}, COUNTRY, None, lang=lang)
    assert pdf.startswith(b"%PDF")
    return "\n".join(seen)


def test_espanol_por_defecto(monkeypatch):
    txt = _texts(monkeypatch, "es")
    for s in ("Cotización COT-0001", "Revisión R2", "Válida hasta", "Cliente: Cliente ficticio", "Subtotal", "Descuento",
              "Impuesto (19%)", "TOTAL", "Forma de pago", "Garantía", "Estructura: Melamina blanca 18", "Frentes: Roble 18"):
        assert s in txt, s


def test_ingles(monkeypatch):
    txt = _texts(monkeypatch, "en")
    for s in ("Quote COT-0001", "Revision R2", "Valid until", "Client: Cliente ficticio", "Discount", "Tax (19%)", "TOTAL",
              "Payment terms", "Warranty", "Carcass: Melamina blanca 18", "Fronts: Roble 18", "Document generated with ModelCut"):
        assert s in txt, s
    for s in ("Cotización", "Válida hasta", "Descuento", "Impuesto", "Estructura:", "Frentes:"):
        assert s not in txt, s
    # Textos del carpintero, nombres e importes, sin traducir ni cambiar.
    for s in ("50 % anticipo", "1 año", "Mueble bajo", "Taller ficticio", "$ 1.130.500", "600 × 870 × 560 mm"):
        assert s in txt, s


@pytest.mark.parametrize("lang", [None, "", "fr", 123, "EN"])
def test_idioma_desconocido_usa_espanol(lang):
    assert quote_pdf.labels(lang) is quote_pdf.LABELS["es"]
    assert quote_pdf.localize_detail(DETAIL, lang) == DETAIL


def test_detalle_traducido_sin_tocar_medidas_ni_materiales():
    assert quote_pdf.localize_detail(DETAIL, "en") == "600 × 870 × 560 mm · Carcass: Melamina blanca 18 · Fronts: Roble 18"
    assert quote_pdf.localize_detail("Otro formato", "en") == "Otro formato"
    assert quote_pdf.localize_detail(None, "en") is None


def test_mismas_etiquetas_en_todos_los_idiomas():
    keys = set(quote_pdf.LABELS["es"])
    assert all(set(v) == keys for v in quote_pdf.LABELS.values())


def _capture_routes(**kw):
    R, db = setup(**kw)
    calls = []

    def build(q, company, client, country, logo=None, lang="es"):
        calls.append(lang)
        return b"%PDF-stub"
    R.build_pdf = build
    return R, calls


def test_rutas_pasan_el_idioma():
    R, calls = _capture_routes(status="shared", token="tok")
    run(R.portal_pdf("tok", lang="en"))
    run(R.portal_pdf("tok"))
    run(R.portal_pdf("tok", lang="xx"))
    run(R.quote_pdf("q1", lang="en", user=USER))
    run(R.quote_pdf("q1", user=USER))
    assert calls == ["en", "es", "es", "en", "es"]


def test_textos_predeterminados_traducidos_y_propios_intactos(monkeypatch):
    """DEV-028b: medios de pago y nombres de plantilla de ModelCut se traducen; los escritos por el carpintero no."""
    q = {**QUOTE, "items": [{"description": "Mueble bajo con puertas", "detail": DETAIL}, {"description": "Mi mueble especial", "detail": ""}],
         "payment_methods": ["Transferencia", "Efectivo", "Bancolombia ahorros"]}
    seen = []
    real_par = quote_pdf.Paragraph
    monkeypatch.setattr(quote_pdf, "Paragraph", lambda text, *a, **k: (seen.append(text), real_par(text, *a, **k))[1])
    quote_pdf.build_pdf(q, COMPANY, None, COUNTRY, None, lang="en")
    txt = "\n".join(seen)
    assert "Base cabinet with doors" in txt and "Mi mueble especial" in txt
    assert "Bank transfer, Cash, Bancolombia ahorros" in txt
    seen.clear()
    quote_pdf.build_pdf(q, COMPANY, None, COUNTRY, None, lang="es")
    txt = "\n".join(seen)
    assert "Mueble bajo con puertas" in txt and "Transferencia, Efectivo, Bancolombia ahorros" in txt
