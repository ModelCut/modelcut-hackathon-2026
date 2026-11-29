"""Quotes with immutable revisions + private client portal."""
import base64
import secrets
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from core.db import db, now_iso, new_id, clean, audit
from core.security import require_member
from routes.projects import _get as get_project, compute_for
from routes.crm import log_activity
from pdf.quote_pdf import build_pdf
from engine.quote_checks import check_quote, commercial_gate, portal_gate
from engine.share_geometry import share_boxes

router = APIRouter(prefix="/api", tags=["quotes"])
EDIT_FIELDS = ("title", "intro", "items", "visibility", "validity_days", "payment_terms", "warranty", "conditions", "included", "excluded",
               "delivery_estimate", "deposit_pct", "payment_methods")
ACTION_TEXT = {"approve": "aprobó", "reject": "rechazó", "changes": "solicitó cambios en", "comment": "comentó"}
STATUS_LABEL = {"draft": "Borrador", "shared": "Compartida", "sent": "Enviada", "viewed": "Visualizada", "approved": "Aprobada",
                "rejected": "Rechazada", "changes_requested": "Cambios solicitados", "superseded": "Reemplazada"}


def _geometry(compute):
    """Geometría guardada en la cotización (visor y 2D del cliente). Desde la fase previa a los concursos incluye
    qué cajas son puertas o cajones y el recorrido de cada cajón (`drawers`, `share_v`), sin datos de taller.
    Las cotizaciones anteriores no los tienen: el portal oculta esas funciones."""
    out = []
    for m in compute["modules"]:
        boxes, drawers = share_boxes(m)
        out.append({"id": m["id"], "space_id": m["space_id"], "name": m["name"], "x": m["x"], "z": m.get("z", 0), "rotation": m.get("rotation", 0),
                    "elevation": m["elevation"], "outer": m["outer"], "wall": m.get("wall", "A"), "visible": m["visible"],
                    "visual_only": m.get("visual_only"), "materials": m["materials"], "boxes": boxes, "drawers": drawers, "share_v": 2})
    return out


async def _snapshot(project, company, user):
    c = await compute_for(project, company)
    mats = {m["id"]: m for m in await db.materials.find({"company_id": {"$in": [None, company["id"]]}}, {"_id": 0}).to_list(2000)}
    items = []
    for m in c["modules"]:
        mm = m["materials"]
        o = m["outer"]
        items.append({"module_id": m["id"], "space_id": m["space_id"], "description": m["name"],
                      "detail": f"{o['width']:.0f} × {o['height']:.0f} × {o['depth']:.0f} mm · Estructura: {(mats.get(mm.get('carcass')) or {}).get('name','—')} · Frentes: {(mats.get(mm.get('front')) or {}).get('name','—')}"})
    geo = _geometry(c)
    for g in geo:
        col = lambda k: (mats.get(g["materials"].get(k)) or {}).get("color")
        g["colors"] = {"carcass": col("carcass") or "#EDE7DF", "front": col("front") or col("carcass") or "#F4F4F2", "back": col("back") or "#E5E1DA",
                       "drawer": col("drawer") or "#EDE7DF", "plinth": col("carcass") or "#D6D3D1"}
        g.pop("materials", None)
    return c, {"spaces": deepcopy(project["spaces"]), "geometry": geo, "pricing": c["pricing"], "warnings": c["warnings"],
               "materials_used": sorted({(mats.get(cut["material_id"]) or {}).get("name", "") for cut in c["cutting"]}),
               "fabricable": c["fabricable"], "fabrication": c.get("fabrication")}, items


def _totals(pr):
    return {k: pr[k] for k in ("sale_subtotal", "discount", "tax_pct", "tax", "total")}


async def _next_number(cid):
    r = await db.counters.find_one_and_update({"id": f"quote:{cid}"}, {"$inc": {"n": 1}}, upsert=True, return_document=True)
    return f"COT-{r['n']:04d}"


