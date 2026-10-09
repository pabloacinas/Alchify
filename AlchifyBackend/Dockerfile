# syntax=docker/dockerfile:1

FROM mirror.gcr.io/library/python:3.11-slim@sha256:9c900dea9e8fb7e16277c179b555cc72d29a352dbc33cff48ad5a0412fd5bfc7

LABEL org.opencontainers.image.title="Alchify Backend"

# Variables de entorno para Python
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080 \
    PYTHONPATH=/app

# Crear usuario no root
RUN groupadd -r alchify && useradd -r -g alchify alchify

# Configurar directorio de trabajo
WORKDIR /app

# Instalar dependencias de Python (aprovechando caché de capas)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar únicamente el runtime genérico.
COPY alchify ./alchify
COPY scripts/generate_vapid_keys.py ./scripts/generate_vapid_keys.py
COPY scripts/reconcile_call_economics.py ./scripts/reconcile_call_economics.py
COPY scripts/backfill_call_economics.py ./scripts/backfill_call_economics.py
COPY scripts/report_call_economics.py ./scripts/report_call_economics.py

# Cambiar permisos y cambiar al usuario no root
RUN chown -R alchify:alchify /app
USER alchify

# Exponer el puerto
EXPOSE $PORT

# Comando por defecto: ``exec`` deja a Uvicorn como PID 1 para recibir SIGTERM.
CMD ["sh", "-c", "exec uvicorn alchify.telephony.server:app --host 0.0.0.0 --port \"${PORT}\" --workers 1"]
