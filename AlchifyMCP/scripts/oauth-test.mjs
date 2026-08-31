import { createHash, createHmac, randomBytes } from "node:crypto";
import { readFile } from "node:fs/promises";

function envFile(text) {
  return Object.fromEntries(text.split(/\r?\n/).flatMap((line) => {
    const match = line.match(/^([A-Z0-9_]+)=(.*)$/);
    return match ? [[match[1], match[2]]] : [];
  }));
}

const settings = { ...envFile(await readFile(new URL("../.env", import.meta.url), "utf8")), ...process.env };
const baseUrl = (settings.OAUTH_TEST_BASE_URL ?? "http://localhost:8080").replace(/\/$/, "");
const publicBaseUrl = settings.PUBLIC_BASE_URL?.replace(/\/$/, "");
if (!publicBaseUrl || !settings.OAUTH_SIGNING_SECRET || !settings.OAUTH_ADMIN_PASSWORD) throw new Error("Faltan variables OAuth de .env");

const resource = `${publicBaseUrl}/mcp`;
const metadataUrl = `${publicBaseUrl}/.well-known/oauth-protected-resource/mcp`;
const results = [];

function check(condition, name, detail = "") {
  if (!condition) throw new Error(`${name}: ${detail}`);
  results.push(name);
}

async function request(path, options = {}) {
  return fetch(`${baseUrl}${path}`, { redirect: "manual", headers: { "ngrok-skip-browser-warning": "1", ...(options.headers ?? {}) }, ...options });
}

async function json(response) {
  const body = await response.json();
  return body;
}

function pkceChallenge(verifier) {
  return createHash("sha256").update(verifier).digest("base64url");
}

function makeVerifier() {
  return randomBytes(48).toString("base64url");
}

function form(values) {
  return new URLSearchParams(Object.entries(values).filter(([, value]) => value !== undefined).map(([key, value]) => [key, String(value)])).toString();
}

function cookieFrom(response) {
  const value = typeof response.headers.getSetCookie === "function" ? response.headers.getSetCookie()[0] : response.headers.get("set-cookie");
  if (!value) throw new Error("No se recibió cookie de administrador");
  return value.split(";", 1)[0];
}

function signedWrongAudienceToken() {
  const now = Math.floor(Date.now() / 1000);
  const header = Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })).toString("base64url");
  const payload = Buffer.from(JSON.stringify({ iss: settings.OAUTH_ISSUER || publicBaseUrl, sub: "test", aud: "https://invalid.example/mcp", iat: now, exp: now + 300, scope: "mcp:tools", client_id: "test" })).toString("base64url");
  const signature = createHmac("sha256", settings.OAUTH_SIGNING_SECRET).update(`${header}.${payload}`).digest("base64url");
  return `${header}.${payload}.${signature}`;
}

async function authorizationCode(clientId, redirectUri, verifier, state = "oauth-test-state") {
  const params = {
    response_type: "code",
    client_id: clientId,
    redirect_uri: redirectUri,
    scope: "mcp:tools offline_access",
    state,
    code_challenge: pkceChallenge(verifier),
    code_challenge_method: "S256",
    resource,
  };
  const initial = await request(`/authorize?${form(params)}`);
  check(initial.status === 200, "authorization request accepted", `status=${initial.status}`);
  const loggedIn = await request("/authorize", {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: form({ ...params, action: "login", password: settings.OAUTH_ADMIN_PASSWORD }),
  });
  check(loggedIn.status === 200, "admin password accepted", `status=${loggedIn.status}`);
  const cookie = cookieFrom(loggedIn);
  const approved = await request("/authorize", {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded", cookie },
    body: form({ ...params, action: "approve" }),
  });
  check(approved.status === 302, "authorization code redirect", `status=${approved.status}`);
  const location = approved.headers.get("location");
  const redirect = new URL(location);
  check(redirect.searchParams.get("state") === state, "authorization state echoed");
  check(redirect.searchParams.get("iss") === (settings.OAUTH_ISSUER || publicBaseUrl), "authorization issuer echoed");
  const code = redirect.searchParams.get("code");
  if (!code) throw new Error("No se recibió authorization code");
  return code;
}

