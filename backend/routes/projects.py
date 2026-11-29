"""Projects (spaces -> modules), compute, versions, duplicate, templates, manufacturing orders, exports."""
import csv
import re
import io
from copy import deepcopy
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pymongo.errors import DuplicateKeyError
from core.db import db, now_iso, new_id, clean, audit
from core.security import require_member
from doc_i18n import doc_lang, part_name, system_text
from fabrication import design_fingerprint, drop_justified_price_warnings, fabrication_check, not_fabricable_message, order_fingerprint
from engine.project_calc import compute_project
from engine.parametric import default_module
from engine.calc_profiles import NEW_PROJECT_PROFILE
from engine.rule_values import clean_dims, clean_rules

router = APIRouter(prefix="/api", tags=["projects"])
STATUSES = ["borrador", "diseno", "cotizacion_preparacion", "cotizacion_enviada", "cotizacion_aprobada", "modificaciones",
            "fabricacion", "instalacion", "finalizado", "archivado"]
EDITABLE = ("name", "client_id", "status", "category", "description", "spaces", "pricing", "commercial", "cut_settings", "ai_mode", "last_step", "needs")


async def load_catalog(cid):
    f = {"company_id": {"$in": [None, cid]}}
    mats = {m["id"]: clean(m) for m in await db.materials.find(f).to_list(2000)}
    edges = {m["id"]: clean(m) for m in await db.edgebands.find(f).to_list(2000)}
    hw = {m["id"]: clean(m) for m in await db.hardware.find(f).to_list(2000)}
    return mats, edges, hw


def clean_module_rules(spaces):
    """Limpia y valida los módulos antes de guardar o previsualizar (modifica `spaces`).

    Paso 1.6, reglas: null = sin ajuste (se quita y se hereda de la empresa o del perfil).
    Fase 2, punto 1, medidas obligatorias (ancho, alto, fondo): null, vacío, no numérico, 0 o negativo son errores.
    Cualquier error se rechaza con 400 y no se guarda nada, para que un valor inválido no impida después calcular o
    abrir el proyecto. No se inventa ni se corrige ninguna medida.
    """
    errors = []
    for sp in spaces if isinstance(spaces, list) else []:
        for m in (sp.get("modules") or []) if isinstance(sp, dict) else []:
            if not isinstance(m, dict):
                continue
            name = m.get("name") or "Módulo"
            if "params" in m:
                m["params"], errs = clean_dims(m["params"])
                errors += [f"{name}: {e}" for e in errs]
            if "rules" in m:
                m["rules"], errs = clean_rules(m["rules"])
                errors += [f"{name}: {e}" for e in errs]
    if errors:
        raise HTTPException(400, " ".join(errors[:5]))


async def compute_for(project, company):
    mats, edges, hw = await load_catalog(company["id"])
    c = compute_project(project, mats, edges, hw, company.get("prefs", {}), company.get("commercial", {}))
    # DEV-028d: sin avisos de precio de lo que el cliente suministra (o no aplica) y con los motivos concretos por los
    # que el diseño no puede fabricarse. Solo se lee el resultado del motor; el motor no cambia.
    drop_justified_price_warnings(c, mats)
    c["fabrication"] = fabrication_check(project.get("spaces"), c)
    # Huella técnica (piezas y ajustes de corte): identifica el diseño de fabricación sin depender de la versión.
    c["fabrication"]["design_fingerprint"] = design_fingerprint(c["parts"], project.get("cut_settings"))
    return c


async def _get(user, pid):
    p = await db.projects.find_one({"id": pid, "company_id": user["company_id"]})
    if not p:
        raise HTTPException(404, "Proyecto no encontrado")
    return clean(p)


SPACE_TYPES = {"cocina", "habitacion", "bano", "sala", "estudio", "comercial", "otro"}
CATEGORY_TO_SPACE = {"cocinas": "cocina", "closets": "habitacion", "vestidores": "habitacion", "banos": "bano", "bibliotecas": "sala",
                     "entretenimiento": "sala", "escritorios": "estudio", "comerciales": "comercial", "almacenamiento": "otro",
                     "personalizado": "otro"}


