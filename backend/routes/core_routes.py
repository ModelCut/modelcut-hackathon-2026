"""Profile/company, countries, catalog (materials, edgebands, hardware, templates), files, account data."""
import base64
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import Response
from core.db import db, now_iso, new_id, clean, audit
from core.security import get_current_user, require_member
from core.files import IMAGE_TYPES, MAX_UPLOAD_BYTES, safe_filename, serve_headers, sniff, storage_limit_bytes, storage_used
from engine.parametric import TEMPLATES
from engine.rule_values import clean_rules

router = APIRouter(prefix="/api", tags=["core"])
CATALOGS = {"materials": "mat_", "edgebands": "edg_", "hardware": "hw_", "templates": "tpl_"}
COMPANY_FIELDS = {"name", "legal_name", "logo_file_id", "phone", "whatsapp", "email", "address", "city", "country", "currency", "language",
                  "units", "experience", "furniture_types", "fabrication_mode", "suppliers_text", "pipeline_stages", "commercial", "prefs", "tax_id"}


async def get_company(user) -> dict:
    return clean(await db.companies.find_one({"id": user["company_id"]}))


@router.get("/countries")
async def countries():
    return [clean(c) for c in await db.countries.find({}).to_list(50)]


@router.put("/company")
async def update_company(body: dict, user=Depends(require_member)):
    upd = {k: v for k, v in body.items() if k in COMPANY_FIELDS}
    # Paso 1.6: reglas constructivas de la empresa. null = sin ajuste (se hereda del perfil); un valor inválido se
    # rechaza sin guardar nada, porque afectaría al cálculo de todos los proyectos de la empresa.
    if isinstance(upd.get("prefs"), dict) and "rules" in upd["prefs"]:
        rules, errors = clean_rules(upd["prefs"]["rules"])
        if errors:
            raise HTTPException(400, "Configuración de la empresa: " + " ".join(errors[:5]))
        upd["prefs"] = {**upd["prefs"], "rules": rules}
    if upd.get("logo_file_id"):  # DEV-029b: el logo debe ser una imagen de la propia empresa
        lf = await db.files.find_one({"id": upd["logo_file_id"], "company_id": user["company_id"]}) if isinstance(upd["logo_file_id"], str) else None
        if not lf or sniff(base64.b64decode(lf["data"])) not in IMAGE_TYPES:
            raise HTTPException(400, "El logotipo debe ser una imagen PNG, JPG, WebP o GIF.")
    if "country" in upd:
        c = await db.countries.find_one({"code": upd["country"]})
        if not c:
            raise HTTPException(400, "País no soportado")
    upd["updated_at"] = now_iso()
    await db.companies.update_one({"id": user["company_id"]}, {"$set": upd})
    return await get_company(user)


@router.put("/me")
async def update_me(body: dict, user=Depends(get_current_user)):
    upd = {k: v for k, v in body.items() if k in ("name", "onboarded", "phone")}
    await db.users.update_one({"id": user["id"]}, {"$set": upd})
    return clean(await db.users.find_one({"id": user["id"]}))


@router.get("/catalog/{kind}")
async def list_catalog(kind: str, user=Depends(require_member)):
    if kind not in CATALOGS:
        raise HTTPException(404, "Catálogo no encontrado")
    items = await db[kind].find({"company_id": {"$in": [None, user["company_id"]]}, "deleted": {"$ne": True}, "hidden_for": {"$ne": user["company_id"]}}).to_list(2000)
    out = [clean(i) for i in items]
    if kind == "templates":
        out = [{"id": k, "builtin": True, "name": v["label"], "category": v["category"], "module": {"template": k, "params": v["defaults"]}} for k, v in TEMPLATES.items()] + out
    return out


@router.post("/catalog/{kind}")
async def create_catalog(kind: str, body: dict, user=Depends(require_member)):
    if kind not in CATALOGS:
        raise HTTPException(404, "Catálogo no encontrado")
    body.pop("_id", None)
    doc = {**body, "id": new_id(CATALOGS[kind]), "company_id": user["company_id"], "created_at": now_iso()}
    await db[kind].insert_one(doc)
    return clean(doc)


@router.put("/catalog/{kind}/{item_id}")
async def update_catalog(kind: str, item_id: str, body: dict, user=Depends(require_member)):
    if kind not in CATALOGS:
        raise HTTPException(404, "Catálogo no encontrado")
    item = await db[kind].find_one({"id": item_id})
    if not item:
        raise HTTPException(404, "No encontrado")
    for k in ("_id", "id", "company_id"):
        body.pop(k, None)
    if item["company_id"] is None:  # global item: create a company-owned override copy
        body = {**clean(item), **body, "id": new_id(CATALOGS[kind]), "company_id": user["company_id"], "overrides": item_id}
        await db[kind].insert_one(body)
        await db[kind].update_one({"id": item_id}, {"$addToSet": {"hidden_for": user["company_id"]}})
        await _remap(user["company_id"], item_id, body["id"])
        return clean(body)
    if item["company_id"] != user["company_id"]:
        raise HTTPException(404, "No encontrado")
    await db[kind].update_one({"id": item_id}, {"$set": body})
    return clean(await db[kind].find_one({"id": item_id}))