async function token(body) {
  const response = await request("/token", { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded" }, body: form(body) });
  return { response, body: await json(response) };
}

const authorizationMetadataResponse = await request("/.well-known/oauth-authorization-server");
const authorizationMetadata = await json(authorizationMetadataResponse);
check(authorizationMetadataResponse.status === 200, "authorization metadata status");
check(authorizationMetadata.issuer === (settings.OAUTH_ISSUER || publicBaseUrl), "authorization metadata issuer");
check(authorizationMetadata.authorization_endpoint === `${publicBaseUrl}/authorize`, "authorization endpoint");
check(authorizationMetadata.token_endpoint === `${publicBaseUrl}/token`, "token endpoint");
check(authorizationMetadata.registration_endpoint === `${publicBaseUrl}/register`, "registration endpoint");
check(authorizationMetadata.scopes_supported.includes("offline_access"), "offline_access announced");
check(authorizationMetadata.code_challenge_methods_supported.includes("S256"), "PKCE S256 announced");

const resourceMetadataResponse = await request("/.well-known/oauth-protected-resource/mcp");
const resourceMetadata = await json(resourceMetadataResponse);
check(resourceMetadataResponse.status === 200, "protected resource metadata status");
check(resourceMetadata.resource === resource, "protected resource correct");
check(resourceMetadata.authorization_servers.includes(settings.OAUTH_ISSUER || publicBaseUrl), "authorization server correct");

const unauthenticatedMcp = await request("/mcp", { method: "POST", headers: { "content-type": "application/json" }, body: "{}" });
check(unauthenticatedMcp.status === 401, "MCP unauthenticated status");
check(unauthenticatedMcp.headers.get("www-authenticate")?.includes(`resource_metadata="${metadataUrl}"`), "MCP resource_metadata challenge");

const registrationResponse = await request("/register", {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ redirect_uris: ["https://oauth-test.example/callback"], client_name: "Alchify OAuth integration test", grant_types: ["authorization_code", "refresh_token"], response_types: ["code"], token_endpoint_auth_method: "none" }),
});
const registration = await json(registrationResponse);
check(registrationResponse.status === 201 && typeof registration.client_id === "string", "dynamic client registration");

const missingPkce = await request(`/authorize?${form({ response_type: "code", client_id: registration.client_id, redirect_uri: "https://oauth-test.example/callback", scope: "mcp:tools" })}`);
check(missingPkce.status === 400, "PKCE missing rejected");

const redirectUri = "https://oauth-test.example/callback";
const badVerifier = makeVerifier();
const badCode = await authorizationCode(registration.client_id, redirectUri, badVerifier, "wrong-verifier");
const wrongVerifier = await token({ grant_type: "authorization_code", code: badCode, redirect_uri: redirectUri, client_id: registration.client_id, code_verifier: makeVerifier(), resource });
check(wrongVerifier.response.status === 400 && wrongVerifier.body.error === "invalid_grant", "wrong verifier rejected");

const verifier = makeVerifier();
const code = await authorizationCode(registration.client_id, redirectUri, verifier);
const exchanged = await token({ grant_type: "authorization_code", code, redirect_uri: redirectUri, client_id: registration.client_id, code_verifier: verifier, resource });
check(exchanged.response.status === 200 && exchanged.body.access_token && exchanged.body.refresh_token, "authorization code exchange");
check(exchanged.body.scope.includes("offline_access"), "offline_access granted");

const reusedCode = await token({ grant_type: "authorization_code", code, redirect_uri: redirectUri, client_id: registration.client_id, code_verifier: verifier, resource });
check(reusedCode.response.status === 400 && reusedCode.body.error === "invalid_grant", "authorization code reuse rejected");

const authenticatedMcp = await request("/mcp", {
  method: "POST",
  headers: { authorization: `Bearer ${exchanged.body.access_token}`, "content-type": "application/json", accept: "application/json, text/event-stream" },
  body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "oauth-test", version: "1.0" } } }),
});
check(authenticatedMcp.status === 200, "MCP authenticated access token");

const wrongAudienceMcp = await request("/mcp", { method: "POST", headers: { authorization: `Bearer ${signedWrongAudienceToken()}`, "content-type": "application/json" }, body: "{}" });
check(wrongAudienceMcp.status === 401, "wrong audience rejected");

const refreshed = await token({ grant_type: "refresh_token", refresh_token: exchanged.body.refresh_token, client_id: registration.client_id, resource });
check(refreshed.response.status === 200 && refreshed.body.access_token && refreshed.body.refresh_token && refreshed.body.refresh_token !== exchanged.body.refresh_token, "refresh token rotation");
const reusedRefresh = await token({ grant_type: "refresh_token", refresh_token: exchanged.body.refresh_token, client_id: registration.client_id, resource });
check(reusedRefresh.response.status === 400 && reusedRefresh.body.error === "invalid_grant", "old refresh token rejected");

console.log(JSON.stringify({ ok: true, baseUrl, publicBaseUrl, checks: results }, null, 2));
