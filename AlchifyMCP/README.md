# AlchifyMCP

Servidor MCP local para ChatGPT, con transporte **Streamable HTTP**, Chromium persistente mediante Playwright y herramientas restringidas de terminal y archivos sobre el repositorio montado en `/workspace`.

## Arquitectura

```text
ChatGPT -> HTTPS (ngrok/cloudflared) -> Docker local -> AlchifyMCP
                                                    |- Playwright/Chromium
                                                    |- terminal sin shell
                                                    `- repo en /workspace
```

`GET /health` es público. `POST`, `GET` y `DELETE /mcp` exigen `Authorization: Bearer <MCP_SECRET>`.

## Requisitos

- Docker Desktop con Docker Compose.
- Opcional: [ngrok](https://ngrok.com/download) instalado en el host.
- Opcional: [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) instalado en el host.

No requiere Google Cloud ni despliega nada en la nube. El túnel temporal solo reenvía HTTPS al puerto local.

## Arranque

Desde la raíz del repositorio:

```bash
cd AlchifyMCP
cp .env.example .env
```

Genera un secreto seguro y sustituye `MCP_SECRET` en `.env`:

```bash
openssl rand -hex 32
```

En PowerShell también puedes generarlo así:

```powershell
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
[Convert]::ToHexString($bytes).ToLower()
```

Arranca el servicio:

```bash
docker compose up --build -d
curl http://localhost:8080/health
```

La respuesta esperada es:

```json
{"ok":true,"service":"alchify-mcp"}
```

Consulta los logs con:

```bash
docker compose logs -f alchify-mcp
```

## Exponer mediante ngrok

### Opción A: ngrok instalado en el host

Con Docker ya arrancado:

```bash
cd AlchifyMCP
docker compose up -d
ngrok config add-authtoken TU_NGROK_AUTHTOKEN
ngrok http 8080
```

ngrok mostrará una URL parecida a `https://xxxx.ngrok-free.app`. La URL MCP que debes introducir en ChatGPT es:

```text
https://xxxx.ngrok-free.app/mcp
```

Configura como autenticación Bearer el mismo valor de `MCP_SECRET` que guardaste en `.env`.

### Opción B: ngrok como contenedor opcional

Añade `NGROK_AUTHTOKEN` a `.env` y ejecuta:

```bash
docker compose -f docker-compose.yml -f docker-compose.ngrok.yml up --build -d
```

La interfaz local de ngrok queda en <http://localhost:4040>, donde puedes consultar la URL HTTPS asignada. Este segundo contenedor es opcional y no forma parte del servidor MCP.

## Exponer mediante Cloudflare Tunnel

Con Docker ya arrancado:

```bash
cloudflared tunnel --url http://localhost:8080
```

cloudflared mostrará una URL temporal `https://<valor>.trycloudflare.com`. La URL MCP final será:

```text
https://<valor>.trycloudflare.com/mcp
```

No hace falta configurar un dominio de Cloudflare.

## Variables de entorno

| Variable | Valor predeterminado | Uso |
| --- | --- | --- |
| `PORT` | `8080` | Puerto HTTP del servidor. |
| `MCP_SECRET` | sin valor | Token Bearer; obligatorio en `production`. |
| `ALLOWED_WORKSPACE` | `/workspace` | Raíz permitida para archivos y `cwd`. |
| `ALLOWED_BROWSER_HOSTS` | dominios de Alchify | Allowlist CSV de hosts navegables. |
| `ALLOWED_COMMANDS` | `git,node,npm,npx,python,python3,pytest` | Allowlist CSV de ejecutables. |
| `COMMAND_TIMEOUT_MS` | `120000` | Timeout de cada proceso. |

Los procesos de terminal se lanzan con `shell: false`, no reciben `MCP_SECRET` ni `NGROK_AUTHTOKEN`, y su salida se limita a 1 MiB por canal. Las rutas se resuelven y se validan contra `/workspace`, incluidos escapes mediante enlaces simbólicos.

## Herramientas MCP

- Navegador: `browser_open`, `browser_get_page`, `browser_click`, `browser_fill`, `browser_press`, `browser_wait`, `browser_screenshot`, `browser_console`, `browser_network_errors`, `browser_close`.
- Archivos: `file_read`, `file_write`, `file_list`, `file_search`.
- Terminal: `terminal_run`.

Chromium usa un único `BrowserContext` durante toda la vida del proceso, por lo que conserva cookies, `localStorage` y sesión entre tool calls. Las capturas se guardan dentro del contenedor en `/tmp/alchify-mcp/screenshots` y también se devuelven como contenido MCP `image/png`.

## Desarrollo local sin Docker

```bash
npm install
npm run build
MCP_SECRET=un-secreto NODE_ENV=production npm start
```

La imagen Docker oficial de Playwright ya incluye Chromium y sus dependencias. Para ejecución directa en el host puede ser necesario instalar el navegador con `npx playwright install chromium`.

## Notas de seguridad

- No publiques el endpoint sin un `MCP_SECRET` largo y aleatorio.
- Mantén la allowlist de navegador tan pequeña como sea posible.
- El volumen `../:/workspace` concede al contenedor acceso al repositorio completo; no montes carpetas más amplias.
- `.env`, `node_modules`, `dist`, logs y screenshots están excluidos de Git/Docker context según corresponda.
