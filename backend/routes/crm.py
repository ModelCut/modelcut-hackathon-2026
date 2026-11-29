"""CRM: clients, activities (communications log), tasks/reminders, payments."""
import re
from fastapi import APIRouter, Depends, HTTPException
from core.db import db, now_iso, new_id, clean
from core.security import require_member

router = APIRouter(prefix="/api", tags=["crm"])
CLIENT_FIELDS = ("name", "phone", "whatsapp", "email", "address", "city", "notes", "photos", "stage", "tags")


@router.get("/clients")
async def list_clients(q: str = "", stage: str = "", user=Depends(require_member)):
    f = {"company_id": user["company_id"]}
    if q:
        rq = re.escape(q)
        f["$or"] = [{"name": {"$regex": rq, "$options": "i"}}, {"phone": {"$regex": rq}}, {"email": {"$regex": rq, "$options": "i"}}]
    if stage:
        f["stage"] = stage
    return [clean(c) for c in await db.clients.find(f).sort("updated_at", -1).to_list(1000)]


@router.post("/clients")
async def create_client(body: dict, user=Depends(require_member)):
    if not (body.get("name") or "").strip():
        raise HTTPException(400, "El nombre es obligatorio")
    doc = {k: body.get(k) for k in CLIENT_FIELDS}
    company = await db.companies.find_one({"id": user["company_id"]})
    doc.update({"id": new_id("cli_"), "company_id": user["company_id"], "stage": doc.get("stage") or company["pipeline_stages"][0],
                "photos": doc.get("photos") or [], "created_at": now_iso(), "updated_at": now_iso()})
    await db.clients.insert_one(doc)
    await log_activity(user, doc["id"], "created", "Cliente creado")
    return clean(doc)


async def _get(user, cid):
    c = await db.clients.find_one({"id": cid, "company_id": user["company_id"]})
    if not c:
        raise HTTPException(404, "Cliente no encontrado")
    return c


@router.get("/clients/{cid}")
async def get_client(cid: str, user=Depends(require_member)):
    c = clean(await _get(user, cid))
    f = {"company_id": user["company_id"], "client_id": cid}
    c["projects"] = [clean(p) for p in await db.projects.find(f, {"_id": 0, "id": 1, "name": 1, "status": 1, "updated_at": 1}).to_list(200)]
    c["quotes"] = [clean(q) for q in await db.quotes.find(f, {"_id": 0, "id": 1, "number": 1, "revision": 1, "status": 1, "totals": 1, "created_at": 1}).to_list(200)]
    c["activities"] = [clean(a) for a in await db.activities.find(f).sort("created_at", -1).to_list(200)]
    c["tasks"] = [clean(t) for t in await db.tasks.find(f).sort("due_at", 1).to_list(200)]
    c["payments"] = [clean(p) for p in await db.payments.find(f).sort("date", -1).to_list(200)]
    return c


@router.put("/clients/{cid}")
async def update_client(cid: str, body: dict, user=Depends(require_member)):
    old = await _get(user, cid)
    upd = {k: body[k] for k in CLIENT_FIELDS if k in body}
    upd["updated_at"] = now_iso()
    await db.clients.update_one({"id": cid}, {"$set": upd})
    if "stage" in upd and upd["stage"] != old.get("stage"):
        await log_activity(user, cid, "stage", f"Etapa: {old.get('stage')} → {upd['stage']}")
    return clean(await db.clients.find_one({"id": cid}))


@router.delete("/clients/{cid}")
async def delete_client(cid: str, user=Depends(require_member)):
    await _get(user, cid)
    if await db.projects.count_documents({"client_id": cid, "company_id": user["company_id"]}):
        raise HTTPException(400, "El cliente tiene proyectos. Archívalos o reasígnalos antes de eliminar.")
    await db.clients.delete_one({"id": cid})
    return {"ok": True}


async def log_activity(user, client_id, kind, text, ref=None):
    await db.activities.insert_one({"id": new_id("act_"), "company_id": user["company_id"], "client_id": client_id, "user_id": user.get("id"),
                                    "kind": kind, "text": text, "ref": ref, "created_at": now_iso()})


@router.post("/clients/{cid}/activities")
async def add_activity(cid: str, body: dict, user=Depends(require_member)):
    await _get(user, cid)
    await log_activity(user, cid, body.get("kind", "note"), body.get("text", ""))
    return {"ok": True}


@router.get("/tasks")
async def list_tasks(done: bool = False, user=Depends(require_member)):
    return [clean(t) for t in await db.tasks.find({"company_id": user["company_id"], "done": done}).sort("due_at", 1).to_list(500)]


@router.post("/tasks")
async def create_task(body: dict, user=Depends(require_member)):
    if body.get("client_id"):
        await _get(user, body["client_id"])
    doc = {"id": new_id("tsk_"), "company_id": user["company_id"], "client_id": body.get("client_id"), "project_id": body.get("project_id"),
           "title": body.get("title", "Tarea"), "kind": body.get("kind", "reminder"), "due_at": body.get("due_at"), "done": False, "created_at": now_iso()}
    await db.tasks.insert_one(doc)
    return clean(doc)


@router.put("/tasks/{tid}")
async def update_task(tid: str, body: dict, user=Depends(require_member)):
    upd = {k: body[k] for k in ("title", "due_at", "done", "kind") if k in body}
    r = await db.tasks.update_one({"id": tid, "company_id": user["company_id"]}, {"$set": upd})
    if not r.matched_count:
        raise HTTPException(404, "No encontrada")
    return {"ok": True}


@router.post("/clients/{cid}/payments")
async def add_payment(cid: str, body: dict, user=Depends(require_member)):
    await _get(user, cid)
    doc = {"id": new_id("pay_"), "company_id": user["company_id"], "client_id": cid, "quote_id": body.get("quote_id"),
           "amount": float(body.get("amount") or 0), "kind": body.get("kind", "anticipo"), "method": body.get("method", ""),
           "date": body.get("date") or now_iso()[:10], "notes": body.get("notes", ""), "created_at": now_iso()}
    await db.payments.insert_one(doc)
    await log_activity(user, cid, "payment", f"Pago registrado: {doc['amount']:,.0f} ({doc['kind']})".replace(",", "."))
    return clean(doc)
