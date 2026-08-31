FROM mcr.microsoft.com/playwright:v1.62.1-noble

WORKDIR /app

ENV NODE_ENV=production \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

COPY package.json package-lock.json ./
RUN apt-get update \
    && apt-get install -y --no-install-recommends python-is-python3 ripgrep \
    && rm -rf /var/lib/apt/lists/* \
    && npm ci --include=dev

COPY tsconfig.json ./
COPY src ./src
RUN npm run build \
    && npm prune --omit=dev

RUN mkdir -p /tmp/alchify-mcp/screenshots /workspace /data \
    && chown -R pwuser:pwuser /app /tmp/alchify-mcp /workspace /data

USER pwuser
EXPOSE 8080

CMD ["node", "dist/index.js"]
