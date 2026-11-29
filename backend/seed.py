"""Idempotent seed: countries, plans (provisional), global catalog, AI config, admin user."""
import os
from core.db import db, now_iso, new_id
from core.security import hash_password

COUNTRIES = [
    {"code": "CO", "name": "Colombia", "currency": "COP", "currency_symbol": "$", "decimals": 0, "tax_name": "IVA", "tax_pct": 19,
     "units": "mm", "phone_prefix": "+57", "locale": "es-CO", "payment_methods": ["Transferencia", "Efectivo", "Nequi", "Daviplata"],
     "contact_channels": ["whatsapp", "phone", "email"], "ai_enabled": True, "active": True},
    {"code": "VE", "name": "Venezuela", "currency": "USD", "currency_symbol": "US$", "decimals": 2, "tax_name": "IVA", "tax_pct": 16,
     "units": "mm", "phone_prefix": "+58", "locale": "es-VE", "payment_methods": ["Transferencia", "Pago móvil", "Efectivo (divisas)", "Zelle"],
     "contact_channels": ["whatsapp", "phone", "email"], "ai_enabled": True, "active": False, "notes": "Pendiente de validación de IA, moneda y pagos."},
]

PLANS = [
    {"id": "free", "name": "Gratuito", "price_usd": None, "provisional": True,
     "limits": {"projects": None, "clients": None, "quotes": None, "ai_calls_month": 30, "ai_proposals_month": 3, "image_generation": False,
                "view_3d": True, "advanced_optimization": True, "exports": ["pdf", "csv"], "crm": True, "team_users": 1, "storage_mb": 200, "branding": True, "suppliers": False}},
    {"id": "mid", "name": "Intermedio", "price_usd": None, "provisional": True,
     "limits": {"projects": None, "clients": None, "quotes": None, "ai_calls_month": 300, "ai_proposals_month": 20, "image_generation": False,
                "view_3d": True, "advanced_optimization": True, "exports": ["pdf", "csv"], "crm": True, "team_users": 2, "storage_mb": 2000, "branding": True, "suppliers": False}},
    {"id": "pro", "name": "Profesional", "price_usd": None, "provisional": True,
     "limits": {"projects": None, "clients": None, "quotes": None, "ai_calls_month": None, "ai_proposals_month": None, "image_generation": False,
                "view_3d": True, "advanced_optimization": True, "exports": ["pdf", "csv"], "crm": True, "team_users": 5, "storage_mb": 10000, "branding": True, "suppliers": True}},
]

# Generic catalog entries; prices intentionally 0 so each carpenter sets real supplier prices.
MATERIALS = [
    ("Melamina Blanco 18 mm", "melamina", 18, "#F4F4F2", False, "solidos"),
    ("Melamina Gris Grafito 18 mm", "melamina", 18, "#4A4A4A", False, "solidos"),
    ("Melamina Negro Mate 18 mm", "melamina", 18, "#1C1C1C", False, "mate"),
    ("Melamina Roble Claro 18 mm", "melamina", 18, "#C9A27A", True, "maderas_claras"),
    ("Melamina Nogal 18 mm", "melamina", 18, "#6B4A33", True, "maderas_oscuras"),
    ("Melamina Blanco 15 mm", "melamina", 15, "#F4F4F2", False, "solidos"),
    ("MDF Crudo 15 mm", "mdf", 15, "#B89B72", False, "especiales"),
    ("HDF Blanco 3 mm (fondos)", "hdf", 3, "#EDEDEA", False, "solidos"),
    ("Triplex 9 mm (fondos)", "triplex", 9, "#D7B98E", True, "texturas_naturales"),
]
EDGES = [("Canto PVC Blanco 0.45 mm", 0.45, 22, "#F4F4F2"), ("Canto PVC Blanco 2 mm", 2, 22, "#F4F4F2"),
         ("Canto PVC Roble Claro 1 mm", 1, 22, "#C9A27A"), ("Canto PVC Nogal 1 mm", 1, 22, "#6B4A33")]
HARDWARE = [("Bisagra cazoleta 35 mm recta", "hinge"), ("Corredera telescópica 450 mm (par)", "slide"),
            ("Manija barra 128 mm", "handle"), ("Pata niveladora plástica", "leg"), ("Sistema push", "push")]