# DEV-028d: la cotización puede hacerse antes o después de la orden de fabricación. Un paso comercial posterior no
# devuelve a «cotización» un proyecto que ya está en fabricación o después.
PRODUCTION_STATUSES = ("fabricacion", "instalacion", "finalizado", "archivado")


async def _set_project_status(pid, status):
    cur = await db.projects.find_one({"id": pid}, {"_id": 0, "status": 1})
    if (cur or {}).get("status") in PRODUCTION_STATUSES:
        return
    await db.projects.update_one({"id": pid}, {"$set": {"status": status}})


async def _getq(user, qid):
    q = await db.quotes.find_one({"id": qid, "company_id": user["company_id"]})
    if not q:
        raise HTTPException(404, "Cotización no encontrada")
    return clean(q)


@router.post("/projects/{pid}/quotes")
async def create_quote(pid: str, user=Depends(require_member)):
    p = await get_project(user, pid)
    company = await db.companies.find_one({"id": user["company_id"]})
    if not any(s.get("modules") for s in p["spaces"]):
        raise HTTPException(400, "Agrega al menos un mueble antes de cotizar.")
    c, snap, items = await _snapshot(p, company, user)
    com = {**company.get("commercial", {}), **(p.get("commercial") or {})}
    q = {"id": new_id("quo_"), "company_id": user["company_id"], "project_id": pid, "client_id": p.get("client_id"),
         "number": await _next_number(user["company_id"]), "revision": 1, "status": "draft", "title": p["name"], "intro": p.get("description", ""),
         "items": items, "snapshot": snap, "totals": _totals(c["pricing"]), "project_version": p.get("version"),
         "visibility": {"images": True, "drawing_2d": True, "model_3d": True, "materials": True, "item_detail": True},
         "validity_days": com.get("validity_days", 15), "payment_terms": com.get("payment_terms", ""), "warranty": com.get("warranty", ""),
         "conditions": com.get("conditions", ""), "deposit_pct": com.get("deposit_pct"), "payment_methods": com.get("payment_methods", []),
         "included": "", "excluded": "", "delivery_estimate": "", "portal_token": None, "history": [{"at": now_iso(), "event": "created"}],
         "created_at": now_iso(), "updated_at": now_iso()}
    await db.quotes.insert_one(q)
    await _set_project_status(pid, "cotizacion_preparacion")
    if p.get("client_id"):
        await log_activity(user, p["client_id"], "quote", f"Cotización {q['number']} creada", q["id"])
    return clean(q)


@router.get("/quotes")
async def list_quotes(project_id: str = "", user=Depends(require_member)):
    f = {"company_id": user["company_id"]}
    if project_id:
        f["project_id"] = project_id
    return [clean(q) for q in await db.quotes.find(f, {"snapshot": 0}).sort([("number", -1), ("revision", -1)]).to_list(500)]


@router.get("/quotes/{qid}")
async def get_quote(qid: str, user=Depends(require_member)):
    return await _getq(user, qid)


@router.put("/quotes/{qid}")
async def update_quote(qid: str, body: dict, user=Depends(require_member)):
    q = await _getq(user, qid)
    if q["status"] != "draft":
        raise HTTPException(409, "Esta cotización ya fue compartida. Crea una nueva revisión para modificarla.")
    upd = {k: body[k] for k in EDIT_FIELDS if k in body}
    upd["updated_at"] = now_iso()
    await db.quotes.update_one({"id": qid}, {"$set": upd})
    return await _getq(user, qid)


@router.post("/quotes/{qid}/refresh")
async def refresh_quote(qid: str, user=Depends(require_member)):
    q = await _getq(user, qid)
    if q["status"] != "draft":
        raise HTTPException(409, "Solo se actualizan borradores. Crea una nueva revisión.")
    p = await get_project(user, q["project_id"])
    company = await db.companies.find_one({"id": user["company_id"]})
    c, snap, items = await _snapshot(p, company, user)
    # DEV-028d: el diseño cambió, así que una confirmación anterior de «no apto para fabricar» deja de valer.
    await db.quotes.update_one({"id": qid}, {"$set": {"snapshot": snap, "items": items, "totals": _totals(c["pricing"]), "project_version": p.get("version"),
                                                      "fabrication_ack": None, "updated_at": now_iso()}})
    return await _getq(user, qid)


