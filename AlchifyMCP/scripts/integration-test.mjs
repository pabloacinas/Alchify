import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

const secret = process.env.MCP_SECRET;
if (!secret) throw new Error("Define MCP_SECRET para ejecutar esta prueba");

const transport = new StreamableHTTPClientTransport(new URL(process.env.MCP_URL ?? "http://localhost:8080/mcp"), {
  requestInit: { headers: { Authorization: `Bearer ${secret}` } },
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
