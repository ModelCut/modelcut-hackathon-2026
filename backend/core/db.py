import os
import uuid
import logging
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]

INDEXES = {
    "users": [IndexModel([("email", ASCENDING)], unique=True, name="email"), IndexModel([("id", ASCENDING)], unique=True, name="id")],
    "companies": [IndexModel([("id", ASCENDING)], unique=True, name="id")],
    "clients": [IndexModel([("company_id", ASCENDING), ("updated_at", DESCENDING)], name="co_upd")],
    "projects": [IndexModel([("company_id", ASCENDING), ("updated_at", DESCENDING)], name="co_upd")],
    "quotes": [IndexModel([("company_id", ASCENDING), ("project_id", ASCENDING)], name="co_proj"),
               IndexModel([("portal_token", ASCENDING)], name="portal_token")],
    "activities": [IndexModel([("company_id", ASCENDING), ("client_id", ASCENDING)], name="co_client")],
    "tasks": [IndexModel([("company_id", ASCENDING), ("due_at", ASCENDING)], name="co_due")],
    "materials": [IndexModel([("company_id", ASCENDING)], name="co")],
    "hardware": [IndexModel([("company_id", ASCENDING)], name="co")],
    "edgebands": [IndexModel([("company_id", ASCENDING)], name="co")],
    "templates": [IndexModel([("company_id", ASCENDING)], name="co")],
    "files": [IndexModel([("company_id", ASCENDING), ("id", ASCENDING)], name="co_id")],
    "ai_usage": [IndexModel([("company_id", ASCENDING), ("created_at", DESCENDING)], name="co_created")],
    "login_attempts": [IndexModel([("identifier", ASCENDING)], name="identifier")],
    "password_reset_tokens": [IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")],
    "email_tokens": [IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")],
    # DEV-029a: sesiones cerradas (logout). Se borran solas cuando ya no podrían usarse.
    "revoked_sessions": [IndexModel([("sid", ASCENDING)], unique=True, name="sid"), IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")],
    "audit_log": [IndexModel([("company_id", ASCENDING), ("created_at", DESCENDING)], name="co_created")],
    # DEV-028d: una orden de fabricación por cotización o por versión del diseño (fabricación directa). Índice parcial:
    # las órdenes anteriores no tienen `dedupe_key` y no se ven afectadas.
    "manufacturing_orders": [IndexModel([("dedupe_key", ASCENDING)], unique=True, name="dedupe_key",
                                        partialFilterExpression={"dedupe_key": {"$type": "string"}})],
}


async def ensure_indexes():
    for coll, models in INDEXES.items():
        for m in models:
            try:
                await db[coll].create_indexes([m])
            except Exception as exc:
                logging.getLogger(__name__).error("index %s.%s: %s", coll, m.document["name"], exc)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:16]}"


def clean(doc):
    if doc is None:
        return None
    doc.pop("_id", None)
    doc.pop("password_hash", None)
    doc.pop("token_version", None)  # DEV-029a: contador interno de revocación de sesiones
    return doc


async def audit(company_id: str, user_id: str, action: str, ref: str, detail: dict | None = None):
    await db.audit_log.insert_one({"id": new_id(), "company_id": company_id, "user_id": user_id,
                                   "action": action, "ref": ref, "detail": detail or {}, "created_at": now_iso()})
