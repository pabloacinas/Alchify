import 'server-only';

import { accessToken, resolveRestaurantCloudRun, type CloudRunServiceConfig } from './cloud-run';

type StorageObject = { generation: string; contentType?: string };

async function bucketForRestaurant(restaurantId: string, verifiedService?: CloudRunServiceConfig) {
  if (!/^[a-z0-9-]{1,64}$/.test(restaurantId)) throw new Error('Restaurante no válido.');
  const service = verifiedService ?? await resolveRestaurantCloudRun(restaurantId);
  if (!service.env.some((entry) => entry.name === 'RESTAURANT_ID' && entry.value === restaurantId)) throw new Error('El bucket no pertenece al servicio de este restaurante.');
  if (service.env.some((entry) => entry.name === 'RESTAURANT_ASSETS_DIR' && entry.value.trim())) throw new Error('El servicio usa RESTAURANT_ASSETS_DIR. Configura el bucket en Infraestructura antes de gestionar archivos desde el panel.');
  const bucket = service.env.find((entry) => entry.name === 'RESTAURANT_ASSETS_BUCKET')?.value;
  if (!bucket || !/^[a-z0-9][a-z0-9._-]{2,221}$/.test(bucket)) throw new Error('El restaurante no tiene un bucket de recursos configurado.');
  return bucket;
}

export class StorageRequestError extends Error { constructor(public status: number) { super(`Cloud Storage respondió ${status}.`); } }

async function storageRequest(url: string, init: RequestInit = {}) {
  const response = await fetch(url, {
    ...init,
    headers: { Authorization: `Bearer ${await accessToken()}`, ...(init.headers ?? {}) },
    cache: 'no-store',
  });
  if (!response.ok) {
    if (response.status === 412) throw new Error('El documento cambió. Recarga antes de guardar.');
    throw new StorageRequestError(response.status);
  }
  return response;
}

function objectUrl(bucket: string, path: string) {
  return `https://storage.googleapis.com/storage/v1/b/${encodeURIComponent(bucket)}/o/${encodeURIComponent(path)}`;
}

async function readObject(bucket: string, path: string) {
  const url = objectUrl(bucket, path);
  const metadata = await (await storageRequest(url)).json() as StorageObject;
  const bytes = Buffer.from(await (await storageRequest(`${url}?alt=media&generation=${encodeURIComponent(metadata.generation)}`)).arrayBuffer());
  return { bytes, generation: metadata.generation, contentType: metadata.contentType ?? 'application/octet-stream' };
}

async function writeObject(bucket: string, path: string, bytes: Buffer, expectedGeneration: string | '0', contentType: string) {
  const params = new URLSearchParams({ uploadType: 'media', name: path, ifGenerationMatch: expectedGeneration });
  const response = await storageRequest(`https://storage.googleapis.com/upload/storage/v1/b/${encodeURIComponent(bucket)}/o?${params}`, {
    method: 'POST', headers: { 'Content-Type': contentType }, body: new Uint8Array(bytes),
  });
  return await response.json() as StorageObject;
}

async function deleteObject(bucket: string, path: string, expectedGeneration: string) {
  await storageRequest(`${objectUrl(bucket, path)}?ifGenerationMatch=${encodeURIComponent(expectedGeneration)}`, { method: 'DELETE' });
}

// Una operación compuesta conserva el bucket resuelto, incluso si Cloud Run cambia durante el guardado.
export async function createDocumentStorage(restaurantId: string, verifiedService?: CloudRunServiceConfig) {
  const bucket = await bucketForRestaurant(restaurantId, verifiedService);
  return {
    read: (path: string) => readObject(bucket, path),
    write: (path: string, bytes: Buffer, generation: string, contentType: string) => writeObject(bucket, path, bytes, generation, contentType),
    delete: (path: string, generation: string) => deleteObject(bucket, path, generation),
  };
}

export async function readDocumentObject(restaurantId: string, path: string) { return (await createDocumentStorage(restaurantId)).read(path); }
export async function writeDocumentObject(restaurantId: string, path: string, bytes: Buffer, expectedGeneration: string, contentType: string) { return (await createDocumentStorage(restaurantId)).write(path, bytes, expectedGeneration, contentType); }
export async function deleteDocumentObject(restaurantId: string, path: string, expectedGeneration: string) { return (await createDocumentStorage(restaurantId)).delete(path, expectedGeneration); }