@router.post("/quotes/{qid}/revise")
async def revise(qid: str, user=Depends(require_member)):
    q = await _getq(user, qid)
    if q["status"] == "draft":
        raise HTTPException(400, "Es un borrador: puedes editarlo directamente.")
    last = await db.quotes.find_one({"company_id": user["company_id"], "number": q["number"]}, sort=[("revision", -1)])
    p = await get_project(user, q["project_id"])
    company = await db.companies.find_one({"id": user["company_id"]})
    c, snap, items = await _snapshot(p, company, user)
    nq = {**{k: q[k] for k in q if k not in ("id", "status", "portal_token", "history", "response", "viewed_at", "price_confirmation",
                                                                 "fabrication_ack")},
          "id": new_id("quo_"), "revision": last["revision"] + 1, "status": "draft", "snapshot": snap, "items": items, "totals": _totals(c["pricing"]),
          "previous_id": q["id"], "requires_reapproval": q["status"] == "approved", "portal_token": None,
          "history": [{"at": now_iso(), "event": "revision_created", "from": q["revision"]}], "created_at": now_iso(), "updated_at": now_iso()}
    await db.quotes.insert_one(nq)
    if q["status"] not in ("approved", "rejected"):
        await db.quotes.update_one({"id": q["id"]}, {"$set": {"status": "superseded"}})
    await db.quotes.update_one({"id": q["id"]}, {"$set": {"portal_token": None}, "$push": {"history": {"at": now_iso(), "event": "link_revoked_by_revision"}}})
    return clean(nq)


def _require_commercial_ok(q, action):
    """Fase 8C: precios negativos bloquean; precios incompletos exigen una confirmación vigente."""
    detail = commercial_gate(q, action)
    if detail:
        raise HTTPException(409, detail)


def _fabrication_of(q):
    """Aptitud para fabricar guardada en la instantánea de la revisión (DEV-028d). Cotizaciones anteriores: None.
    Sin los motivos que ya no impiden fabricar (medidas sin confirmar, en revisiones guardadas antes del cambio)."""
    from fabrication import effective
    return effective((q.get("snapshot") or {}).get("fabrication"))


def _require_fabrication_ack(q):
    """DEV-028d: compartir una revisión cuyo diseño no está listo para fabricar exige una confirmación explícita
    (como los precios incompletos). No bloquea: una cotización preliminar es válida; la orden de fabricación sigue
    exigiendo un diseño apto."""
    fab = _fabrication_of(q)
    if fab and not fab.get("ok") and not q.get("fabrication_ack"):
        raise HTTPException(409, {"code": "fabrication_confirmation_required",
                                  "msg": "El diseño de esta revisión no está listo para fabricar. Confirma que quieres compartirla igualmente.",
                                  "issues": fab.get("issues") or []})


@router.post("/quotes/{qid}/fabrication-confirm")
async def fabrication_confirm(qid: str, body: dict, user=Depends(require_member)):
    """Confirmación explícita de compartir una revisión no apta para fabricar. Vale para la instantánea actual."""
    q = await _getq(user, qid)
    fab = _fabrication_of(q)
    if not fab or fab.get("ok"):
        return await _getq(user, qid)
    if body.get("acknowledged") is not True:
        raise HTTPException(400, "Debes aceptar expresamente que el diseño no está listo para fabricar.")
    ack = {"at": now_iso(), "user_id": user.get("id"), "issues": [i.get("code") for i in fab.get("issues") or []]}
    await db.quotes.update_one({"id": qid}, {"$set": {"fabrication_ack": ack},
                                             "$push": {"history": {"at": now_iso(), "event": "fabrication_warning_confirmed"}}})
    return await _getq(user, qid)