async def seed():
    for c in COUNTRIES:
        await db.countries.update_one({"code": c["code"]}, {"$setOnInsert": c}, upsert=True)
    for p in PLANS:
        await db.plans.update_one({"id": p["id"]}, {"$setOnInsert": p}, upsert=True)
    if not await db.materials.find_one({"company_id": None}):
        for name, kind, th, color, grain, cat in MATERIALS:
            await db.materials.insert_one({"id": new_id("mat_"), "company_id": None, "name": name, "kind": kind, "thickness": th,
                                           "board_length": 2440, "board_width": 1830, "price_per_board": 0, "color": color,
                                           "has_grain": grain, "category": cat, "brand": "", "supplier": "", "country": None, "created_at": now_iso()})
        for name, th, w, color in EDGES:
            await db.edgebands.insert_one({"id": new_id("edg_"), "company_id": None, "name": name, "thickness": th, "width": w,
                                           "color": color, "price_per_m": 0, "supplier": "", "created_at": now_iso()})
        for name, typ in HARDWARE:
            await db.hardware.insert_one({"id": new_id("hw_"), "company_id": None, "name": name, "type": typ, "manufacturer": "",
                                          "reference": "", "price": 0, "specs": {}, "supplier": "", "notes": "", "created_at": now_iso()})
    for code in ("CO", "VE"):
        await db.ai_config.update_one({"country": code}, {"$setOnInsert": {"country": code, "tasks": {}, "fallbacks": {}, "updated_at": now_iso()}}, upsert=True)
    email = os.environ["ADMIN_EMAIL"].lower()
    if not await db.users.find_one({"email": email}):
        cid = new_id("co_")
        comp = default_company(cid, "ModelCut", "CO")
        await apply_default_prefs(comp)
        await db.companies.insert_one(comp)
        await db.users.insert_one({"id": new_id("usr_"), "email": email, "password_hash": hash_password(os.environ["ADMIN_PASSWORD"]),
                                   "name": "Administrador ModelCut", "role": "admin", "company_id": cid, "email_verified": True,
                                   "auth_providers": ["password"], "onboarded": True, "created_at": now_iso()})


    async for comp in db.companies.find({"prefs.default_materials": {}}):
        await apply_default_prefs(comp)
        await db.companies.update_one({"id": comp["id"]}, {"$set": {"prefs": comp["prefs"]}})


async def apply_default_prefs(company: dict):
    async def find(coll, name):
        d = await db[coll].find_one({"company_id": None, "name": name}, {"_id": 0, "id": 1})
        return d["id"] if d else None
    company["prefs"]["default_materials"] = {
        "carcass": await find("materials", "Melamina Blanco 18 mm"), "front": await find("materials", "Melamina Blanco 18 mm"),
        "back": await find("materials", "HDF Blanco 3 mm (fondos)"), "drawer": await find("materials", "Melamina Blanco 15 mm"),
        "edge": await find("edgebands", "Canto PVC Blanco 0.45 mm"), "edge_front": await find("edgebands", "Canto PVC Blanco 2 mm")}
    company["prefs"]["default_hardware"] = {"hinge": await find("hardware", "Bisagra cazoleta 35 mm recta"),
                                            "slide": await find("hardware", "Corredera telescópica 450 mm (par)"),
                                            "handle": await find("hardware", "Manija barra 128 mm")}


def default_company(cid: str, name: str, country: str) -> dict:
    c = next((x for x in COUNTRIES if x["code"] == country), COUNTRIES[0])
    return {"id": cid, "name": name, "legal_name": "", "logo_file_id": None, "phone": "", "whatsapp": "", "email": "", "address": "",
            "city": "Medellín" if country == "CO" else "", "country": c["code"], "currency": c["currency"], "language": "es", "units": "mm",
            "plan_id": "free", "experience": "intermedio", "furniture_types": [], "fabrication_mode": "", "suppliers_text": "",
            "pipeline_stages": ["Cliente potencial", "Visita programada", "Medición realizada", "Diseño en preparación", "Cotización enviada",
                                "En negociación", "Cotización aprobada", "Anticipo recibido", "Fabricación", "Instalación", "Entrega", "Seguimiento posventa"],
            "commercial": {"margin_mode": "markup_on_cost", "margin_pct": 35, "tax_pct": c["tax_pct"], "discount_pct": 0, "labor_per_module": 0,
                           "cutting_per_board": 0, "installation_cost": 0, "transport_cost": 0, "assembly_cost": 0, "validity_days": 15,
                           "deposit_pct": 50, "payment_terms": "", "warranty": "", "conditions": "", "payment_methods": c["payment_methods"]},
            "prefs": {"default_materials": {}, "default_hardware": {}, "rules": {}, "plinth_height": 100,
                      "ai": {"level": "moderada", "proposals": 3, "detail": "normal", "priority": "funcionalidad"},
                      "home_shortcuts": []},
            "created_at": now_iso()}
