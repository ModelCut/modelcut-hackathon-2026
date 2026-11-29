"""Archivos subidos (DEV-029b, R1): el tipo se decide por los bytes, nunca por lo que declara el navegador.

- Solo se aceptan imágenes PNG, JPEG, WebP y GIF, y documentos PDF. SVG, HTML y cualquier otro formato se rechazan.
- Al servir, el tipo se vuelve a deducir de los bytes guardados (también en archivos subidos antes de esta corrección, sin
  migrar datos): una imagen permitida se muestra; cualquier otra cosa se descarga como binario. Siempre con
  `X-Content-Type-Options: nosniff` y una CSP que impide ejecutar código aunque el navegador abra el archivo directamente.
- Cuota de almacenamiento por empresa (R2): suma de `files.size` frente a `limits.storage_mb` del plan.
"""
import re

IMAGE_TYPES = ("image/png", "image/jpeg", "image/webp", "image/gif")
ALLOWED_TYPES = IMAGE_TYPES + ("application/pdf",)
EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif", "application/pdf": "pdf"}
MAX_UPLOAD_BYTES = 4 * 1024 * 1024


def sniff(data: bytes):
    """Tipo real por la firma de los bytes, o None si no es un formato permitido."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 12:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:5] == b"%PDF-":
        return "application/pdf"
    return None


def safe_filename(name, mime) -> str:
    """Nombre para mostrar y para Content-Disposition: sin rutas, comillas ni caracteres de control; extensión real."""
    base = re.sub(r"[^\w .()\-]", "_", str(name or "archivo").replace("\\", "/").split("/")[-1])[:80].strip(" .") or "archivo"
    stem = base.rsplit(".", 1)[0] if "." in base else base
    return f"{stem}.{EXT.get(mime, 'bin')}"


def serve_headers(data: bytes, name=None):
    """(media_type, cabeceras) para servir un archivo guardado sin confiar en el tipo que se guardó."""
    mime = sniff(data)
    headers = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; img-src 'self' data:; sandbox",
               "Cross-Origin-Resource-Policy": "same-origin", "Cache-Control": "private, max-age=300"}
    if mime in IMAGE_TYPES:
        headers["Content-Disposition"] = f'inline; filename="{safe_filename(name, mime)}"'
        return mime, headers
    # PDF y cualquier archivo antiguo con otro contenido (p. ej. un SVG): descarga, nunca se interpreta en ModelCut.
    headers["Content-Disposition"] = f'attachment; filename="{safe_filename(name, mime)}"'
    return ("application/pdf" if mime == "application/pdf" else "application/octet-stream"), headers


async def storage_used(db, company_id: str) -> int:
    rows = await db.files.aggregate([{"$match": {"company_id": company_id}}, {"$group": {"_id": None, "total": {"$sum": "$size"}}}]).to_list(1)
    return int(rows[0]["total"]) if rows else 0


async def storage_limit_bytes(db, company: dict):
    plan = await db.plans.find_one({"id": (company or {}).get("plan_id", "free")}, {"_id": 0}) or {}
    mb = (plan.get("limits") or {}).get("storage_mb")
    return None if mb is None else int(mb) * 1024 * 1024