def space_type_for(value) -> str:
    """Tipo de espacio en singular a partir de un tipo o de una categoría de proyecto en plural ("cocinas" -> "cocina")."""
    k = str(value or "").strip().lower()
    return k if k in SPACE_TYPES else CATEGORY_TO_SPACE.get(k, "otro")


def new_space(name="Espacio 1", kind="cocina"):
    return {"id": new_id("spc_"), "name": name, "type": kind, "width": None, "height": None, "depth": None, "measurements_confirmed": False,
            "notes": "", "obstacles": [], "photos": [], "irregularities": [], "countertop": {"type": "laminado", "mode": "excluded"}, "modules": []}


@router.get("/projects")
async def list_projects(q: str = "", status: str = "", category: str = "", client_id: str = "", user=Depends(require_member)):
    f = {"company_id": user["company_id"]}
    if q:
        f["name"] = {"$regex": re.escape(q), "$options": "i"}
    f["status"] = status or {"$ne": "archivado"}
    if category:
        f["category"] = category
    if client_id:
        f["client_id"] = client_id
    items = await db.projects.find(f, {"_id": 0, "spaces.modules.parts": 0}).sort("updated_at", -1).to_list(500)
    cids = {p.get("client_id") for p in items if p.get("client_id")}
    names = {c["id"]: c["name"] for c in await db.clients.find({"id": {"$in": list(cids)}, "company_id": user["company_id"]}, {"_id": 0, "id": 1, "name": 1}).to_list(500)}
    for p in items:
        p["client_name"] = names.get(p.get("client_id"))
        p["modules_count"] = sum(len(s.get("modules", [])) for s in p.get("spaces", []))
    return items


@router.post("/projects")
async def create_project(body: dict, user=Depends(require_member)):
    if body.get("client_id"):
        if not await db.clients.find_one({"id": body["client_id"], "company_id": user["company_id"]}):
            raise HTTPException(400, "Cliente no válido")
    clean_module_rules(body.get("spaces"))
    sp = new_space(body.get("space_name") or "Espacio 1", space_type_for(body.get("category") or "cocina"))
    doc = {"id": new_id("prj_"), "company_id": user["company_id"], "client_id": body.get("client_id"), "name": body.get("name") or "Proyecto sin nombre",
           "kind": body.get("kind", "quote"), "category": body.get("category", "cocinas"), "description": body.get("description", ""),
           "status": "borrador", "spaces": body.get("spaces") or [sp], "pricing": {}, "commercial": {}, "cut_settings": {}, "ai_mode": body.get("ai_mode", "on"),
           "last_step": body.get("last_step", "space"), "version": 1, "created_by": user["id"], "created_at": now_iso(), "updated_at": now_iso(),
           # Perfil de cálculo (paso 1.1): solo los proyectos nuevos lo reciben. Los existentes no lo tienen y siguen con
           # el cálculo original. No está en EDITABLE: un PUT no lo cambia. Duplicar conserva el del proyecto original.
           "calc_profile": NEW_PROJECT_PROFILE}
    await db.projects.insert_one(doc)
    return clean(doc)


@router.get("/projects/{pid}")
async def get_project(pid: str, user=Depends(require_member)):
    p = await _get(user, pid)
    company = await db.companies.find_one({"id": user["company_id"]})
    return {"project": p, "compute": await compute_for(p, company)}


@router.post("/projects/{pid}/preview")
async def preview_project(pid: str, body: dict, user=Depends(require_member)):
    p = await _get(user, pid)
    upd = {k: body[k] for k in EDITABLE if k in body}
    clean_module_rules(upd.get("spaces"))
    company = await db.companies.find_one({"id": user["company_id"]})
    return await compute_for({**p, **upd}, company)


