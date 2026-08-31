import { constants } from "node:fs";
import { access, lstat, realpath } from "node:fs/promises";
import path from "node:path";
import { config } from "./config.js";

function isInside(root: string, candidate: string): boolean {
  const relative = path.relative(root, candidate);
  return relative === "" || (!relative.startsWith("..") && !path.isAbsolute(relative));
}

async function nearestExistingAncestor(candidate: string): Promise<string> {
  let current = candidate;
  while (true) {
    try {
      await lstat(current);
      return current;
    } catch (error) {
      const code = (error as NodeJS.ErrnoException).code;
      if (code !== "ENOENT") throw error;
      const parent = path.dirname(current);
      if (parent === current) throw error;
      current = parent;
    }
  }
}

export async function resolveWorkspacePath(inputPath = ".", mustExist = false): Promise<string> {
  if (inputPath.includes("\0")) throw new Error("La ruta contiene caracteres no permitidos");

  const workspace = config.allowedWorkspace;
  const candidate = path.resolve(workspace, inputPath);
  if (!isInside(workspace, candidate)) {
    throw new Error("Ruta rechazada: debe permanecer dentro de ALLOWED_WORKSPACE");
  }

  const realWorkspace = await realpath(workspace);
  const ancestor = await nearestExistingAncestor(candidate);
  const realAncestor = await realpath(ancestor);
  if (!isInside(realWorkspace, realAncestor)) {
    throw new Error("Ruta rechazada: el destino atraviesa un enlace simbólico fuera del workspace");
  }

  if (mustExist) {
    await access(candidate, constants.F_OK);
    const realCandidate = await realpath(candidate);
    if (!isInside(realWorkspace, realCandidate)) {
      throw new Error("Ruta rechazada: el destino real está fuera del workspace");
    }
  }

  return candidate;
}

export function validateBrowserUrl(rawUrl: string): URL {
  let url: URL;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new Error("URL no válida");
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("Solo se permiten URLs HTTP o HTTPS");
  }
  if (url.username || url.password) {
    throw new Error("No se permiten credenciales embebidas en la URL");
  }
  if (!config.allowedBrowserHosts.has(url.hostname.toLowerCase())) {
    throw new Error(`Host de navegador no permitido: ${url.hostname}`);
  }
  return url;
}

export function isAuthorized(header: string | undefined): boolean {
  if (!config.mcpSecret || !header?.startsWith("Bearer ")) return false;
  const token = header.slice("Bearer ".length);
  if (token.length !== config.mcpSecret.length) return false;

  let difference = 0;
  for (let index = 0; index < token.length; index += 1) {
    difference |= token.charCodeAt(index) ^ config.mcpSecret.charCodeAt(index);
  }
  return difference === 0;
}
