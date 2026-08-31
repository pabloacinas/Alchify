import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import { mkdir, readFile, rename, writeFile } from "node:fs/promises";
import path from "node:path";
import { config } from "./config.js";

export interface OAuthClient {
  clientId: string;
  clientName?: string;
  redirectUris: string[];
  grantTypes: string[];
  responseTypes: string[];
  tokenEndpointAuthMethod: "none";
  issuedAt: number;
}

interface AuthorizationCode {
  clientId: string;
  redirectUri: string;
  scope: string;
  codeChallenge: string;
  resource: string;
  expiresAt: number;
}

interface RefreshToken {
  clientId: string;
  scope: string;
  resource: string;
  expiresAt: number;
}

interface OAuthState {
  clients: Record<string, OAuthClient>;
  authorizationCodes: Record<string, AuthorizationCode>;
  refreshTokens: Record<string, RefreshToken>;
}

export interface AccessTokenClaims {
  iss: string;
  sub: string;
  aud: string;
  iat: number;
  exp: number;
  scope: string;
  client_id: string;
}

const EMPTY_STATE: OAuthState = { clients: {}, authorizationCodes: {}, refreshTokens: {} };
const statePath = path.join(config.oauthDataDirectory, "oauth-state.json");

function base64Url(value: Buffer | string): string {
  return Buffer.from(value).toString("base64url");
}

function base64UrlJson(value: unknown): string {
  return base64Url(JSON.stringify(value));
}

function sha256(value: string): string {
  return createHash("sha256").update(value).digest("base64url");
}

function sign(value: string): string {
  return createHmac("sha256", config.oauthSigningSecret).update(value).digest("base64url");
}

function equalText(left: string, right: string): boolean {
  const leftBuffer = Buffer.from(left);
  const rightBuffer = Buffer.from(right);
  return leftBuffer.length === rightBuffer.length && timingSafeEqual(leftBuffer, rightBuffer);
}

function randomToken(prefix: string): string {
  return `${prefix}_${randomBytes(32).toString("base64url")}`;
}

function nowSeconds(): number {
  return Math.floor(Date.now() / 1000);
}

function normalizeScope(scope: string | undefined): string {
  const scopes = new Set((scope ?? "mcp:tools offline_access").split(/\s+/).filter(Boolean));
  if (!scopes.has("mcp:tools")) throw new OAuthError("invalid_scope", "Se requiere el scope mcp:tools");
  for (const item of scopes) {
    if (!config.oauthAllowedScopes.has(item)) throw new OAuthError("invalid_scope", `Scope no permitido: ${item}`);
  }
  return [...scopes].sort().join(" ");
}

function hasScope(scope: string, expected: string): boolean {
  return scope.split(/\s+/).includes(expected);
}

function isAllowedRedirectUri(raw: string): boolean {
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    return false;
  }
  if (url.username || url.password || url.hash) return false;
  if (url.protocol === "https:") return true;
  return url.protocol === "http:" && ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
}

function assertResource(resource: string | undefined): string {
  const target = resource ?? config.mcpResourceUrl;
  if (target !== config.mcpResourceUrl) throw new OAuthError("invalid_target", "Resource indicator no permitido");
  return target;
}

function decodeJsonSegment<T>(segment: string): T {
  try {
    return JSON.parse(Buffer.from(segment, "base64url").toString("utf8")) as T;
  } catch {
    throw new OAuthError("invalid_token", "Token malformado");
  }
}

export class OAuthError extends Error {
  constructor(readonly error: string, message: string, readonly status = 400) {
    super(message);
  }
}

class PersistentOAuthStore {
  private state: OAuthState = structuredClone(EMPTY_STATE);
  private loaded = false;
  private writeQueue = Promise.resolve();

  private async ensureLoaded(): Promise<void> {
    if (this.loaded) return;
    await mkdir(config.oauthDataDirectory, { recursive: true });
    try {
      const parsed = JSON.parse(await readFile(statePath, "utf8")) as Partial<OAuthState>;
      this.state = {
        clients: parsed.clients ?? {},
        authorizationCodes: parsed.authorizationCodes ?? {},
        refreshTokens: parsed.refreshTokens ?? {},
      };
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
    }
    this.loaded = true;
    await this.cleanup();
  }