@router.put("/projects/{pid}")
async def update_project(pid: str, body: dict, user=Depends(require_member)):
    p = await _get(user, pid)
    upd = {k: body[k] for k in EDITABLE if k in body}
    if "status" in upd and upd["status"] not in STATUSES:
        raise HTTPException(400, "Estado no válido")
    # DEV-029b (R3): el cliente asignado debe ser de la misma empresa (igual que al crear el proyecto).
    if upd.get("client_id") is not None:
        if not isinstance(upd["client_id"], str) or not await db.clients.find_one({"id": upd["client_id"], "company_id": user["company_id"]}):
            raise HTTPException(400, "Cliente no válido")
    if body.get("base_version") and body["base_version"] < p.get("version", 1) and not body.get("force"):
        raise HTTPException(409, "El proyecto cambió en otro dispositivo. Recarga para ver la última versión.")
    clean_module_rules(upd.get("spaces"))  # antes de guardar: null = sin ajuste; valor inválido = 400 sin guardar
    for sp in upd.get("spaces", []):
        sp.setdefault("id", new_id("spc_"))
        for m in sp.get("modules", []):
            m.setdefault("id", new_id("mod_"))
            m.pop("parts", None)
    upd["version"] = p.get("version", 1) + 1
    upd["updated_at"] = now_iso()
    await db.project_versions.insert_one({"id": new_id("ver_"), "project_id": pid, "company_id": user["company_id"], "version": p.get("version", 1),
                                          "snapshot": {k: p.get(k) for k in EDITABLE}, "created_at": now_iso(), "user_id": user["id"]})
    old = await db.project_versions.find({"project_id": pid}, {"_id": 0, "id": 1}).sort("created_at", -1).skip(50).to_list(500)
    if old:
        await db.project_versions.delete_many({"id": {"$in": [o["id"] for o in old]}})
    await db.projects.update_one({"id": pid}, {"$set": upd})
    np = await _get(user, pid)
    company = await db.companies.find_one({"id": user["company_id"]})
    return {"project": np, "compute": await compute_for(np, company)}


@router.get("/projects/{pid}/versions")
async def versions(pid: str, user=Depends(require_member)):
    await _get(user, pid)
    return await db.project_versions.find({"project_id": pid}, {"_id": 0, "snapshot": 0}).sort("created_at", -1).to_list(50)


@router.post("/projects/{pid}/versions/{vid}/restore")
async def restore_version(pid: str, vid: str, user=Depends(require_member)):
    p = await _get(user, pid)
    v = await db.project_versions.find_one({"id": vid, "project_id": pid})
    if not v:
        raise HTTPException(404, "Versión no encontrada")
    return await update_project(pid, {**v["snapshot"], "base_version": p.get("version")}, user)


@router.post("/projects/{pid}/duplicate")
async def duplicate(pid: str, user=Depends(require_member)):
    p = await _get(user, pid)
    d = deepcopy(p)
    d.update({"id": new_id("prj_"), "name": f"{p['name']} (copia)", "status": "borrador", "version": 1, "created_at": now_iso(), "updated_at": now_iso()})
    for sp in d.get("spaces", []):
        sp["id"] = new_id("spc_")
        for m in sp.get("modules", []):
            m["id"] = new_id("mod_")
    await db.projects.insert_one(d)
    return clean(d)


NEW_DRAWER_POSITION = {"closet": "bottom"}


@router.post("/modules/default")
async def module_default(body: dict, user=Depends(require_member)):
    tpl = body.get("template", "base")
    custom = await db.templates.find_one({"id": tpl, "company_id": user["company_id"]})
    if custom:
        m = deepcopy(custom["module"])
        m["name"] = custom["name"]
    else:
        m = default_module(tpl)
        company = await db.companies.find_one({"id": user["company_id"]})
        ph = company.get("prefs", {}).get("plinth_height")
        if ph is not None and m["params"].get("plinth"):
            m["params"]["plinth"] = ph
        # Gavetas a altura accesible (autorizado 2026-11-26): los clósets NUEVOS llevan los cajones abajo. Se guarda en
        # el módulo; las plantillas del motor no cambian, así que los módulos existentes y la foto golden siguen igual.
        # Los muebles bajos de cocina conservan los cajones arriba (sin el parámetro).
        if tpl in NEW_DRAWER_POSITION:
            m["params"]["drawer_position"] = NEW_DRAWER_POSITION[tpl]
    m["id"] = new_id("mod_")
    m["x"] = body.get("x", 0)
    return m


