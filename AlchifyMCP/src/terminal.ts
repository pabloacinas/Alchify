import { spawn } from "node:child_process";
import { config } from "./config.js";
import { resolveWorkspacePath } from "./security.js";

export interface TerminalResult {
  command: string;
  cwd: string;
  exitCode: number | null;
  signal: NodeJS.Signals | null;
  timedOut: boolean;
  stdout: string;
  stderr: string;
  stdoutTruncated: boolean;
  stderrTruncated: boolean;
}

function appendLimited(chunks: Buffer[], chunk: Buffer, currentBytes: number): { bytes: number; truncated: boolean } {
  const remaining = config.maxCommandOutputBytes - currentBytes;
  if (remaining <= 0) return { bytes: currentBytes, truncated: true };
  if (chunk.length <= remaining) {
    chunks.push(chunk);
    return { bytes: currentBytes + chunk.length, truncated: false };
  }
  chunks.push(chunk.subarray(0, remaining));
  return { bytes: config.maxCommandOutputBytes, truncated: true };
}

export async function terminalRun(command: string, args: string[] = [], cwd = "."): Promise<TerminalResult> {
  if (!config.allowedCommands.has(command)) {
    throw new Error(`Comando no permitido: ${command}`);
  }
  if (command.includes("/") || command.includes("\\")) {
    throw new Error("El comando debe ser un nombre de la allowlist, no una ruta");
  }

  const resolvedCwd = await resolveWorkspacePath(cwd, true);
  const environment = { ...process.env };
  delete environment.MCP_SECRET;
  delete environment.NGROK_AUTHTOKEN;
  if (command === "git") {
    environment.GIT_CONFIG_COUNT = "3";
    environment.GIT_CONFIG_KEY_0 = "safe.directory";
    environment.GIT_CONFIG_VALUE_0 = config.allowedWorkspace;
    environment.GIT_CONFIG_KEY_1 = "core.fileMode";
    environment.GIT_CONFIG_VALUE_1 = "false";
    environment.GIT_CONFIG_KEY_2 = "core.autocrlf";
    environment.GIT_CONFIG_VALUE_2 = "true";
  }

  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      cwd: resolvedCwd,
      shell: false,
      windowsHide: true,
      env: environment,
      stdio: ["ignore", "pipe", "pipe"],
    });
    const stdout: Buffer[] = [];
    const stderr: Buffer[] = [];
    let stdoutBytes = 0;
    let stderrBytes = 0;
    let stdoutTruncated = false;
    let stderrTruncated = false;
    let timedOut = false;

    child.stdout.on("data", (data: Buffer) => {
      const result = appendLimited(stdout, data, stdoutBytes);
      stdoutBytes = result.bytes;
      stdoutTruncated ||= result.truncated;
    });
    child.stderr.on("data", (data: Buffer) => {
      const result = appendLimited(stderr, data, stderrBytes);
      stderrBytes = result.bytes;
      stderrTruncated ||= result.truncated;
    });
    child.on("error", reject);

    const timer = setTimeout(() => {
      timedOut = true;
      child.kill("SIGKILL");
    }, config.commandTimeoutMs);

    child.on("close", (exitCode, signal) => {
      clearTimeout(timer);
      resolve({
        command: [command, ...args].join(" "),
        cwd: resolvedCwd,
        exitCode,
        signal,
        timedOut,
        stdout: Buffer.concat(stdout).toString("utf8"),
        stderr: Buffer.concat(stderr).toString("utf8"),
        stdoutTruncated,
        stderrTruncated,
      });
    });
  });
}