APPROVAL_CHANNELS = ("whatsapp", "telefono", "correo", "presencial", "otro")
# Revisiones sin respuesta. Un borrador también: al aprobarlo queda formalizado y congelado (deja de ser «draft», así que
# PUT y «Actualizar desde el diseño» devuelven 409), sin necesidad de compartirlo antes.
APPROVABLE = ("draft", "shared", "sent", "viewed", "changes_requested")


@router.post("/quotes/{qid}/approve-manual")
async def approve_manual(qid: str, body: dict, user=Depends(require_member)):
    """DEV-028d: el carpintero registra la aprobación que el cliente le dio fuera del portal (WhatsApp, teléfono,
    correo, en persona u otro medio). Se distingue de la aprobación del portal (`source: "carpenter"`) y guarda canal,
    nombre de quien aprobó, fecha, revisión, usuario responsable y nota. Sin IP ni navegador (no los hay)."""
    q = await _getq(user, qid)
    if q["status"] not in APPROVABLE:
        raise HTTPException(409, "Esta cotización ya tiene una respuesta registrada.")
    channel = body.get("channel")
    if channel not in APPROVAL_CHANNELS:
        raise HTTPException(400, "Canal no válido")
    name = str(body.get("name") or "").strip()[:120]
    if not name:
        raise HTTPException(400, "Escribe el nombre de la persona que aprobó la cotización.")
    if body.get("acknowledged") is not True:
        raise HTTPException(400, "Debes confirmar expresamente que el cliente aprobó esta revisión.")
    _require_commercial_ok(q, "registrar la aprobación")
    evidence = {"action": "approve", "source": "carpenter", "channel": channel, "name": name,
                "comment": str(body.get("note") or "")[:2000], "at": now_iso(), "revision": q["revision"],
                "user_id": user.get("id"), "user_name": user.get("name")}
    # Solo si el estado no cambió desde que se leyó: evita dos aprobaciones (o una aprobación y una respuesta del portal).
    upd = {"status": "approved", "response": evidence}
    if q["status"] == "draft":
        upd["formalized_at"] = evidence["at"]  # el borrador queda congelado: esta revisión ya no se edita
        evidence["formalized"] = True
    r = await db.quotes.update_one({"id": qid, "company_id": user["company_id"], "status": q["status"]},
                                   {"$set": upd,
                                    "$push": {"history": {"at": now_iso(), "event": "approved_manual", "channel": channel, "evidence": evidence}}})
    if getattr(r, "matched_count", 1) == 0:
        raise HTTPException(409, "La cotización cambió mientras registrabas la aprobación. Recarga e inténtalo de nuevo.")
    await _set_project_status(q["project_id"], "cotizacion_aprobada")
    if q.get("client_id"):
        await log_activity(user, q["client_id"], "communication",
                           f"Cotización {q['number']} R{q['revision']} aprobada por el cliente vía {channel} (registrada por el carpintero)", qid)
    await audit(user["company_id"], user["id"], "quote.approved_manual", qid, {"channel": channel, "revision": q["revision"]})
    return await _getq(user, qid)


@router.get("/quotes/{qid}/price-check")
async def price_check(qid: str, user=Depends(require_member)):
    return check_quote(await _getq(user, qid))


