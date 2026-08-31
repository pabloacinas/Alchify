# AlchifyMCP

Servidor MCP local para ChatGPT, con transporte **Streamable HTTP**, Chromium persistente mediante Playwright y herramientas de desarrollo Bash y archivos sobre el repositorio montado en `/workspace`.

## Arquitectura

```text
ChatGPT -> HTTPS (ngrok/cloudflared) -> Docker local -> AlchifyMCP
                                                    |- Playwright/Chromium
                                                    |- Bash de desarrollo
                                                    `- repo en /workspace
```

`GET /health` es público. En el modo predeterminado `MCP_AUTH_MODE=oauth`, `POST`, `GET` y `DELETE /mcp` exigen un access token OAuth 2.1 con `mcp:tools`; no se pega un Bearer estático en ChatGPT.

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

Configura `PUBLIC_BASE_URL` con la URL HTTPS actual de tu túnel y genera secretos distintos para la firma OAuth y la página de autorización:

```bash
openssl rand -hex 32 # OAUTH_SIGNING_SECRET
openssl rand -base64 24 # OAUTH_ADMIN_PASSWORD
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

ngrok mostrará una URL parecida a `https://xxxx.ngrok-free.app`. Actualiza `PUBLIC_BASE_URL` en `.env` con esa URL y reinicia el servicio antes de conectar ChatGPT:

```bash
docker compose up -d --force-recreate
```

La URL MCP que debes introducir en ChatGPT es:

```text
https://xxxx.ngrok-free.app/mcp
```

En ChatGPT selecciona autenticación **OAuth**. El servidor publica Protected Resource Metadata, Authorization Server Metadata, Dynamic Client Registration y PKCE S256 automáticamente.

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
| `MCP_AUTH_MODE` | `oauth` | `oauth` para ChatGPT; `bearer` solo para compatibilidad de desarrollo. |
| `PUBLIC_BASE_URL` | sin valor en producción | URL HTTPS pública canónica, por ejemplo la de ngrok. |
| `OAUTH_ISSUER` | `PUBLIC_BASE_URL` | Issuer del Authorization Server. |
| `OAUTH_SIGNING_SECRET` | sin valor | Secreto HMAC de al menos 32 bytes para access tokens JWT. |
| `OAUTH_ADMIN_PASSWORD` | sin valor | Contraseña mostrada antes de autorizar a ChatGPT. |
| `OAUTH_ACCESS_TOKEN_TTL_SECONDS` | `3600` | Vida de los JWT de acceso. |
| `OAUTH_REFRESH_TOKEN_TTL_SECONDS` | `2592000` | Vida de refresh tokens opacos rotatorios. |
| `OAUTH_ALLOWED_SCOPES` | `mcp:tools,offline_access` | Scopes permitidos. |
| `MCP_SECRET` | sin valor | Solo para el modo legacy `MCP_AUTH_MODE=bearer`. |
| `ALLOWED_WORKSPACE` | `/workspace` | Raíz permitida para archivos y `cwd`, también para Bash. |
| `ALLOWED_BROWSER_HOSTS` | dominios de Alchify | Allowlist CSV de hosts navegables. |
| `COMMAND_TIMEOUT_MS` | `120000` | Timeout de cada llamada a `shell_exec`. |

`shell_exec` ejecuta exactamente `bash -lc <command>` y no aplica allowlist de comandos. Conserva un timeout (configurable por llamada), salida máxima de 1 MiB por `stdout` y `stderr`, y no hereda secretos del servicio OAuth. Tanto su `cwd` como el de las sesiones se resuelven y validan contra `/workspace`, incluidos escapes mediante enlaces simbólicos.

## OAuth 2.1 para ChatGPT

El mismo proceso actúa como MCP Resource Server y Authorization Server local. Implementa OAuth Authorization Code + PKCE S256, RFC 8414, RFC 9728, Resource Indicators, DCR RFC 7591, JWT HS256 de acceso y refresh-token rotation.

Rutas de discovery públicas:

```text
/.well-known/oauth-protected-resource
/.well-known/oauth-protected-resource/mcp
/.well-known/oauth-authorization-server
```

Los clientes, authorization codes y refresh tokens se guardan en el volumen Docker `alchify-mcp-data` en `/data/oauth-state.json`; no contienen los secretos de firma ni la contraseña administrativa. Los authorization codes expiran a los cinco minutos y se invalidan al intercambiarlos.

Para probar el flujo completo local y público:

```bash
npm run test:oauth
OAUTH_TEST_BASE_URL=https://TU-SUBDOMINIO.ngrok-free.dev npm run test:oauth
```

## Herramientas MCP

- Navegador: `browser_open`, `browser_get_page`, `browser_click`, `browser_fill`, `browser_press`, `browser_wait`, `browser_screenshot`, `browser_console`, `browser_network_errors`, `browser_close`.
- Archivos: `file_read`, `file_write`, `file_list`, `file_search`.
- Shell: `shell_exec`, `shell_session_start`, `shell_session_write`, `shell_session_read`, `shell_session_close`.

`shell_session_start` crea una sesión Bash persistente en memoria para programas interactivos o largos. Usa `shell_session_write` (incluyendo `\n` para enviar comandos), `shell_session_read` para vaciar su salida acumulada y `shell_session_close` para terminarla. Se puede indicar un `timeout_ms` opcional al iniciarla; si se omite, la sesión permanece activa hasta que se cierre o se reinicie el servidor.

Chromium usa un único `BrowserContext` durante toda la vida del proceso, por lo que conserva cookies, `localStorage` y sesión entre tool calls. Las capturas se guardan dentro del contenedor en `/tmp/alchify-mcp/screenshots` y también se devuelven como contenido MCP `image/png`.

## Desarrollo local sin Docker

```bash
npm install
npm run build
PUBLIC_BASE_URL=https://tu-dominio-de-prueba.example \
OAUTH_SIGNING_SECRET=un-secreto-de-32-bytes-o-mas \
OAUTH_ADMIN_PASSWORD=una-contrasena-segura \
NODE_ENV=production npm start
```

La imagen Docker oficial de Playwright ya incluye Chromium y sus dependencias. Para ejecución directa en el host puede ser necesario instalar el navegador con `npx playwright install chromium`.

## Notas de seguridad

- No publiques el endpoint OAuth sin `OAUTH_SIGNING_SECRET` y `OAUTH_ADMIN_PASSWORD` fuertes y distintos.
- Si ngrok cambia de URL, actualiza `PUBLIC_BASE_URL` y reinicia Docker antes de intentar la conexión OAuth: el issuer, resource y todos los documentos discovery usan esa fuente canónica.
- Mantén la allowlist de navegador tan pequeña como sea posible.
- El volumen `../:/workspace` concede a la shell acceso de desarrollo completo al repositorio. No montes carpetas más amplias ni expongas este MCP a terceros.
- `.env`, `node_modules`, `dist`, logs y screenshots están excluidos de Git/Docker context según corresponda.
