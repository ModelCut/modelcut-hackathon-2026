# Backend de ModelCut para Cloud Run. Contexto de compilación: la carpeta backend/ (ver .dockerignore, lista blanca).
# La imagen no contiene secretos ni datos: MONGO_URL, JWT_SECRET, ADMIN_* y GEMINI_API_KEY llegan en tiempo de ejecución
# desde Secret Manager (gcloud run deploy --set-secrets). Los archivos de los usuarios se guardan en MongoDB, no en disco.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Solo ruedas binarias y exactamente la lista fijada (--no-deps); pip check falla si falta alguna dependencia.
COPY requirements-prod.txt .
RUN pip install --only-binary=:all: --no-deps -r requirements-prod.txt && pip check

# Solo el código de la aplicación (sin pruebas, fixtures, .env ni documentación).
COPY server.py seed.py fabrication.py doc_i18n.py ./
COPY core/ core/
COPY engine/ engine/
COPY routes/ routes/
COPY ai/ ai/
COPY pdf/ pdf/
# Tareas puntuales (Cloud Run Job), p. ej. `python -m scripts.create_accounts`. El servicio no las ejecuta.
COPY scripts/ scripts/

# Usuario sin privilegios; el código queda de solo lectura para él.
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin modelcut
USER 10001

# Valores seguros por defecto (se pueden sobrescribir al desplegar):
# - COOKIE_SECURE=true: modo producción (cookies Secure, HSTS, sin /docs; JWT_SECRET débil detiene el arranque).
# - TRUSTED_PROXY_HOPS=1: IP real del cliente tomada de la última entrada de X-Forwarded-For, la que añade Cloud Run.
# - REGISTRATION_ENABLED, EMAIL_DELIVERY_ENABLED y GOOGLE_LOGIN_ENABLED quedan en false por omisión en el código.
ENV PORT=8080 \
    COOKIE_SECURE=true \
    COOKIE_SAMESITE=lax \
    TRUSTED_PROXY_HOPS=1

EXPOSE 8080

# Escucha en 0.0.0.0 y en el puerto que asigna Cloud Run ($PORT). --no-proxy-headers: la IP del cliente la resuelve
# core/proxy.py (con --forwarded-allow-ips '*' uvicorn usaría la primera entrada, falsificable por el cliente).
# --no-access-log: Cloud Run ya registra cada petición; así las URL del portal (con su token) no se duplican en los registros.
CMD exec uvicorn server:app --host 0.0.0.0 --port "${PORT}" --no-proxy-headers --no-server-header --no-access-log --timeout-graceful-shutdown 8