@router.post("/quotes/{qid}/price-confirm")
async def price_confirm(qid: str, body: dict, user=Depends(require_member)):
    """Confirmación explícita de una cotización con precios incompletos. Vale para su contenido actual."""
    q = await _getq(user, qid)
    c = check_quote(q)
    if c["blocking"]:
        raise HTTPException(409, {"code": "price_blocked", "msg": "Hay precios negativos: no se puede confirmar. Corrígelos primero.", **c})
    if body.get("acknowledged") is not True:
        raise HTTPException(400, "Debes aceptar expresamente que la cotización puede estar incompleta.")
    if body.get("fingerprint") != c["fingerprint"]:
        raise HTTPException(409, {"code": "price_changed", "msg": "Los precios cambiaron desde que los revisaste. Revísalos de nuevo.", **c})
    if c["incomplete"]:
        conf = {"fingerprint": c["fingerprint"], "at": now_iso(), "user_id": user.get("id"), "concepts": [i["key"] for i in c["incomplete"]]}
        await db.quotes.update_one({"id": qid}, {"$set": {"price_confirmation": conf},
                                                 "$push": {"history": {"at": now_iso(), "event": "price_incomplete_confirmed",
                                                                       "concepts": conf["concepts"]}}})
    return check_quote(await _getq(user, qid))


@router.post("/quotes/{qid}/share")
async def share(qid: str, user=Depends(require_member)):
    q = await _getq(user, qid)
    if q["status"] == "superseded":
        raise HTTPException(400, "Esta revisión fue reemplazada.")
    _require_commercial_ok(q, "compartir la cotización")
    _require_fabrication_ack(q)
    token = q.get("portal_token") or secrets.token_urlsafe(24)
    upd = {"portal_token": token}
    if q["status"] == "draft":
        upd["status"] = "shared"
        upd["shared_at"] = now_iso()
        await _set_project_status(q["project_id"], "cotizacion_enviada")
    await db.quotes.update_one({"id": qid}, {"$set": upd, "$push": {"history": {"at": now_iso(), "event": "link_created"}}})
    return await _getq(user, qid)


@router.post("/quotes/{qid}/mark-sent")
async def mark_sent(qid: str, body: dict, user=Depends(require_member)):
    q = await _getq(user, qid)
    _require_commercial_ok(q, "marcar la cotización como enviada")
    _require_fabrication_ack(q)
    channel = body.get("channel", "whatsapp")
    upd = {"sent_at": now_iso(), "sent_channel": channel}
    if q["status"] in ("draft", "shared"):
        upd["status"] = "sent"
    await db.quotes.update_one({"id": qid}, {"$set": upd, "$push": {"history": {"at": now_iso(), "event": "sent_confirmed", "channel": channel}}})
    if q.get("client_id"):
        await log_activity(user, q["client_id"], "communication", f"Cotización {q['number']} R{q['revision']} enviada por {channel} (confirmado por el carpintero)", qid)
    return await _getq(user, qid)


@router.post("/quotes/{qid}/revoke")
async def revoke(qid: str, user=Depends(require_member)):
    await _getq(user, qid)
    await db.quotes.update_one({"id": qid}, {"$set": {"portal_token": None}, "$push": {"history": {"at": now_iso(), "event": "link_revoked"}}})
    return await _getq(user, qid)


PDF_LANGS = ("es", "en")  # DEV-028: idiomas del PDF; cualquier otro valor usa el español


async def _pdf_response(q, public, lang="es"):
    company = clean(await db.companies.find_one({"id": q["company_id"]}))
    client = clean(await db.clients.find_one({"id": q.get("client_id"), "company_id": q["company_id"]})) if q.get("client_id") else None  # R3
    country = clean(await db.countries.find_one({"code": company["country"]}))
    logo = None
    if company.get("logo_file_id"):
        f = await db.files.find_one({"id": company["logo_file_id"], "company_id": company["id"]})
        from core.files import IMAGE_TYPES, sniff  # DEV-029b: solo una imagen permitida llega al PDF
        logo = f["data"] if f and sniff(base64.b64decode(f["data"])) in IMAGE_TYPES else None
    pdf = build_pdf(q, company, client, country, logo, lang=lang if lang in PDF_LANGS else "es")
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{q["number"]}-R{q["revision"]}.pdf"'})


