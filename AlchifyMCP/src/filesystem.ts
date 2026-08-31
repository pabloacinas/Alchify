import { mkdir, readFile, readdir, stat, writeFile } from "node:fs/promises";
import path from "node:path";
import { resolveWorkspacePath } from "./security.js";

const MAX_READ_BYTES = 2 * 1024 * 1024;
const MAX_SEARCH_FILE_BYTES = 1024 * 1024;
const MAX_SEARCH_RESULTS = 200;

export async function fileRead(relativePath: string): Promise<string> {
  const target = await resolveWorkspacePath(relativePath, true);
  const info = await stat(target);
  if (!info.isFile()) throw new Error("La ruta no es un archivo");
  if (info.size > MAX_READ_BYTES) throw new Error(`Archivo demasiado grande (máximo ${MAX_READ_BYTES} bytes)`);
  return readFile(target, "utf8");
}

export async function fileWrite(relativePath: string, content: string): Promise<{ path: string; bytes: number }> {
  const target = await resolveWorkspacePath(relativePath);
  const parent = await resolveWorkspacePath(path.dirname(relativePath));
  await mkdir(parent, { recursive: true });
  await resolveWorkspacePath(parent, true);
  await writeFile(target, content, { encoding: "utf8", flag: "w" });
  return { path: relativePath, bytes: Buffer.byteLength(content) };
}

export async function fileList(relativePath = "."): Promise<Array<{ name: string; type: string; size: number }>> {
  const target = await resolveWorkspacePath(relativePath, true);
  const entries = await readdir(target, { withFileTypes: true });
  return Promise.all(
    entries.map(async (entry) => {
      const entryPath = path.join(target, entry.name);
      const info = await stat(entryPath);
      return {
        name: entry.name,
        type: entry.isDirectory() ? "directory" : entry.isFile() ? "file" : entry.isSymbolicLink() ? "symlink" : "other",
        size: info.size,
      };
    }),
  );
}

export async function fileSearch(query: string, relativePath = "."): Promise<Array<{ path: string; line: number; text: string }>> {
  if (!query) throw new Error("query no puede estar vacío");
  const root = await resolveWorkspacePath(relativePath, true);
  const needle = query.toLowerCase();
  const results: Array<{ path: string; line: number; text: string }> = [];
  const ignoredDirectories = new Set([".git", "node_modules", "dist"]);

  async function walk(directory: string): Promise<void> {
    if (results.length >= MAX_SEARCH_RESULTS) return;
    const entries = await readdir(directory, { withFileTypes: true });
    for (const entry of entries) {
      if (results.length >= MAX_SEARCH_RESULTS) return;
      const absolute = path.join(directory, entry.name);
      await resolveWorkspacePath(absolute, true);
      if (entry.isDirectory()) {
        if (!ignoredDirectories.has(entry.name)) await walk(absolute);
        continue;
      }
      if (!entry.isFile()) continue;
      const info = await stat(absolute);
      if (info.size > MAX_SEARCH_FILE_BYTES) continue;
      const buffer = await readFile(absolute);
      if (buffer.includes(0)) continue;
      const lines = buffer.toString("utf8").split(/\r?\n/);
      lines.forEach((line, index) => {
        if (results.length < MAX_SEARCH_RESULTS && line.toLowerCase().includes(needle)) {
          results.push({
            path: path.relative(awaitedWorkspaceRoot, absolute).replaceAll(path.sep, "/"),
            line: index + 1,
            text: line.slice(0, 500),
          });
        }
      });
    }
  }

  const awaitedWorkspaceRoot = await resolveWorkspacePath(".", true);
  await walk(root);
  return results;
}
