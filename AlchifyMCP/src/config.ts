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

function canonicalHttpsUrl(value: string | undefined, fallback: string | undefined, name: string): string {
  const raw = value?.trim() || fallback;
  if (!raw) throw new Error(`${name} es obligatorio`);
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new Error(`${name} debe ser una URL absoluta válida`);
  }
  if (url.protocol !== "https:" || url.username || url.password || url.search || url.hash) {
    throw new Error(`${name} debe ser una URL HTTPS canónica sin credenciales, query ni fragment`);
  }
  return url.toString().replace(/\/$/, "");
}

const nodeEnv = process.env.NODE_ENV ?? "development";
const mcpSecret = process.env.MCP_SECRET ?? "";
const mcpAuthMode = process.env.MCP_AUTH_MODE ?? "oauth";
const publicBaseUrl = canonicalHttpsUrl(process.env.PUBLIC_BASE_URL, nodeEnv === "production" ? undefined : "https://localhost", "PUBLIC_BASE_URL");
const oauthIssuer = canonicalHttpsUrl(process.env.OAUTH_ISSUER, publicBaseUrl, "OAUTH_ISSUER");
const oauthSigningSecret = process.env.OAUTH_SIGNING_SECRET ?? "";
const oauthAdminPassword = process.env.OAUTH_ADMIN_PASSWORD ?? "";

if (!["oauth", "bearer"].includes(mcpAuthMode)) {
  throw new Error("MCP_AUTH_MODE debe ser oauth o bearer");
}
if (nodeEnv === "production" && mcpAuthMode === "bearer" && !mcpSecret) {
  throw new Error("MCP_SECRET es obligatorio cuando MCP_AUTH_MODE=bearer en modo production");
}
if (mcpAuthMode === "oauth") {
  if (Buffer.byteLength(oauthSigningSecret, "utf8") < 32) {
    throw new Error("OAUTH_SIGNING_SECRET debe tener al menos 32 bytes");
  }
  if (!oauthAdminPassword) {
    throw new Error("OAUTH_ADMIN_PASSWORD es obligatorio cuando MCP_AUTH_MODE=oauth");
  }
}

export const config = Object.freeze({
  nodeEnv,
  port: positiveInteger(process.env.PORT, 8080, "PORT"),
  mcpAuthMode,
  mcpSecret,
  publicBaseUrl,
  oauthIssuer,
  oauthSigningSecret,
  oauthAdminPassword,
  oauthAccessTokenTtlSeconds: positiveInteger(process.env.OAUTH_ACCESS_TOKEN_TTL_SECONDS, 3600, "OAUTH_ACCESS_TOKEN_TTL_SECONDS"),
  oauthRefreshTokenTtlSeconds: positiveInteger(process.env.OAUTH_REFRESH_TOKEN_TTL_SECONDS, 2_592_000, "OAUTH_REFRESH_TOKEN_TTL_SECONDS"),
  oauthAllowedScopes: new Set(csv(process.env.OAUTH_ALLOWED_SCOPES, ["mcp:tools", "offline_access"])),
  oauthDataDirectory: path.resolve(process.env.OAUTH_DATA_DIRECTORY ?? "/data"),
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
  get mcpResourceUrl() {
    return `${publicBaseUrl}/mcp`;
  },
  get protectedResourceMetadataUrl() {
    return `${publicBaseUrl}/.well-known/oauth-protected-resource/mcp`;
  },
});