  private async save(): Promise<void> {
    this.writeQueue = this.writeQueue.then(async () => {
      const temporaryPath = `${statePath}.${process.pid}.tmp`;
      await writeFile(temporaryPath, JSON.stringify(this.state, null, 2), { encoding: "utf8", mode: 0o600 });
      await rename(temporaryPath, statePath);
    });
    return this.writeQueue;
  }

  private async cleanup(): Promise<void> {
    const now = nowSeconds();
    for (const [hash, code] of Object.entries(this.state.authorizationCodes)) {
      if (code.expiresAt <= now) delete this.state.authorizationCodes[hash];
    }
    for (const [hash, token] of Object.entries(this.state.refreshTokens)) {
      if (token.expiresAt <= now) delete this.state.refreshTokens[hash];
    }
    await this.save();
  }

  async registerClient(input: {
    redirectUris: string[];
    clientName?: string;
    grantTypes?: string[];
    responseTypes?: string[];
    tokenEndpointAuthMethod?: string;
  }): Promise<OAuthClient> {
    await this.ensureLoaded();
    if (!Array.isArray(input.redirectUris) || input.redirectUris.length === 0 || !input.redirectUris.every(isAllowedRedirectUri)) {
      throw new OAuthError("invalid_redirect_uri", "redirect_uris debe contener URLs HTTPS válidas (localhost HTTP permitido)");
    }
    const grantTypes = input.grantTypes ?? ["authorization_code", "refresh_token"];
    const responseTypes = input.responseTypes ?? ["code"];
    if (!grantTypes.every((grant) => ["authorization_code", "refresh_token"].includes(grant))) {
      throw new OAuthError("invalid_client_metadata", "grant_types no soportado");
    }
    if (!responseTypes.every((responseType) => responseType === "code") || !responseTypes.includes("code")) {
      throw new OAuthError("invalid_client_metadata", "response_types debe incluir solo code");
    }
    if ((input.tokenEndpointAuthMethod ?? "none") !== "none") {
      throw new OAuthError("invalid_client_metadata", "Solo se admite token_endpoint_auth_method=none");
    }

    const client: OAuthClient = {
      clientId: randomToken("client"),
      clientName: input.clientName?.slice(0, 200),
      redirectUris: [...new Set(input.redirectUris)],
      grantTypes: [...new Set(grantTypes)],
      responseTypes: ["code"],
      tokenEndpointAuthMethod: "none",
      issuedAt: nowSeconds(),
    };
    this.state.clients[client.clientId] = client;
    await this.save();
    return client;
  }

  async getClient(clientId: string): Promise<OAuthClient> {
    await this.ensureLoaded();
    const client = this.state.clients[clientId];
    if (!client) throw new OAuthError("invalid_client", "client_id no registrado");
    return client;
  }

  async createAuthorizationCode(input: Omit<AuthorizationCode, "expiresAt">): Promise<string> {
    await this.ensureLoaded();
    const rawCode = randomToken("ac");
    this.state.authorizationCodes[sha256(rawCode)] = { ...input, expiresAt: nowSeconds() + 300 };
    await this.save();
    return rawCode;
  }

  async consumeAuthorizationCode(rawCode: string): Promise<AuthorizationCode> {
    await this.ensureLoaded();
    const hash = sha256(rawCode);
    const code = this.state.authorizationCodes[hash];
    if (!code || code.expiresAt <= nowSeconds()) {
      if (code) delete this.state.authorizationCodes[hash];
      await this.save();
      throw new OAuthError("invalid_grant", "Authorization code inválido, usado o expirado");
    }
    delete this.state.authorizationCodes[hash];
    await this.save();
    return code;
  }

  async createRefreshToken(input: Omit<RefreshToken, "expiresAt">): Promise<string> {
    await this.ensureLoaded();
    const rawToken = randomToken("rt");
    this.state.refreshTokens[sha256(rawToken)] = {
      ...input,
      expiresAt: nowSeconds() + config.oauthRefreshTokenTtlSeconds,
    };
    await this.save();
    return rawToken;
  }

