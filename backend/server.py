import asyncio
import os
import logging
from contextlib import suppress
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from fastapi import FastAPI  # noqa: E402
from starlette.middleware.cors import CORSMiddleware  # noqa: E402
from core.db import ensure_indexes, client  # noqa: E402
from core.csrf import OriginGuard  # noqa: E402
from core.limits import BodySizeLimit  # noqa: E402
from core.headers import SecurityHeaders  # noqa: E402
from core.ratelimit import RateLimiter  # noqa: E402
from core.proxy import ClientIPFromProxy  # noqa: E402
from core.security import is_production, validate_jwt_secret  # noqa: E402
from seed import seed  # noqa: E402
from routes import auth, core_routes, crm, projects, quotes, ai, admin  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
# DEV-029b: en producción (COOKIE_SECURE distinto de false) no se publica la documentación interactiva ni el esquema de la API.
_DOCS = {} if not is_production() else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="ModelCut API", version="0.1.0", **_DOCS)

for r in (auth, core_routes, crm, projects, quotes, ai, admin):
    app.include_router(r.router)


@app.get("/api/health")
async def health():
    return {"ok": True, "service": "modelcut"}


ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]

# DEV-029a: protección CSRF (origen de las peticiones con cookie de sesión). Se añade antes que CORS para que CORS quede por fuera.
app.add_middleware(OriginGuard, allowed_origins=ALLOWED_ORIGINS)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
# DEV-029b (R2): tope de tamaño del cuerpo (MAX_BODY_BYTES, 6 MB por defecto): se corta antes de leerlo.
app.add_middleware(BodySizeLimit)
# DEV-029b: límite de peticiones por IP (entrada, portal público, subidas, IA) y cabeceras de seguridad. El último añadido queda
# por fuera de todos: las cabeceras se aplican también a las respuestas 413 y 429.
app.add_middleware(RateLimiter)
app.add_middleware(SecurityHeaders)
# Despliegue: IP real del cliente detrás de Cloud Run (TRUSTED_PROXY_HOPS; 0 por defecto, sin efecto). Por fuera de todos,
# para que el límite de peticiones y el bloqueo de login vean la IP del cliente y no la del proxy.
app.add_middleware(ClientIPFromProxy)


@app.on_event("startup")
async def startup():
    validate_jwt_secret()  # DEV-029a: detiene el arranque en producción si JWT_SECRET falta o es débil
    app.state.index_task = asyncio.create_task(ensure_indexes())
    await seed()


@app.on_event("shutdown")
async def shutdown():
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()