@router.get("/quotes/{qid}/pdf")
async def quote_pdf(qid: str, lang: str = "es", user=Depends(require_member)):
    q = await _getq(user, qid)
    _require_commercial_ok(q, "exportar el PDF")
    _require_fabrication_ack(q)
    return await _pdf_response(q, False, lang)


# ---------- Public portal (no auth; token-scoped; never exposes internal costs) ----------
async def _by_token(token):
    q = await db.quotes.find_one({"portal_token": token})
    if not q or not token:
        raise HTTPException(404, "Enlace no válido o revocado")
    q = clean(q)
    # Fase 8C: una cotización con precios negativos (compartida antes de esta validación) no llega al cliente:
    # ni vista, ni PDF, ni aprobación. No se exponen los detalles internos.
    if portal_gate(q):
        raise HTTPException(409, "Esta cotización no está disponible en este momento. Contacta con quien te la envió.")
    return q


def _public_countertop(ct):
    """Encimera en el portal: solo lo que dibuja el visor (tipo y modo). Nunca su precio por metro ni su largo cotizado."""
    if not isinstance(ct, dict):
        return None
    return {k: ct.get(k) for k in ("type", "mode")}


def _public_response(r):
    """Respuesta registrada del cliente, sin la IP ni el navegador (evidencia interna del carpintero)."""
    if not isinstance(r, dict):
        return r
    out = {k: r.get(k) for k in ("action", "name", "comment", "at", "revision")}
    if r.get("source") == "carpenter":
        # DEV-028d: aprobación registrada por el carpintero. Su nota, el canal y el usuario son internos.
        out.update({"comment": "", "source": "carpenter"})
    return out


def public_view(q, company, client, country):
    vis = q.get("visibility", {})
    exp = (datetime.fromisoformat(q.get("shared_at") or q["created_at"]) + timedelta(days=int(q.get("validity_days") or 15))).date().isoformat()
    return {"number": q["number"], "revision": q["revision"], "status": q["status"], "title": q["title"], "intro": q.get("intro"),
            "items": [{"description": i["description"], "detail": i["detail"] if vis.get("item_detail") else ""} for i in q["items"]],
            "totals": q["totals"], "valid_until": exp, "payment_terms": q.get("payment_terms"), "warranty": q.get("warranty"),
            "conditions": q.get("conditions"), "included": q.get("included"), "excluded": q.get("excluded"), "deposit_pct": q.get("deposit_pct"),
            "payment_methods": q.get("payment_methods"), "delivery_estimate": q.get("delivery_estimate"),
            "materials_used": q["snapshot"].get("materials_used") if vis.get("materials") else [],
            "geometry": q["snapshot"]["geometry"] if (vis.get("model_3d") or vis.get("drawing_2d")) else [],
            "spaces": [{"id": s["id"], "name": s["name"], "width": s.get("width"), "height": s.get("height"),
                        "countertop": _public_countertop(s.get("countertop")), "obstacles": s.get("obstacles", [])} for s in q["snapshot"]["spaces"]],
            "visibility": vis, "response": _public_response(q.get("response")),
            "company": {k: company.get(k) for k in ("name", "phone", "whatsapp", "email", "city", "address")}, "has_logo": bool(company.get("logo_file_id")),
            "client_name": (client or {}).get("name"), "currency": country["currency"], "decimals": country.get("decimals", 0), "locale": country.get("locale")}


async def _is_owner(request: Request, company_id: str) -> bool:
    from core.security import authenticate
    tok = request.cookies.get("access_token")
    if not tok:
        return False
    try:
        user, _ = await authenticate(tok, "access")  # DEV-029a: también comprueba sesión revocada o usuario desactivado
    except Exception:
        return False
    return user.get("company_id") == company_id


