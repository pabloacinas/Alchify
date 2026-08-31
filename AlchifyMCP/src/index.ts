import { randomUUID } from "node:crypto";
import express, { type NextFunction, type Request, type Response } from "express";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { isInitializeRequest } from "@modelcontextprotocol/sdk/types.js";
import { z } from "zod/v4";
import { browserManager } from "./browser.js";
import { config } from "./config.js";
import { fileList, fileRead, fileSearch, fileWrite } from "./filesystem.js";
import {
  OAuthError,
  authorizationServerMetadata,
  exchangeAuthorizationCode,
  exchangeRefreshToken,
  issueAuthorizationCode,
  protectedResourceMetadata,
  registerClient,
  resolveAuthorizationRequest,
  stringValue,
  verifyAccessToken,
  verifyAdminPassword,
  verifyAdminSession,
  createAdminSession,
} from "./oauth.js";
import { isAuthorized } from "./security.js";
import { shellExec, shellSessionClose, shellSessionRead, shellSessionStart, shellSessionWrite } from "./terminal.js";

function text(value: unknown) {
  return { content: [{ type: "text" as const, text: typeof value === "string" ? value : JSON.stringify(value, null, 2) }] };
}

function createServer(): McpServer {
  const server = new McpServer({ name: "alchify-mcp", version: "0.2.0" });

  server.registerTool("browser_open", {
    description: "Abre una URL permitida en Chromium y conserva la sesión entre llamadas.",
    inputSchema: { url: z.string().url() },
  }, async ({ url }) => text(await browserManager.open(url)));

  server.registerTool("browser_get_page", {
    description: "Devuelve URL, título, texto visible y snapshot de accesibilidad de la página actual.",
    inputSchema: {},
  }, async () => text(await browserManager.getPage()));

  server.registerTool("browser_click", {
    description: "Hace click mediante role/nombre accesible, label o texto visible.",
    inputSchema: {
      role: z.string().optional(),
      name: z.string().optional(),
      text: z.string().optional(),
      label: z.string().optional(),
      exact: z.boolean().optional(),
    },
  }, async (input) => {
    await browserManager.click(input);
    return text({ ok: true });
  });

  server.registerTool("browser_fill", {
    description: "Rellena un control usando su label accesible.",
    inputSchema: { label: z.string().min(1), value: z.string() },
  }, async ({ label, value }) => {
    await browserManager.fill(label, value);
    return text({ ok: true });
  });

  server.registerTool("browser_press", {
    description: "Pulsa una tecla (por ejemplo Enter, Escape o Tab) en la página actual.",
    inputSchema: { key: z.string().min(1) },
  }, async ({ key }) => {
    await browserManager.press(key);
    return text({ ok: true });
  });

  server.registerTool("browser_wait", {
    description: "Espera por texto, label, role/nombre accesible, URL o un timeout.",
    inputSchema: {
      text: z.string().optional(),
      label: z.string().optional(),
      role: z.string().optional(),
      name: z.string().optional(),
      url: z.string().optional(),
      timeoutMs: z.number().int().positive().max(120_000).optional(),
    },
  }, async (input) => {
    await browserManager.wait(input);
    return text({ ok: true });
  });

  server.registerTool("browser_screenshot", {
    description: "Guarda una captura PNG y también la devuelve como contenido de imagen MCP.",
    inputSchema: {},
  }, async () => {
    const screenshot = await browserManager.screenshot();
    return {
      content: [
        { type: "text" as const, text: JSON.stringify({ path: screenshot.path, name: screenshot.name }) },
        { type: "image" as const, data: screenshot.data, mimeType: "image/png" },
      ],
    };
  });

  server.registerTool("browser_console", {
    description: "Devuelve el buffer de console.log, console.warn y console.error.",
    inputSchema: {},
  }, async () => text(browserManager.console()));

  server.registerTool("browser_network_errors", {
    description: "Devuelve fallos de red, respuestas HTTP >= 400 y errores de navegación.",
    inputSchema: {},
  }, async () => text(browserManager.network()));

  server.registerTool("browser_close", {
    description: "Cierra Chromium y elimina la sesión de navegador en memoria.",
    inputSchema: {},
  }, async () => {
    await browserManager.close();
    return text({ ok: true });
  });

  server.registerTool("file_read", {
    description: "Lee un archivo UTF-8 dentro de ALLOWED_WORKSPACE.",
    inputSchema: { path: z.string().min(1) },
  }, async ({ path }) => text(await fileRead(path)));

  server.registerTool("file_write", {
    description: "Escribe un archivo UTF-8 dentro de ALLOWED_WORKSPACE.",
    inputSchema: { path: z.string().min(1), content: z.string() },
  }, async ({ path, content }) => text(await fileWrite(path, content)));

  server.registerTool("file_list", {
    description: "Lista una carpeta dentro de ALLOWED_WORKSPACE.",
    inputSchema: { path: z.string().default(".") },
  }, async ({ path }) => text(await fileList(path)));

  server.registerTool("file_search", {
    description: "Busca texto sin distinguir mayúsculas en archivos del workspace.",
    inputSchema: { query: z.string().min(1), path: z.string().default(".") },
  }, async ({ query, path }) => text(await fileSearch(query, path)));

  server.registerTool("shell_exec", {
    description: "Ejecuta un comando Bash completo dentro del contenedor. Úsala para inspeccionar, editar, probar y usar Git; cwd siempre queda dentro de ALLOWED_WORKSPACE.",
    inputSchema: {
      command: z.string().min(1),
      cwd: z.string().default("."),
      timeout_ms: z.number().int().positive().optional(),
    },
  }, async ({ command, cwd, timeout_ms }) => text(await shellExec(command, cwd, timeout_ms)));

  server.registerTool("shell_session_start", {
    description: "Inicia una sesión Bash interactiva persistente dentro de ALLOWED_WORKSPACE. Úsala antes de shell_session_write/read para procesos largos o interactivos.",
    inputSchema: {
      cwd: z.string().default("."),
      timeout_ms: z.number().int().positive().optional(),
    },
  }, async ({ cwd, timeout_ms }) => text(await shellSessionStart(cwd, timeout_ms)));

  server.registerTool("shell_session_write", {
    description: "Escribe texto en stdin de una sesión Bash persistente. Incluye un salto de línea para enviar un comando.",
    inputSchema: { session_id: z.string().uuid(), input: z.string().min(1) },
  }, async ({ session_id, input }) => text(shellSessionWrite(session_id, input)));

  server.registerTool("shell_session_read", {
    description: "Lee y vacía los buffers stdout/stderr acumulados de una sesión Bash persistente.",
    inputSchema: { session_id: z.string().uuid() },
  }, async ({ session_id }) => text(shellSessionRead(session_id)));

  server.registerTool("shell_session_close", {
    description: "Finaliza una sesión Bash persistente y devuelve su salida pendiente.",
    inputSchema: { session_id: z.string().uuid() },
  }, async ({ session_id }) => text(await shellSessionClose(session_id)));

  return server;
}

