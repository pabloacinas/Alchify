import 'server-only';

import { accessToken, getCloudRunService } from './cloud-run';

type StorageObject = { generation: string; contentType?: string };

async function bucketForRestaurant(restaurantId: string) {
  if (!/^[a-z0-9-]{1,64}$/.test(restaurantId)) throw new Error('Restaurante no válido.');
  const service = await getCloudRunService(`alchify-${restaurantId}`);
  const bucket = service.template?.containers?.[0]?.env?.find((entry) => entry.name === 'RESTAURANT_ASSETS_BUCKET')?.value;
  if (!bucket || !/^[a-z0-9][a-z0-9._-]{2,221}$/.test(bucket)) throw new Error('El restaurante no tiene un bucket de recursos configurado.');
  return bucket;
}

async function storageRequest(url: string, init: RequestInit = {}) {
  const response = await fetch(url, {
    ...init,
    headers: { Authorization: `Bearer ${await accessToken()}`, ...(init.headers ?? {}) },
    cache: 'no-store',
  });
  if (!response.ok) {
    if (response.status === 412) throw new Error('El documento cambió. Recarga antes de guardar.');
    throw new Error(`Cloud Storage respondió ${response.status}.`);
  }
  return response;
}

function objectUrl(bucket: string, path: string) {
  return `https://storage.googleapis.com/storage/v1/b/${encodeURIComponent(bucket)}/o/${encodeURIComponent(path)}`;
}

export async function readDocumentObject(restaurantId: string, path: string) {
  const bucket = await bucketForRestaurant(restaurantId);
  const url = objectUrl(bucket, path);
  const metadata = await (await storageRequest(url)).json() as StorageObject;
  const bytes = Buffer.from(await (await storageRequest(`${url}?alt=media&generation=${encodeURIComponent(metadata.generation)}`)).arrayBuffer());
  return { bytes, generation: metadata.generation, contentType: metadata.contentType ?? 'application/octet-stream' };
}

export async function writeDocumentObject(restaurantId: string, path: string, bytes: Buffer, expectedGeneration: string | '0', contentType: string) {
  const bucket = await bucketForRestaurant(restaurantId);
  const params = new URLSearchParams({ uploadType: 'media', name: path, ifGenerationMatch: expectedGeneration });
  const response = await storageRequest(`https://storage.googleapis.com/upload/storage/v1/b/${encodeURIComponent(bucket)}/o?${params}`, {
    method: 'POST', headers: { 'Content-Type': contentType }, body: new Uint8Array(bytes),
  });
  return await response.json() as StorageObject;
}

export async function deleteDocumentObject(restaurantId: string, path: string, expectedGeneration: string) {
  const bucket = await bucketForRestaurant(restaurantId);
  await storageRequest(`${objectUrl(bucket, path)}?ifGenerationMatch=${encodeURIComponent(expectedGeneration)}`, { method: 'DELETE' });
}