async def _remap(cid, old, new):
    comp = await db.companies.find_one({"id": cid})
    prefs = comp.get("prefs", {})
    for sec in ("default_materials", "default_hardware"):
        for k, v in (prefs.get(sec) or {}).items():
            if v == old:
                prefs[sec][k] = new
    await db.companies.update_one({"id": cid}, {"$set": {"prefs": prefs}})
    async for p in db.projects.find({"company_id": cid}):
        changed = False
        for sp in p.get("spaces", []):
            for m in sp.get("modules", []):
                for sec in ("materials", "hardware"):
                    for k, v in (m.get(sec) or {}).items():
                        if v == old:
                            m[sec][k] = new
                            changed = True
        if changed:
            await db.projects.update_one({"id": p["id"]}, {"$set": {"spaces": p["spaces"]}})


@router.delete("/catalog/{kind}/{item_id}")
async def delete_catalog(kind: str, item_id: str, user=Depends(require_member)):
    r = await db[kind].update_one({"id": item_id, "company_id": user["company_id"]}, {"$set": {"deleted": True}})
    if not r.matched_count:
        raise HTTPException(404, "No encontrado")
    return {"ok": True}


@router.post("/files")
async def upload_file(file: UploadFile = File(...), user=Depends(require_member)):
    # DEV-029b (R1): se lee como máximo 4 MB + 1 byte y el tipo se decide por los bytes (core/files.py), no por el navegador.
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Archivo demasiado grande (máx. 4 MB)")
    mime = sniff(data)
    if mime is None:
        raise HTTPException(400, "Formato no permitido. Sube una imagen PNG, JPG, WebP o GIF, o un PDF.")
    # R2: cuota de almacenamiento del plan por empresa.
    company = await db.companies.find_one({"id": user["company_id"]}, {"_id": 0, "plan_id": 1})
    limit = await storage_limit_bytes(db, company)
    if limit is not None and await storage_used(db, user["company_id"]) + len(data) > limit:
        raise HTTPException(413, "Alcanzaste el espacio de almacenamiento de tu plan. Elimina archivos que no uses o cambia de plan.")
    fid = new_id("file_")
    name = safe_filename(file.filename, mime)
    await db.files.insert_one({"id": fid, "company_id": user["company_id"], "name": name, "mime": mime,
                               "data": base64.b64encode(data).decode(), "size": len(data), "created_at": now_iso()})
    return {"id": fid, "name": name, "mime": mime}


@router.get("/files/{fid}")
async def get_file(fid: str, user=Depends(require_member)):
    f = await db.files.find_one({"id": fid, "company_id": user["company_id"]})
    if not f:
        raise HTTPException(404, "No encontrado")
    data = base64.b64decode(f["data"])
    media_type, headers = serve_headers(data, f.get("name"))  # el tipo guardado no se usa: se deduce de los bytes
    return Response(data, media_type=media_type, headers=headers)


@router.get("/account/export")
async def export_account(user=Depends(require_member)):
    cid = user["company_id"]
    out = {"company": await get_company(user)}
    for coll in ("clients", "projects", "quotes", "activities", "tasks", "materials", "hardware", "edgebands", "templates"):
        out[coll] = [clean(d) for d in await db[coll].find({"company_id": cid}, {"data": 0}).to_list(10000)]
    return out


@router.delete("/account")
async def delete_account(user=Depends(require_member)):
    if user["role"] == "admin":
        raise HTTPException(400, "La cuenta administradora no puede eliminarse desde aquí")
    cid = user["company_id"]
    await audit(cid, user["id"], "account.deleted", user["id"])
    for coll in ("clients", "projects", "quotes", "activities", "tasks", "materials", "hardware", "edgebands", "templates", "files",
                 "payments", "manufacturing_orders", "project_versions", "notifications", "ai_usage"):
        await db[coll].delete_many({"company_id": cid})
    uids = [u["id"] for u in await db.users.find({"company_id": cid}, {"id": 1}).to_list(100)]
    await db.email_tokens.delete_many({"user_id": {"$in": uids}})
    await db.password_reset_tokens.delete_many({"user_id": {"$in": uids}})
    await db.login_attempts.delete_many({"identifier": {"$in": [f"login:{user['email']}"]}})  # formato anterior a DEV-029b
    await db.login_attempts.delete_many({"email": user["email"]})
    await db.counters.delete_many({"id": f"quote:{cid}"})
    for coll in ("materials", "hardware", "edgebands"):
        await db[coll].update_many({"hidden_for": cid}, {"$pull": {"hidden_for": cid}})
    await db.companies.delete_one({"id": cid})
    await db.users.delete_many({"company_id": cid})
    return {"ok": True}
