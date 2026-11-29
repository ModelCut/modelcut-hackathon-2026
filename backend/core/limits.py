"""Tope de tamaño del cuerpo de las peticiones (DEV-029b, R2).

Sin tope, una sola petición (un proyecto o una empresa con datos inflados, o una subida gigante) puede ocupar memoria y
llenar MongoDB. Se rechaza con 413 tanto si `Content-Length` supera el tope como si el cuerpo, enviado por partes, lo supera
mientras llega. El tope por defecto (6 MB) cubre una foto de 4 MB en multipart y cualquier proyecto real.
"""
import json
import os

DEFAULT_MAX_BODY = 6 * 1024 * 1024
TOO_LARGE_MESSAGE = "La solicitud es demasiado grande."


def max_body_bytes() -> int:
    try:
        v = int(os.environ.get("MAX_BODY_BYTES", DEFAULT_MAX_BODY))
    except ValueError:
        v = DEFAULT_MAX_BODY
    return v if v > 0 else DEFAULT_MAX_BODY


async def _reject(send):
    body = json.dumps({"detail": TOO_LARGE_MESSAGE}).encode()
    await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


class BodySizeLimit:
    def __init__(self, app, limit=None):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = self.limit or max_body_bytes()
        for k, v in scope.get("headers") or []:
            if k == b"content-length":
                try:
                    if int(v) > limit:
                        return await _reject(send)
                except ValueError:
                    return await _reject(send)
        if scope.get("method") in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        # Cuerpo completo, como máximo `limit` bytes, antes de pasarlo a la aplicación (también si llega por partes, sin
        # Content-Length). Superado el tope se responde 413 sin seguir leyendo.
        chunks, seen = [], 0
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            if msg["type"] != "http.request":
                continue
            body = msg.get("body", b"")
            seen += len(body)
            if seen > limit:
                return await _reject(send)
            chunks.append(body)
            if not msg.get("more_body", False):
                break
        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": b"".join(chunks), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
