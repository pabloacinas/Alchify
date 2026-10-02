import 'server-only';
import { getSession } from './auth';
import { CONFIGURATION_BODY_LIMIT } from '../lib/restaurant-configuration';

export class ConfigurationHttpError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

export async function authorizeConfigurationRequest(request: Request, mutation = false) {
  if (!(await getSession())) throw new ConfigurationHttpError('No autorizado.', 401);
  if (mutation) {
    const origin = request.headers.get('origin');
    if (!origin || origin !== new URL(request.url).origin) throw new ConfigurationHttpError('Origen de la petición no permitido.', 403);
  }
}

export async function boundedRequest(request: Request) {
  if (Number(request.headers.get('content-length')) > CONFIGURATION_BODY_LIMIT) throw new ConfigurationHttpError('La petición completa supera 4 MiB.', 413);
  const reader = request.body?.getReader();
  if (!reader) throw new ConfigurationHttpError('Falta el contenido de la petición.', 400);
  const chunks: Uint8Array[] = [];
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > CONFIGURATION_BODY_LIMIT) { await reader.cancel(); throw new ConfigurationHttpError('La petición completa supera 4 MiB.', 413); }
      chunks.push(value);
    }
  } finally { reader.releaseLock(); }
  return new Request(request.url, { method: request.method, headers: { 'content-type': request.headers.get('content-type') || '' }, body: Buffer.concat(chunks) });
}

export function configurationError(error: unknown) {
  const status = error instanceof ConfigurationHttpError ? error.status : 400;
  return Response.json({ error: error instanceof Error ? error.message : 'No se pudo completar la operación.' }, { status });
}
