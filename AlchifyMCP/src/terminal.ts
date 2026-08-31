import { randomUUID } from "node:crypto";
import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";
import { config } from "./config.js";
import { resolveWorkspacePath } from "./security.js";

export interface ShellResult {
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

interface LimitedBuffer {
  chunks: Buffer[];
  bytes: number;
  truncated: boolean;
}

interface ShellSession {
  id: string;
  cwd: string;
  child: ChildProcessWithoutNullStreams;
  stdout: LimitedBuffer;
  stderr: LimitedBuffer;
  exitCode: number | null;
  signal: NodeJS.Signals | null;
  closed: boolean;
  lifetimeTimer?: NodeJS.Timeout;
}

export interface ShellSessionSnapshot {
  sessionId: string;
  cwd: string;
  running: boolean;
  exitCode: number | null;
  signal: NodeJS.Signals | null;
  stdout: string;
  stderr: string;
  stdoutTruncated: boolean;
  stderrTruncated: boolean;
}

const sessions = new Map<string, ShellSession>();

function createLimitedBuffer(): LimitedBuffer {
  return { chunks: [], bytes: 0, truncated: false };
}

function appendLimited(buffer: LimitedBuffer, chunk: Buffer): void {
  const remaining = config.maxCommandOutputBytes - buffer.bytes;
  if (remaining <= 0) {
    buffer.truncated = true;
    return;
  }
  if (chunk.length <= remaining) {
    buffer.chunks.push(chunk);
    buffer.bytes += chunk.length;
    return;
  }
  buffer.chunks.push(chunk.subarray(0, remaining));
  buffer.bytes = config.maxCommandOutputBytes;
  buffer.truncated = true;
}

function takeBuffer(buffer: LimitedBuffer): { text: string; truncated: boolean } {
  const result = { text: Buffer.concat(buffer.chunks).toString("utf8"), truncated: buffer.truncated };
  buffer.chunks = [];
  buffer.bytes = 0;
  buffer.truncated = false;
  return result;
}

function shellEnvironment(): NodeJS.ProcessEnv {
  const environment = { ...process.env };
  // Las herramientas no necesitan conocer secretos del servicio OAuth.
  delete environment.MCP_SECRET;
  delete environment.NGROK_AUTHTOKEN;
  delete environment.OAUTH_SIGNING_SECRET;
  delete environment.OAUTH_ADMIN_PASSWORD;
  // El bind mount puede pertenecer a otro UID en el host; Git debe aceptar
  // explícitamente el único workspace ya validado por este servidor.
  environment.GIT_CONFIG_COUNT = "1";
  environment.GIT_CONFIG_KEY_0 = "safe.directory";
  environment.GIT_CONFIG_VALUE_0 = config.allowedWorkspace;
  return environment;
}

function timeoutFor(value: number | undefined): number {
  if (value === undefined) return config.commandTimeoutMs;
  if (!Number.isSafeInteger(value) || value <= 0) throw new Error("timeout_ms debe ser un entero positivo");
  return value;
}

function waitForClose(child: ChildProcessWithoutNullStreams): Promise<{ exitCode: number | null; signal: NodeJS.Signals | null }> {
  return new Promise((resolve) => child.once("close", (exitCode, signal) => resolve({ exitCode, signal })));
}

export async function shellExec(command: string, cwd = ".", timeoutMs?: number): Promise<ShellResult> {
  const resolvedCwd = await resolveWorkspacePath(cwd, true);
  const timeout = timeoutFor(timeoutMs);

  return new Promise((resolve, reject) => {
    const child = spawn("bash", ["-lc", command], {
      cwd: resolvedCwd,
      shell: false,
      windowsHide: true,
      env: shellEnvironment(),
      stdio: ["ignore", "pipe", "pipe"],
    });
    const stdout = createLimitedBuffer();
    const stderr = createLimitedBuffer();
    let timedOut = false;

    child.stdout.on("data", (data: Buffer) => appendLimited(stdout, data));
    child.stderr.on("data", (data: Buffer) => appendLimited(stderr, data));
    child.on("error", reject);

    const timer = setTimeout(() => {
      timedOut = true;
      child.kill("SIGKILL");
    }, timeout);

    child.on("close", (exitCode, signal) => {
      clearTimeout(timer);
      const capturedStdout = takeBuffer(stdout);
      const capturedStderr = takeBuffer(stderr);
      resolve({
        command,
        cwd: resolvedCwd,
        exitCode,
        signal,
        timedOut,
        stdout: capturedStdout.text,
        stderr: capturedStderr.text,
        stdoutTruncated: capturedStdout.truncated,
        stderrTruncated: capturedStderr.truncated,
      });
    });
  });
}

function sessionOrThrow(sessionId: string): ShellSession {
  const session = sessions.get(sessionId);
  if (!session) throw new Error("Sesión shell no encontrada");
  return session;
}

export async function shellSessionStart(cwd = ".", timeoutMs?: number): Promise<{ sessionId: string; cwd: string }> {
  const resolvedCwd = await resolveWorkspacePath(cwd, true);
  const child = spawn("bash", ["--noprofile", "--norc"], {
    cwd: resolvedCwd,
    shell: false,
    windowsHide: true,
    env: { ...shellEnvironment(), PS1: "" },
    stdio: ["pipe", "pipe", "pipe"],
  });
  const session: ShellSession = {
    id: randomUUID(),
    cwd: resolvedCwd,
    child,
    stdout: createLimitedBuffer(),
    stderr: createLimitedBuffer(),
    exitCode: null,
    signal: null,
    closed: false,
  };
  sessions.set(session.id, session);
  child.stdout.on("data", (data: Buffer) => appendLimited(session.stdout, data));
  child.stderr.on("data", (data: Buffer) => appendLimited(session.stderr, data));
  child.on("error", (error) => appendLimited(session.stderr, Buffer.from(`${error.message}\n`)));
  child.on("close", (exitCode, signal) => {
    session.exitCode = exitCode;
    session.signal = signal;
    session.closed = true;
    if (session.lifetimeTimer) clearTimeout(session.lifetimeTimer);
  });

  if (timeoutMs !== undefined) {
    const timeout = timeoutFor(timeoutMs);
    session.lifetimeTimer = setTimeout(() => {
      if (!session.closed) child.kill("SIGKILL");
    }, timeout);
  }
  return { sessionId: session.id, cwd: resolvedCwd };
}

export function shellSessionWrite(sessionId: string, input: string): { sessionId: string; bytesWritten: number; running: boolean } {
  const session = sessionOrThrow(sessionId);
  if (session.closed || !session.child.stdin.writable) throw new Error("La sesión shell ya está cerrada");
  session.child.stdin.write(input);
  return { sessionId, bytesWritten: Buffer.byteLength(input), running: true };
}

export function shellSessionRead(sessionId: string): ShellSessionSnapshot {
  const session = sessionOrThrow(sessionId);
  const stdout = takeBuffer(session.stdout);
  const stderr = takeBuffer(session.stderr);
  return {
    sessionId,
    cwd: session.cwd,
    running: !session.closed,
    exitCode: session.exitCode,
    signal: session.signal,
    stdout: stdout.text,
    stderr: stderr.text,
    stdoutTruncated: stdout.truncated,
    stderrTruncated: stderr.truncated,
  };
}

export async function shellSessionClose(sessionId: string): Promise<ShellSessionSnapshot> {
  const session = sessionOrThrow(sessionId);
  if (!session.closed) {
    const closed = waitForClose(session.child);
    session.child.stdin.end("exit\n");
    const escalation = setTimeout(() => {
      if (!session.closed) session.child.kill("SIGKILL");
    }, 5_000);
    await closed;
    clearTimeout(escalation);
  }
  const snapshot = shellSessionRead(sessionId);
  sessions.delete(sessionId);
  return snapshot;
}
