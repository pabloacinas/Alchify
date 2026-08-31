import path from "node:path";

function csv(value: string | undefined, fallback: string[]): string[] {
  return (value ? value.split(",") : fallback)
    .map((item) => item.trim())
    .filter(Boolean);
}

function positiveInteger(value: string | undefined, fallback: number, name: string): number {
  const parsed = value === undefined ? fallback : Number(value);
  if (!Number.isSafeInteger(parsed) || parsed <= 0) {
    throw new Error(`${name} debe ser un entero positivo`);
  }
  return parsed;
}

const nodeEnv = process.env.NODE_ENV ?? "development";
const mcpSecret = process.env.MCP_SECRET ?? "";

if (nodeEnv === "production" && !mcpSecret) {
  throw new Error("MCP_SECRET es obligatorio en modo production");
}

export const config = Object.freeze({
  nodeEnv,
  port: positiveInteger(process.env.PORT, 8080, "PORT"),
  mcpSecret,
  allowedWorkspace: path.resolve(process.env.ALLOWED_WORKSPACE ?? "/workspace"),
  allowedBrowserHosts: new Set(
    csv(process.env.ALLOWED_BROWSER_HOSTS, ["app.alchify.co", "alchify.co", "www.alchify.co"]).map((host) =>
      host.toLowerCase(),
    ),
  ),
  allowedCommands: new Set(
    csv(process.env.ALLOWED_COMMANDS, ["git", "node", "npm", "npx", "python", "python3", "pytest"]),
  ),
  commandTimeoutMs: positiveInteger(process.env.COMMAND_TIMEOUT_MS, 120_000, "COMMAND_TIMEOUT_MS"),
  maxCommandOutputBytes: 1024 * 1024,
  screenshotDirectory: "/tmp/alchify-mcp/screenshots",
});