  async consumeRefreshToken(rawToken: string): Promise<RefreshToken> {
    await this.ensureLoaded();
    const hash = sha256(rawToken);
    const token = this.state.refreshTokens[hash];
    if (!token || token.expiresAt <= nowSeconds()) {
      if (token) delete this.state.refreshTokens[hash];
      await this.save();
      throw new OAuthError("invalid_grant", "Refresh token inválido, usado o expirado");
    }
    delete this.state.refreshTokens[hash];
    await this.save();
    return token;
  }
}

const store = new PersistentOAuthStore();

export function protectedResourceMetadata(): Record<string, unknown> {
  return {
    resource: config.mcpResourceUrl,
    authorization_servers: [config.oauthIssuer],
    scopes_supported: [...config.oauthAllowedScopes],
    bearer_methods_supported: ["header"],
  };
}

export function authorizationServerMetadata(): Record<string, unknown> {
  return {
    issuer: config.oauthIssuer,
    authorization_endpoint: `${config.publicBaseUrl}/authorize`,
    token_endpoint: `${config.publicBaseUrl}/token`,
    registration_endpoint: `${config.publicBaseUrl}/register`,
    response_types_supported: ["code"],
    grant_types_supported: ["authorization_code", "refresh_token"],
    code_challenge_methods_supported: ["S256"],
    scopes_supported: [...config.oauthAllowedScopes],
    token_endpoint_auth_methods_supported: ["none"],
    authorization_response_iss_parameter_supported: true,
  };
}

export function validateAuthorizationRequest(input: Record<string, unknown>): {
  client: OAuthClient;
  redirectUri: string;
  scope: string;
  state?: string;
  codeChallenge: string;
  resource: string;
} {
  const responseType = stringValue(input.response_type);
  const clientId = stringValue(input.client_id);
  const redirectUri = stringValue(input.redirect_uri);
  const codeChallenge = stringValue(input.code_challenge);
  const method = stringValue(input.code_challenge_method);
  if (responseType !== "code") throw new OAuthError("unsupported_response_type", "response_type debe ser code");
  if (!clientId || !redirectUri) throw new OAuthError("invalid_request", "client_id y redirect_uri son obligatorios");
  if (!codeChallenge || method !== "S256") throw new OAuthError("invalid_request", "PKCE S256 es obligatorio");
  if (!/^[A-Za-z0-9_-]{43,128}$/.test(codeChallenge)) throw new OAuthError("invalid_request", "code_challenge S256 no válido");
  const resource = assertResource(stringValue(input.resource));
  const scope = normalizeScope(stringValue(input.scope));
  return {
    client: { clientId, clientName: undefined, redirectUris: [], grantTypes: [], responseTypes: [], tokenEndpointAuthMethod: "none", issuedAt: 0 },
    redirectUri,
    scope,
    state: stringValue(input.state),
    codeChallenge,
    resource,
  };
}

export async function resolveAuthorizationRequest(input: Record<string, unknown>) {
  const request = validateAuthorizationRequest(input);
  const client = await store.getClient(request.client.clientId);
  if (!client.redirectUris.includes(request.redirectUri)) throw new OAuthError("invalid_request", "redirect_uri no coincide con el cliente");
  if (!client.responseTypes.includes("code") || !client.grantTypes.includes("authorization_code")) {
    throw new OAuthError("unauthorized_client", "El cliente no admite authorization_code");
  }
  return { ...request, client };
}

export async function registerClient(input: Parameters<PersistentOAuthStore["registerClient"]>[0]): Promise<OAuthClient> {
  return store.registerClient(input);
}

export async function issueAuthorizationCode(input: {
  clientId: string;
  redirectUri: string;
  scope: string;
  codeChallenge: string;
  resource: string;
}): Promise<string> {
  return store.createAuthorizationCode(input);
}

export async function exchangeAuthorizationCode(input: {
  code: string;
  redirectUri: string;
  clientId: string;
  codeVerifier: string;
  resource?: string;
}) {
  if (!input.code || !input.redirectUri || !input.clientId || !input.codeVerifier) {
    throw new OAuthError("invalid_request", "code, redirect_uri, client_id y code_verifier son obligatorios");
  }
  const code = await store.consumeAuthorizationCode(input.code);
  if (code.clientId !== input.clientId || code.redirectUri !== input.redirectUri || code.resource !== assertResource(input.resource)) {
    throw new OAuthError("invalid_grant", "El authorization code no coincide con la solicitud");
  }
  if (!equalText(sha256(input.codeVerifier), code.codeChallenge)) {
    throw new OAuthError("invalid_grant", "PKCE code_verifier inválido");
  }
  return issueTokenSet(code.clientId, code.scope, code.resource);
}