const app = express();
app.set("trust proxy", 1);
app.disable("x-powered-by");
app.use(express.json({ limit: "1mb" }));
app.use(express.urlencoded({ extended: false, limit: "64kb" }));

app.get("/health", (_request, response) => {
  response.json({ ok: true, service: "alchify-mcp" });
});

function mcpChallenge(error?: string): string {
  const parameters = [
    `resource_metadata="${config.protectedResourceMetadataUrl}"`,
    'scope="mcp:tools"',
  ];
  if (error) parameters.unshift(`error="${error}"`);
  return `Bearer ${parameters.join(", ")}`;
}

function sendMcpUnauthorized(response: Response, error?: string): void {
  response.setHeader("WWW-Authenticate", mcpChallenge(error));
  response.setHeader("Cache-Control", "no-store");
  response.status(401).json({ error: error ?? "unauthorized" });
}

async function requireMcpAuthorization(request: Request, response: Response, next: NextFunction): Promise<void> {
  if (config.mcpAuthMode === "bearer") {
    if (!isAuthorized(request.header("authorization"))) {
      sendMcpUnauthorized(response, "invalid_token");
      return;
    }
    next();
    return;
  }

  const authorization = request.header("authorization");
  if (!authorization?.startsWith("Bearer ")) {
    sendMcpUnauthorized(response);
    return;
  }
  try {
    verifyAccessToken(authorization.slice("Bearer ".length));
  } catch {
    sendMcpUnauthorized(response, "invalid_token");
    return;
  }
  next();
}

