import { randomUUID } from "node:crypto";
import express, { type NextFunction, type Request, type Response } from "express";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { isInitializeRequest } from "@modelcontextprotocol/sdk/types.js";
import { z } from "zod/v4";
import { browserManager } from "./browser.js";
import { config } from "./config.js";
import { fileList, fileRead, fileSearch, fileWrite } from "./filesystem.js";
import { isAuthorized } from "./security.js";
import { terminalRun } from "./terminal.js";

function text(value: unknown) {
  return { content: [{ type: "text" as const, text: typeof value === "string" ? value : JSON.stringify(value, null, 2) }] };
}

function createServer(): McpServer {
  const server = new McpServer({ name: "alchify-mcp", version: "0.1.0" });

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

  server.registerTool("terminal_run", {
    description: "Ejecuta sin shell un comando permitido con cwd encerrado en ALLOWED_WORKSPACE.",
    inputSchema: {
      command: z.string().min(1),
      args: z.array(z.string()).default([]),
      cwd: z.string().default("."),
    },
  }, async ({ command, args, cwd }) => text(await terminalRun(command, args, cwd)));

  return server;
}

const app = express();
app.disable("x-powered-by");
app.use(express.json({ limit: "1mb" }));

app.get("/health", (_request, response) => {
  response.json({ ok: true, service: "alchify-mcp" });
});

function requireBearer(request: Request, response: Response, next: NextFunction): void {
  if (!isAuthorized(request.header("authorization"))) {
    response.setHeader("WWW-Authenticate", "Bearer");
    response.status(401).json({ error: "Unauthorized" });
    return;
  }
  next();
}

const transports = new Map<string, StreamableHTTPServerTransport>();

app.post("/mcp", requireBearer, async (request, response) => {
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

app.get("/mcp", requireBearer, async (request, response) => {
  const transport = transports.get(request.header("mcp-session-id") ?? "");
  if (!transport) {
    response.status(400).json({ error: "Sesión MCP no válida" });
    return;
  }
  await transport.handleRequest(request, response);
});

app.delete("/mcp", requireBearer, async (request, response) => {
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
