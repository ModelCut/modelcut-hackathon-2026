"""ModelCut platform administration (role=admin only)."""
from fastapi import APIRouter, Depends, HTTPException
from core.db import db, now_iso, new_id, clean, audit
from core.security import require_admin, ROLES

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats")
async def stats(user=Depends(require_admin)):
    month = now_iso()[:7]
    out = {k: await db[k].count_documents({}) for k in ("users", "companies", "clients", "projects", "quotes")}
    pipe = [{"$match": {"month": month}}, {"$group": {"_id": {"task": "$task", "country": "$country", "plan": "$plan_id", "model": "$model"},
                                                       "calls": {"$sum": 1}, "ok": {"$sum": {"$cond": ["$ok", 1, 0]}}, "in_chars": {"$sum": "$in_chars"},
                                                       "out_chars": {"$sum": "$out_chars"}, "images": {"$sum": "$images"}}}]
    out["ai_usage_month"] = [{**r["_id"], **{k: v for k, v in r.items() if k != "_id"}} for r in await db.ai_usage.aggregate(pipe).to_list(200)]
    out["ai_errors"] = [clean(e) for e in await db.ai_usage.find({"ok": False}).sort("created_at", -1).to_list(20)]
    out["month"] = month
    return out


@router.get("/users")
async def users(user=Depends(require_admin)):
    us = [clean(u) for u in await db.users.find({}).to_list(2000)]
    comps = {c["id"]: c for c in await db.companies.find({}, {"_id": 0, "id": 1, "name": 1, "plan_id": 1, "country": 1}).to_list(2000)}
    for u in us:
        u["company"] = comps.get(u.get("company_id"))
    return us


@router.put("/users/{uid}")
async def update_user(uid: str, body: dict, user=Depends(require_admin)):
    upd = {}
    if "role" in body:
        if body["role"] not in ROLES:
            raise HTTPException(400, "Rol no válido")
        upd["role"] = body["role"]
    if "disabled" in body:
        upd["disabled"] = bool(body["disabled"])
    if uid == user["id"] and (upd.get("role", "admin") != "admin" or upd.get("disabled")):
        raise HTTPException(400, "No puedes quitarte el rol de administrador")
    target = await db.users.find_one({"id": uid})
    if not target:
        raise HTTPException(404, "Usuario no encontrado")
    change = {"$set": upd}
    # DEV-029a: cambiar el rol o desactivar la cuenta cierra sus sesiones abiertas (access y refresh ya emitidos).
    if ("role" in upd and upd["role"] != target.get("role")) or upd.get("disabled"):
        change["$inc"] = {"token_version": 1}
    await db.users.update_one({"id": uid}, change)
    await audit(user["company_id"], user["id"], "admin.user_updated", uid, upd)
    return {"ok": True}


@router.put("/companies/{cid}")
async def update_company(cid: str, body: dict, user=Depends(require_admin)):
    if "plan_id" in body and not await db.plans.find_one({"id": body["plan_id"]}):
        raise HTTPException(400, "Plan no válido")
    await db.companies.update_one({"id": cid}, {"$set": {k: body[k] for k in ("plan_id",) if k in body}})
    await audit(user["company_id"], user["id"], "admin.company_plan", cid, body)
    return {"ok": True}


@router.get("/plans")
async def plans(user=Depends(require_admin)):
    return [clean(p) for p in await db.plans.find({}).to_list(50)]


@router.put("/plans/{pid}")
async def update_plan(pid: str, body: dict, user=Depends(require_admin)):
    await db.plans.update_one({"id": pid}, {"$set": {k: body[k] for k in ("name", "limits", "price_usd", "provisional") if k in body}})
    await audit(user["company_id"], user["id"], "admin.plan_updated", pid, body)
    return clean(await db.plans.find_one({"id": pid}))


@router.put("/countries/{code}")
async def update_country(code: str, body: dict, user=Depends(require_admin)):
    body.pop("_id", None)
    body.pop("code", None)
    await db.countries.update_one({"code": code}, {"$set": body})
    return clean(await db.countries.find_one({"code": code}))


@router.get("/ai-config")
async def ai_config(user=Depends(require_admin)):
    return [clean(c) for c in await db.ai_config.find({}).to_list(50)]


@router.put("/ai-config/{country}")
async def update_ai_config(country: str, body: dict, user=Depends(require_admin)):
    await db.ai_config.update_one({"country": country}, {"$set": {"tasks": body.get("tasks", {}), "fallbacks": body.get("fallbacks", {}), "updated_at": now_iso()}}, upsert=True)
    await audit(user["company_id"], user["id"], "admin.ai_config", country, body)
    return clean(await db.ai_config.find_one({"country": country}))


@router.post("/catalog/{kind}")
async def global_catalog(kind: str, body: dict, user=Depends(require_admin)):
    if kind not in ("materials", "edgebands", "hardware"):
        raise HTTPException(404, "Catálogo no encontrado")
    body.pop("_id", None)
    doc = {**body, "id": new_id(kind[:3] + "_"), "company_id": None, "created_at": now_iso()}
    await db[kind].insert_one(doc)
    return clean(doc)