function oauthError(response: Response, error: OAuthError): void {
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("Pragma", "no-cache");
  response.status(error.status).json({ error: error.error, error_description: error.message });
}

function escapeHtml(value: string | undefined): string {
  return (value ?? "").replace(/[&<>'"]/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" })[character] ?? character);
}

function readCookie(request: Request, name: string): string | undefined {
  const source = request.header("cookie") ?? "";
  return source.split(/;\s*/).find((entry) => entry.startsWith(`${name}=`))?.slice(name.length + 1);
}

function queryRecord(input: Record<string, unknown>): Record<string, string> {
  return Object.fromEntries(Object.entries(input).flatMap(([key, value]) => typeof value === "string" ? [[key, value]] : []));
}

function hiddenInputs(input: Record<string, string>): string {
  const allowed = ["response_type", "client_id", "redirect_uri", "scope", "state", "code_challenge", "code_challenge_method", "resource"];
  return allowed.filter((key) => input[key] !== undefined).map((key) => `<input type="hidden" name="${key}" value="${escapeHtml(input[key])}">`).join("\n");
}

function authorizePage(input: Record<string, string>, clientName: string | undefined): string {
  const scopes = (input.scope ?? "mcp:tools offline_access").split(/\s+/).map((scope) => `<li>${escapeHtml(scope)}</li>`).join("");
  return `<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Autorizar Alchify MCP</title><style>body{font-family:system-ui,sans-serif;background:#171513;color:#f8f4ef;margin:0;display:grid;place-items:center;min-height:100vh}.card{background:#fff;color:#241d18;width:min(520px,90vw);padding:32px;border-radius:16px;box-shadow:0 16px 50px #0008}button{padding:12px 18px;border:0;border-radius:8px;font-weight:700;cursor:pointer}.approve{background:#e7662d;color:#fff}.cancel{background:#eee;margin-left:8px}code{word-break:break-all}</style><main class="card"><h1>Autorizar ChatGPT para usar Alchify MCP</h1><p><strong>${escapeHtml(clientName ?? "Cliente OAuth")}</strong> solicita acceso al servidor local Alchify MCP.</p><p>Permisos solicitados:</p><ul>${scopes}</ul><form method="post" action="/authorize">${hiddenInputs(input)}<button class="approve" type="submit" name="action" value="approve">Autorizar</button><button class="cancel" type="submit" name="action" value="deny">Cancelar</button></form></main></html>`;
}

function loginPage(input: Record<string, string>, message?: string): string {
  return `<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Acceso Alchify MCP</title><style>body{font-family:system-ui,sans-serif;background:#171513;color:#f8f4ef;margin:0;display:grid;place-items:center;min-height:100vh}.card{background:#fff;color:#241d18;width:min(440px,90vw);padding:32px;border-radius:16px}input{display:block;width:100%;box-sizing:border-box;padding:12px;margin:14px 0 20px;border:1px solid #bbb;border-radius:8px}button{padding:12px 18px;border:0;border-radius:8px;font-weight:700;background:#e7662d;color:#fff}</style><main class="card"><h1>Autorizar Alchify MCP</h1><p>Introduce la contraseña de administrador para continuar.</p>${message ? `<p role="alert">${escapeHtml(message)}</p>` : ""}<form method="post" action="/authorize">${hiddenInputs(input)}<input type="hidden" name="action" value="login"><label>Contraseña<input required type="password" name="password" autocomplete="current-password"></label><button type="submit">Continuar</button></form></main></html>`;
}

function authorizeErrorPage(error: unknown): string {
  const message = error instanceof Error ? error.message : "Solicitud de autorización no válida";
  return `<!doctype html><html lang="es"><meta charset="utf-8"><title>Error OAuth</title><main><h1>Error de autorización</h1><p>${escapeHtml(message)}</p></main>`;
}

function redirectToClient(response: Response, redirectUri: string, parameters: Record<string, string | undefined>): void {
  const target = new URL(redirectUri);
  for (const [key, value] of Object.entries(parameters)) if (value !== undefined) target.searchParams.set(key, value);
  response.redirect(302, target.toString());
}

app.get(["/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"], (_request, response) => {
  response.setHeader("Cache-Control", "public, max-age=300");
  response.json(protectedResourceMetadata());
});

app.get("/.well-known/oauth-authorization-server", (_request, response) => {
  response.setHeader("Cache-Control", "public, max-age=300");
  response.json(authorizationServerMetadata());
});

app.post("/register", async (request, response) => {
  try {
    const body = request.body as Record<string, unknown>;
    const client = await registerClient({
      redirectUris: body.redirect_uris as string[],
      clientName: stringValue(body.client_name),
      grantTypes: body.grant_types as string[] | undefined,
      responseTypes: body.response_types as string[] | undefined,
      tokenEndpointAuthMethod: stringValue(body.token_endpoint_auth_method),
    });
    response.status(201).setHeader("Cache-Control", "no-store");
    response.json({
      client_id: client.clientId,
      client_id_issued_at: client.issuedAt,
      client_name: client.clientName,
      redirect_uris: client.redirectUris,
      grant_types: client.grantTypes,
      response_types: client.responseTypes,
      token_endpoint_auth_method: client.tokenEndpointAuthMethod,
    });
  } catch (error) {
    oauthError(response, error instanceof OAuthError ? error : new OAuthError("invalid_client_metadata", "Registro de cliente inválido"));
  }
});

app.get("/authorize", async (request, response) => {
  const input = queryRecord(request.query as Record<string, unknown>);
  try {
    const authorization = await resolveAuthorizationRequest(input);
    if (!verifyAdminSession(readCookie(request, "alchify_oauth_admin"))) {
      response.status(200).type("html").send(loginPage(input));
      return;
    }
    response.status(200).type("html").send(authorizePage(input, authorization.client.clientName));
  } catch (error) {
    response.status(400).type("html").send(authorizeErrorPage(error));
  }
});

app.post("/authorize", async (request, response) => {
  const input = queryRecord(request.body as Record<string, unknown>);
  try {
    const authorization = await resolveAuthorizationRequest(input);
    const action = input.action;
    if (action === "login") {
      if (!verifyAdminPassword(input.password)) {
        response.status(401).type("html").send(loginPage(input, "Contraseña incorrecta."));
        return;
      }
      response.cookie("alchify_oauth_admin", createAdminSession(), { httpOnly: true, secure: true, sameSite: "lax", path: "/authorize", maxAge: 15 * 60 * 1000 });
      response.status(200).type("html").send(authorizePage(input, authorization.client.clientName));
      return;
    }
    if (!verifyAdminSession(readCookie(request, "alchify_oauth_admin"))) {
      response.status(401).type("html").send(loginPage(input, "La sesión de autorización ha expirado."));
      return;
    }
    if (action === "deny") {
      redirectToClient(response, authorization.redirectUri, { error: "access_denied", state: authorization.state, iss: config.oauthIssuer });
      return;
    }
    if (action !== "approve") throw new OAuthError("invalid_request", "Acción de autorización no válida");
    const code = await issueAuthorizationCode({
      clientId: authorization.client.clientId,
      redirectUri: authorization.redirectUri,
      scope: authorization.scope,
      codeChallenge: authorization.codeChallenge,
      resource: authorization.resource,
    });
    redirectToClient(response, authorization.redirectUri, { code, state: authorization.state, iss: config.oauthIssuer });
  } catch (error) {
    response.status(400).type("html").send(authorizeErrorPage(error));
  }
});

app.post("/token", async (request, response) => {
  try {
    const body = request.body as Record<string, unknown>;
    const grantType = stringValue(body.grant_type);
    const result = grantType === "authorization_code"
      ? await exchangeAuthorizationCode({
          code: stringValue(body.code) ?? "",
          redirectUri: stringValue(body.redirect_uri) ?? "",
          clientId: stringValue(body.client_id) ?? "",
          codeVerifier: stringValue(body.code_verifier) ?? "",
          resource: stringValue(body.resource),
        })
      : grantType === "refresh_token"
        ? await exchangeRefreshToken({
            refreshToken: stringValue(body.refresh_token) ?? "",
            clientId: stringValue(body.client_id) ?? "",
            resource: stringValue(body.resource),
          })
        : (() => { throw new OAuthError("unsupported_grant_type", "grant_type no soportado"); })();
    response.setHeader("Cache-Control", "no-store");
    response.setHeader("Pragma", "no-cache");
    response.json(result);
  } catch (error) {
    oauthError(response, error instanceof OAuthError ? error : new OAuthError("invalid_request", "Solicitud de token inválida"));
  }
});

const transports = new Map<string, StreamableHTTPServerTransport>();

app.post("/mcp", requireMcpAuthorization, async (request, response) => {
  try {
    const sessionId = request.header("mcp-session-id");
    let transport = sessionId ? transports.get(sessionId) : undefined;

    if (!transport && isInitializeRequest(request.body)) {
      transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => randomUUID() });
      transport.onclose = () => {
        if (transport?.sessionId) transports.delete(transport.sessionId);
      };
      const server = createServer();
      await server.connect(transport);
      await transport.handleRequest(request, response, request.body);
      if (transport.sessionId) transports.set(transport.sessionId, transport);
      return;
    }

    if (!transport) {
      response.status(400).json({ jsonrpc: "2.0", error: { code: -32000, message: "Sesión MCP no válida" }, id: null });
      return;
    }
    await transport.handleRequest(request, response, request.body);
  } catch (error) {
    console.error("Error procesando una petición MCP", error);
    if (!response.headersSent) response.status(500).json({ error: "Internal server error" });
  }
});

app.get("/mcp", requireMcpAuthorization, async (request, response) => {
  const transport = transports.get(request.header("mcp-session-id") ?? "");
  if (!transport) {
    response.status(400).json({ error: "Sesión MCP no válida" });
    return;
  }
  await transport.handleRequest(request, response);
});

app.delete("/mcp", requireMcpAuthorization, async (request, response) => {
  const transport = transports.get(request.header("mcp-session-id") ?? "");
  if (!transport) {
    response.status(400).json({ error: "Sesión MCP no válida" });
    return;
  }
  await transport.handleRequest(request, response);
});

const httpServer = app.listen(config.port, "0.0.0.0", () => {
  console.log(`alchify-mcp escuchando en 0.0.0.0:${config.port}`);
});

async function shutdown(signal: string): Promise<void> {
  console.log(`Cerrando alchify-mcp (${signal})`);
  for (const transport of transports.values()) await transport.close().catch(() => undefined);
  await browserManager.close();
  httpServer.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 5_000).unref();
}

process.on("SIGINT", () => void shutdown("SIGINT"));
process.on("SIGTERM", () => void shutdown("SIGTERM"));
