FROM node:24-bookworm-slim AS node-deps
WORKDIR /studio
COPY package.json package-lock.json ./
RUN npm ci

FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg nodejs libnss3 libatk-bridge2.0-0 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxrandr2 libgbm1 libasound2 libcups2 fonts-liberation && rm -rf /var/lib/apt/lists/*
WORKDIR /studio
COPY --from=node-deps /usr/local/bin/node /usr/local/bin/node
COPY --from=node-deps /studio/node_modules ./node_modules
COPY requirements.lock.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY studio ./studio
COPY config ./config
COPY render ./render
COPY package.json ./
RUN pip install --no-deps . && useradd -m studio && mkdir -p /data && chown -R studio:studio /data /studio
USER studio
ENV STUDIO_DATA_DIR=/data STUDIO_RENDER_ENGINE=remotion
CMD ["python", "-m", "studio.cli", "worker"]