export async function exchangeRefreshToken(input: { refreshToken: string; clientId: string; resource?: string }) {
  if (!input.refreshToken || !input.clientId) throw new OAuthError("invalid_request", "refresh_token y client_id son obligatorios");
  const token = await store.consumeRefreshToken(input.refreshToken);
  if (token.clientId !== input.clientId || token.resource !== assertResource(input.resource)) {
    throw new OAuthError("invalid_grant", "Refresh token no coincide con la solicitud");
  }
  return issueTokenSet(token.clientId, token.scope, token.resource);
}

async function issueTokenSet(clientId: string, scope: string, resource: string) {
  const issuedAt = nowSeconds();
  const claims: AccessTokenClaims = {
    iss: config.oauthIssuer,
    sub: "alchify-admin",
    aud: resource,
    iat: issuedAt,
    exp: issuedAt + config.oauthAccessTokenTtlSeconds,
    scope,
    client_id: clientId,
  };
  const accessToken = signJwt(claims);
  const refreshToken = await store.createRefreshToken({ clientId, scope, resource });
  return {
    access_token: accessToken,
    refresh_token: refreshToken,
    token_type: "Bearer",
    expires_in: config.oauthAccessTokenTtlSeconds,
    scope,
  };
}

export function signJwt(claims: AccessTokenClaims): string {
  const header = base64UrlJson({ alg: "HS256", typ: "JWT" });
  const payload = base64UrlJson(claims);
  return `${header}.${payload}.${sign(`${header}.${payload}`)}`;
}

export function verifyAccessToken(token: string): AccessTokenClaims {
  const [headerPart, payloadPart, signature] = token.split(".");
  if (!headerPart || !payloadPart || !signature || token.split(".").length !== 3) throw new OAuthError("invalid_token", "Access token malformado", 401);
  const header = decodeJsonSegment<{ alg?: string; typ?: string }>(headerPart);
  if (header.alg !== "HS256" || header.typ !== "JWT" || !equalText(sign(`${headerPart}.${payloadPart}`), signature)) {
    throw new OAuthError("invalid_token", "Firma de access token inválida", 401);
  }
  const claims = decodeJsonSegment<AccessTokenClaims>(payloadPart);
  if (
    claims.iss !== config.oauthIssuer ||
    claims.aud !== config.mcpResourceUrl ||
    !Number.isInteger(claims.exp) ||
    claims.exp <= nowSeconds() ||
    !hasScope(claims.scope ?? "", "mcp:tools") ||
    !claims.client_id
  ) {
    throw new OAuthError("invalid_token", "Claims de access token inválidos", 401);
  }
  return claims;
}

export function createAdminSession(): string {
  const now = nowSeconds();
  return signJwt({
    iss: config.oauthIssuer,
    sub: "oauth-admin",
    aud: "alchify-mcp-authorize",
    iat: now,
    exp: now + 15 * 60,
    scope: "admin",
    client_id: "oauth-admin",
  });
}

export function verifyAdminSession(token: string | undefined): boolean {
  if (!token) return false;
  try {
    const [headerPart, payloadPart, signature] = token.split(".");
    if (!headerPart || !payloadPart || !signature || !equalText(sign(`${headerPart}.${payloadPart}`), signature)) return false;
    const claims = decodeJsonSegment<AccessTokenClaims>(payloadPart);
    return claims.iss === config.oauthIssuer && claims.aud === "alchify-mcp-authorize" && claims.sub === "oauth-admin" && claims.exp > nowSeconds();
  } catch {
    return false;
  }
}

export function verifyAdminPassword(password: string | undefined): boolean {
  return password !== undefined && password.length > 0 && equalText(password, config.oauthAdminPassword);
}

export function stringValue(value: unknown): string | undefined {
  return typeof value === "string" && value.length > 0 ? value : undefined;
}