@router.post("/projects/{pid}/save-template")
async def save_template(pid: str, body: dict, user=Depends(require_member)):
    p = await _get(user, pid)
    doc = {"id": new_id("tpl_"), "company_id": user["company_id"], "name": body.get("name") or "Mi plantilla", "category": p.get("category")}
    if body.get("module_id"):
        mod = next((m for s in p["spaces"] for m in s["modules"] if m["id"] == body["module_id"]), None)
        if not mod:
            raise HTTPException(404, "Módulo no encontrado")
        doc.update({"type": "module", "module": {k: mod.get(k) for k in ("template", "params", "rules", "materials", "hardware")}})
    else:
        sp = next((s for s in p["spaces"] if s["id"] == body.get("space_id")), p["spaces"][0])
        doc.update({"type": "set", "space": sp})
    doc["created_at"] = now_iso()
    await db.templates.insert_one(doc)
    return clean(doc)


@router.get("/projects/{pid}/export/parts.csv")
async def export_parts(pid: str, lang: str = "es", user=Depends(require_member)):
    p = await _get(user, pid)
    company = await db.companies.find_one({"id": user["company_id"]})
    c = await compute_for(p, company)
    mats, edges, _ = await load_catalog(user["company_id"])
    return StreamingResponse(iter(["\ufeff" + parts_csv(c["parts"], mats, edges, lang)]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{CSV_TEXT[doc_lang(lang)]["file"]}-{pid}.csv"'})


# DEV-028d: CSV en el idioma del carpintero (`?lang=`; español por defecto). Solo cambian los encabezados, la veta y
# los textos predeterminados (nombres de pieza del motor, plantillas y catálogo genérico); medidas, cantos e
# identificadores son los mismos. Las columnas y su orden no cambian.
CSV_TEXT = {
    "es": {"file": "despiece", "head": ["Módulo", "Pieza", "Cant.", "Largo final", "Ancho final", "Largo corte", "Ancho corte", "Espesor", "Material",
                                        "Veta", "Canto L1", "Canto L2", "Canto A1", "Canto A2", "Canto", "ID"],
           "grain": {"length": "Largo", "width": "Ancho", "none": "Sin veta"}},
    "en": {"file": "cut-list", "head": ["Module", "Part", "Qty", "Final length", "Final width", "Cut length", "Cut width", "Thickness", "Material",
                                        "Grain", "Edge L1", "Edge L2", "Edge W1", "Edge W2", "Edge banding", "ID"],
           "grain": {"length": "Length", "width": "Width", "none": "No grain"}},
}


FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(value):
    """DEV-029b (R6): el CSV lo abre el centro de corte en Excel. Un texto que empieza por = + - @ (o tabulador/retorno) se
    ejecutaría como fórmula: se antepone un apóstrofo. Los números (medidas, cantidades) no se tocan."""
    if isinstance(value, str) and value.startswith(FORMULA_START):
        return "'" + value
    return value


def parts_csv(parts, mats, edges, lang="es") -> str:
    lg = doc_lang(lang)
    T = CSV_TEXT[lg]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(T["head"])
    for pt in parts:
        e = pt["edges"]
        w.writerow([csv_cell(v) for v in (
            system_text(pt["module_name"], lg), part_name(pt["name"], lg), pt["qty"], pt["length"], pt["width"], pt["cut_length"], pt["cut_width"],
            pt["thickness"], system_text((mats.get(pt["material_id"]) or {}).get("name", ""), lg), T["grain"].get(pt["grain"], T["grain"]["none"]),
            e["L1"], e["L2"], e["W1"], e["W2"], system_text((edges.get(pt.get("edgeband_id")) or {}).get("name", ""), lg), pt["id"])])
    return buf.getvalue()


MO_QUOTE_DUP_MSG = "Ya existe una orden de fabricación para esta cotización."
MO_DIRECT_DUP_MSG = "Ya existe una orden de fabricación para este mismo diseño. Cambia el diseño para fabricar una versión nueva."


@router.post("/projects/{pid}/manufacturing")
async def create_mo(pid: str, body: dict, user=Depends(require_member)):
    """Orden de fabricación. DEV-028d: dos recorridos con las mismas validaciones técnicas (fabrication.py).

    - Cotización aprobada (`quote_id`, como antes): origen "quote"; diseño de la instantánea de esa revisión.
    - Fabricación directa (`source: "direct"`), sin aprobación comercial (no se crea ninguna cotización ni aprobación):
      sin `quote_id`, el diseño guardado del proyecto (versión actual); con `quote_id` de una revisión no aprobada, el
      diseño de ESA revisión (nunca se sustituye por una versión posterior), y la orden solo la referencia.
    La orden guarda una copia inmutable del diseño y de su despiece, el origen, la versión del diseño y quién la creó.
    Un mismo diseño (proyecto + versión) no genera dos órdenes, venga de una cotización o directo.
    """
    p = await _get(user, pid)
    cid = user["company_id"]
    source = "direct" if body.get("source") == "direct" else "quote"
    q = None
    if body.get("quote_id") or source == "quote":
        q = await db.quotes.find_one({"id": body.get("quote_id"), "company_id": cid, "project_id": pid})
        if source == "quote" and (not q or q["status"] != "approved"):
            raise HTTPException(400, "Se necesita una cotización aprobada para crear la orden de fabricación.")
        if not q:
            raise HTTPException(404, "Cotización no encontrada")
        if q["status"] == "superseded":
            raise HTTPException(400, "Esta revisión fue reemplazada.")
        spaces, version = q["snapshot"]["spaces"], q.get("project_version")
    else:
        spaces, version = p.get("spaces", []), p.get("version")
    if not any(s.get("modules") for s in spaces):
        raise HTTPException(400, "Agrega al menos un mueble antes de fabricar.")
    design = {"spaces": deepcopy(spaces), "cut_settings": deepcopy(p.get("cut_settings"))}
    if q and await db.manufacturing_orders.find_one({"company_id": cid, "quote_id": q["id"]}):
        raise HTTPException(409, MO_QUOTE_DUP_MSG)
    company = await db.companies.find_one({"id": cid})
    c = await compute_for({**p, **design}, company)
    # Protección contra duplicados por CONTENIDO técnico (piezas y ajustes de corte), en los dos recorridos. La versión
    # no sirve: sube con cualquier guardado (precios, nombre, etapa visitada). Un cambio técnico real sí permite otra orden.
    fp = c["fabrication"]["design_fingerprint"]
    dedupe = f"{cid}:design:{pid}:{fp}"
    existing = await db.manufacturing_orders.find({"company_id": cid, "project_id": pid}).to_list(500)
    if any(order_fingerprint(m) == fp for m in existing):
        raise HTTPException(409, MO_DIRECT_DUP_MSG)
    # Alcance del MVP (2026-11-23): el centro de corte requiere milímetros enteros. Con errores del motor o medidas
    # decimales no se crea la orden; no se corrige nada automáticamente. Las medidas sin confirmar ya no bloquean.
    if not c["fabrication"]["ok"]:
        raise HTTPException(400, not_fabricable_message(c["fabrication"]))
    mats, edges, _ = await load_catalog(cid)
    stages = ["Compra de materiales", "Corte", "Canteado", "Mecanizado", "Armado", "Control de calidad", "Transporte", "Instalación", "Entrega"]
    approved = source == "quote"
    mo = {"id": new_id("mo_"), "company_id": cid, "project_id": pid, "source": source,
          "quote_id": q["id"] if approved else None, "quote_number": q["number"] if approved else None, "revision": q["revision"] if approved else None,
          # Fabricación directa desde una revisión no aprobada: referencia al diseño usado, sin aprobación comercial.
          "design_quote": {"id": q["id"], "number": q["number"], "revision": q["revision"]} if q and not approved else None,
          "project_version": version, "calc_profile": p.get("calc_profile"), "dedupe_key": dedupe, "design_fingerprint": fp,
          "design": design, "parts": deepcopy(c["parts"]), "names": _catalog_names(c["parts"], mats, edges),
          "parts_count": c["stats"]["parts"], "boards": c["stats"]["boards"], "planned_cost": c["pricing"]["internal_cost"],
          "stages": [{"name": s, "done": False} for s in stages], "status": "open",
          "created_by": user.get("id"), "created_at": now_iso()}
    try:
        await db.manufacturing_orders.insert_one(mo)
    except DuplicateKeyError:  # dos solicitudes simultáneas: el índice único deja pasar solo una
        raise HTTPException(409, MO_DIRECT_DUP_MSG)
    await db.projects.update_one({"id": pid}, {"$set": {"status": "fabricacion"}})
    await audit(cid, user["id"], "mo.created", mo["id"], {"source": source, "quote": q["id"] if q else None, "project_version": version})
    out = clean(mo)
    out.pop("parts", None)
    return out


def _catalog_names(parts, mats, edges):
    """Nombres del catálogo usados por el despiece, guardados con la orden (no cambian si después se edita el catálogo)."""
    return {"materials": {p["material_id"]: {"name": (mats.get(p["material_id"]) or {}).get("name", "")} for p in parts if p.get("material_id")},
            "edgebands": {p["edgeband_id"]: {"name": (edges.get(p["edgeband_id"]) or {}).get("name", "")} for p in parts if p.get("edgeband_id")}}


async def _get_mo(user, mid):
    mo = await db.manufacturing_orders.find_one({"id": mid, "company_id": user["company_id"]})
    if not mo:
        raise HTTPException(404, "No encontrada")
    return clean(mo)


async def _mo_parts(user, mo):
    """Despiece de la orden: el guardado al crearla; las órdenes anteriores a DEV-028d se recalculan a partir de su
    copia del diseño (el catálogo actual puede haber cambiado: se indica con parts_source = "recomputed")."""
    if mo.get("parts") is not None:
        return mo["parts"], mo.get("names") or {"materials": {}, "edgebands": {}}, "stored"
    p = await _get(user, mo["project_id"])
    company = await db.companies.find_one({"id": user["company_id"]})
    c = await compute_for({**p, **(mo.get("design") or {})}, company)
    mats, edges, _ = await load_catalog(user["company_id"])
    return c["parts"], _catalog_names(c["parts"], mats, edges), "recomputed"


@router.get("/manufacturing/{mid}")
async def get_mo(mid: str, user=Depends(require_member)):
    """Orden de fabricación con su despiece (de la copia del diseño enviada a fabricar, no del diseño editable)."""
    mo = await _get_mo(user, mid)
    parts, names, src = await _mo_parts(user, mo)
    project = await db.projects.find_one({"id": mo["project_id"], "company_id": user["company_id"]}, {"_id": 0, "name": 1})
    return {**{k: v for k, v in mo.items() if k not in ("parts", "names")}, "parts": parts, "names": names, "parts_source": src,
            "project_name": (project or {}).get("name")}


@router.get("/manufacturing/{mid}/parts.csv")
async def export_mo_parts(mid: str, lang: str = "es", user=Depends(require_member)):
    """CSV del despiece de la orden (mismo formato que el del proyecto, en el idioma pedido)."""
    mo = await _get_mo(user, mid)
    parts, names, _ = await _mo_parts(user, mo)
    csv_text = parts_csv(parts, names.get("materials") or {}, names.get("edgebands") or {}, lang)
    return StreamingResponse(iter(["\ufeff" + csv_text]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{CSV_TEXT[doc_lang(lang)]["file"]}-{mid}.csv"'})


@router.get("/projects/{pid}/manufacturing")
async def list_mo(pid: str, user=Depends(require_member)):
    await _get(user, pid)
    mos = [clean(m) for m in await db.manufacturing_orders.find({"project_id": pid, "company_id": user["company_id"]}).to_list(50)]
    for m in mos:  # la lista no lleva el despiece (se pide con GET /manufacturing/{id})
        m["design_fingerprint"] = order_fingerprint(m)  # también en las órdenes guardadas sin huella (con despiece)
        m.pop("parts", None)
        m.pop("names", None)
    return mos


@router.put("/manufacturing/{mid}")
async def update_mo(mid: str, body: dict, user=Depends(require_member)):
    r = await db.manufacturing_orders.update_one({"id": mid, "company_id": user["company_id"]}, {"$set": {"stages": body.get("stages", [])}})
    if not r.matched_count:
        raise HTTPException(404, "No encontrada")
    return {"ok": True}
