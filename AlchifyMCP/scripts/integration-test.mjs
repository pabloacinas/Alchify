import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { createHash, randomBytes } from "node:crypto";
import { readFile } from "node:fs/promises";

function envFile(text) {
  return Object.fromEntries(text.split(/\r?\n/).flatMap((line) => {
    const match = line.match(/^([A-Z0-9_]+)=(.*)$/);
    return match ? [[match[1], match[2]]] : [];
  }));
}

async function oauthAccessToken() {
  if (process.env.MCP_ACCESS_TOKEN) return process.env.MCP_ACCESS_TOKEN;
  const settings = { ...envFile(await readFile(new URL("../.env", import.meta.url), "utf8")), ...process.env };
  const baseUrl = (process.env.MCP_OAUTH_BASE_URL ?? "http://localhost:8080").replace(/\/$/, "");
  const publicBaseUrl = settings.PUBLIC_BASE_URL.replace(/\/$/, "");
  const resource = `${publicBaseUrl}/mcp`;
  const redirectUri = "https://integration-test.example/callback";
  const registrationResponse = await fetch(`${baseUrl}/register`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ redirect_uris: [redirectUri], client_name: "Alchify MCP tool integration test", grant_types: ["authorization_code", "refresh_token"], response_types: ["code"], token_endpoint_auth_method: "none" }),
  });
  const registration = await registrationResponse.json();
  if (!registrationResponse.ok) throw new Error(`No se pudo registrar cliente OAuth: ${registration.error}`);
  const verifier = randomBytes(48).toString("base64url");
  const params = new URLSearchParams({
    response_type: "code",
    client_id: registration.client_id,
    redirect_uri: redirectUri,
    scope: "mcp:tools offline_access",
    state: "integration-test",
    code_challenge: createHash("sha256").update(verifier).digest("base64url"),
    code_challenge_method: "S256",
    resource,
  });
  await fetch(`${baseUrl}/authorize?${params}`, { redirect: "manual" });
  const loggedIn = await fetch(`${baseUrl}/authorize`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ ...Object.fromEntries(params), action: "login", password: settings.OAUTH_ADMIN_PASSWORD }),
  });
  const cookie = (typeof loggedIn.headers.getSetCookie === "function" ? loggedIn.headers.getSetCookie()[0] : loggedIn.headers.get("set-cookie"))?.split(";", 1)[0];
  if (!loggedIn.ok || !cookie) throw new Error("No se pudo autenticar la sesión OAuth de pruebas");
  const approved = await fetch(`${baseUrl}/authorize`, {
    method: "POST",
    redirect: "manual",
    headers: { "content-type": "application/x-www-form-urlencoded", cookie },
    body: new URLSearchParams({ ...Object.fromEntries(params), action: "approve" }),
  });
  const code = new URL(approved.headers.get("location")).searchParams.get("code");
  if (!code) throw new Error("No se recibió authorization code para prueba de herramientas");
  const tokenResponse = await fetch(`${baseUrl}/token`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ grant_type: "authorization_code", code, redirect_uri: redirectUri, client_id: registration.client_id, code_verifier: verifier, resource }),
  });
  const token = await tokenResponse.json();
  if (!tokenResponse.ok) throw new Error(`No se pudo intercambiar token OAuth: ${token.error}`);
  return token.access_token;
}

const accessToken = await oauthAccessToken();

const transport = new StreamableHTTPClientTransport(new URL(process.env.MCP_URL ?? "http://localhost:8080/mcp"), {
  requestInit: { headers: { Authorization: `Bearer ${accessToken}` } },
});
const client = new Client({ name: "alchify-mcp-integration-test", version: "0.1.0" });

function textContent(result) {
  return result.content?.find((item) => item.type === "text")?.text ?? "";
}

async function call(name, args = {}) {
  const result = await client.callTool({ name, arguments: args });
  return { isError: result.isError === true, text: textContent(result), content: result.content };
}

try {
  await client.connect(transport);
  const tools = await client.listTools();
  console.log(JSON.stringify({ test: "mcp_connect", ok: true, toolCount: tools.tools.length }));

  const opened = await call("browser_open", { url: "https://app.alchify.co" });
  console.log(JSON.stringify({ test: "browser_open", ok: !opened.isError, result: opened.text.slice(0, 1000) }));

  const waited = await call("browser_wait", { text: "Acceso de sala", timeoutMs: 30_000 });
  console.log(JSON.stringify({ test: "browser_wait_login", ok: !waited.isError, result: waited.text.slice(0, 1000) }));

  const page = await call("browser_get_page");
  let pageSummary = page.text;
  try {
    const parsed = JSON.parse(page.text);
    pageSummary = JSON.stringify({ url: parsed.url, title: parsed.title, visibleText: parsed.visibleText?.slice(0, 1000) });
  } catch {}
  console.log(JSON.stringify({ test: "browser_get_page", ok: !page.isError, result: pageSummary }));

  const screenshot = await call("browser_screenshot");
  const image = screenshot.content?.find((item) => item.type === "image");
  console.log(JSON.stringify({
    test: "browser_screenshot",
    ok: !screenshot.isError && Boolean(image),
    result: screenshot.text,
    imageBytesApprox: image?.data ? Math.floor(image.data.length * 0.75) : 0,
  }));

  const gitStatus = await call("terminal_run", { command: "git", args: ["status", "--short"], cwd: "." });
  let gitOk = !gitStatus.isError;
  try {
    gitOk &&= JSON.parse(gitStatus.text).exitCode === 0;
  } catch {
    gitOk = false;
  }
  console.log(JSON.stringify({ test: "terminal_git_status", ok: gitOk, result: gitStatus.text.slice(0, 4000) }));

  const bash = await call("terminal_run", { command: "bash", args: ["-lc", "echo unsafe"], cwd: "." });
  console.log(JSON.stringify({ test: "reject_bash", ok: bash.isError, result: bash.text.slice(0, 1000) }));

  const traversal = await call("file_read", { path: "../../etc/passwd" });
  console.log(JSON.stringify({ test: "reject_traversal", ok: traversal.isError, result: traversal.text.slice(0, 1000) }));

  const google = await call("browser_open", { url: "https://google.com" });
  console.log(JSON.stringify({ test: "reject_google", ok: google.isError, result: google.text.slice(0, 1000) }));
} finally {
  await client.close();
}