@router.get("/portal/{token}")
async def portal(token: str, request: Request):
    q = await _by_token(token)
    if q["status"] in ("shared", "sent") and not await _is_owner(request, q["company_id"]):
        await db.quotes.update_one({"id": q["id"]}, {"$set": {"status": "viewed", "viewed_at": now_iso()}, "$push": {"history": {"at": now_iso(), "event": "viewed"}}})
        q["status"] = "viewed"
    company = clean(await db.companies.find_one({"id": q["company_id"]}))
    client = clean(await db.clients.find_one({"id": q.get("client_id"), "company_id": q["company_id"]})) if q.get("client_id") else None  # R3
    country = clean(await db.countries.find_one({"code": company["country"]}))
    return public_view(q, company, client, country)


@router.get("/portal/{token}/logo")
async def portal_logo(token: str):
    import base64
    q = await _by_token(token)
    company = await db.companies.find_one({"id": q["company_id"]})
    f = company.get("logo_file_id") and await db.files.find_one({"id": company["logo_file_id"], "company_id": company["id"]})
    if not f:
        raise HTTPException(404, "Sin logo")
    # DEV-029b (R1): enlace público. Solo una imagen permitida por sus bytes, nunca el tipo guardado (un SVG no se sirve).
    from core.files import IMAGE_TYPES, serve_headers
    data = base64.b64decode(f["data"])
    media_type, headers = serve_headers(data, "logo")
    if media_type not in IMAGE_TYPES:
        raise HTTPException(404, "Sin logo")
    return Response(data, media_type=media_type, headers=headers)


@router.get("/portal/{token}/pdf")
async def portal_pdf(token: str, lang: str = "es"):
    return await _pdf_response(await _by_token(token), True, lang)


@router.post("/portal/{token}/respond")
async def portal_respond(token: str, body: dict, request: Request):
    q = await _by_token(token)
    action = body.get("action")
    if action not in ("approve", "reject", "changes", "comment"):
        raise HTTPException(400, "Acción no válida")
    if q["status"] in ("approved", "rejected", "superseded") and action != "comment":
        raise HTTPException(409, "Esta cotización ya tiene una respuesta registrada.")
    name = str(body.get("name") or "").strip()[:120]  # DEV-029b: enlace público; longitud acotada (el comentario ya lo está)
    if action == "approve" and not name:
        raise HTTPException(400, "Escribe tu nombre para registrar la aprobación.")
    evidence = {"action": action, "name": name, "comment": str(body.get("comment") or "")[:2000], "at": now_iso(), "revision": q["revision"],
                "ip": request.client.host if request.client else None, "user_agent": request.headers.get("user-agent", "")[:200]}
    status = {"approve": "approved", "reject": "rejected", "changes": "changes_requested"}.get(action, q["status"])
    upd = {"status": status}
    if action != "comment":
        upd["response"] = evidence
    await db.quotes.update_one({"id": q["id"]}, {"$set": upd, "$push": {"history": {"at": now_iso(), "event": f"client_{action}", "evidence": evidence}}})
    pstatus = {"approved": "cotizacion_aprobada", "changes_requested": "modificaciones"}.get(status)
    if pstatus:
        await _set_project_status(q["project_id"], pstatus)
    if q.get("client_id"):
        await log_activity({"company_id": q["company_id"], "id": None}, q["client_id"], "portal",
                           f"El cliente {ACTION_TEXT[action]} la cotización {q['number']} R{q['revision']}" + (f": {evidence['comment']}" if evidence["comment"] else ""), q["id"])
    await db.notifications.insert_one({"id": new_id("ntf_"), "company_id": q["company_id"], "text": f"{q['number']} R{q['revision']}: {STATUS_LABEL.get(status, 'comentario')}",
                                       "ref": q["id"], "read": False, "created_at": now_iso()})
    return {"ok": True, "status": status}


@router.get("/notifications")
async def notifications(user=Depends(require_member)):
    return [clean(n) for n in await db.notifications.find({"company_id": user["company_id"]}).sort("created_at", -1).to_list(50)]


@router.post("/notifications/read")
async def notifications_read(user=Depends(require_member)):
    await db.notifications.update_many({"company_id": user["company_id"]}, {"$set": {"read": True}})
    return {"ok": True}
