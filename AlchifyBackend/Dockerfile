# syntax=docker/dockerfile:1

FROM python:3.11-slim

# Variables de entorno para Python
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080

# Crear usuario no root
RUN groupadd -r alchify && useradd -r -g alchify alchify

# Configurar directorio de trabajo
WORKDIR /app

# Instalar dependencias del sistema mínimas necesarias
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Instalar dependencias de Python (aprovechando caché de capas)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el código de la aplicación
COPY . .

# Cambiar permisos y cambiar al usuario no root
RUN chown -R alchify:alchify /app
USER alchify

# Exponer el puerto
EXPOSE $PORT

# Comando por defecto: iniciar servidor Uvicorn con 1 worker para las conexiones WebSocket largas
CMD uvicorn alchify.telephony.server:app --host 0.0.0.0 --port $PORT --workers 1
