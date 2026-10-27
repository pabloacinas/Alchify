import { beforeEach, expect, it, vi } from 'vitest';
vi.mock('server-only', () => ({}));
vi.mock('./cloud-run', () => ({ accessToken: vi.fn(async () => 'test-token'), resolveRestaurantCloudRun: vi.fn() }));
import { resolveRestaurantCloudRun, type CloudRunServiceConfig } from './cloud-run';
import { createDocumentStorage } from './document-storage';

const service = (bucket: string, tenant = 'test'): CloudRunServiceConfig => ({ name: 'service-test', location: 'europe-southwest1', uri: null, etag: 'etag', latestReadyRevision: null, requestTimeoutSeconds: 300, env: [{ name: 'RESTAURANT_ID', value: tenant }, { name: 'RESTAURANT_ASSETS_BUCKET', value: bucket }] });
const fetchMock = vi.fn();
beforeEach(() => { vi.clearAllMocks(); vi.stubGlobal('fetch', fetchMock); });

it('binds reads, uploads and compensation to the original bucket throughout one operation', async () => {
  vi.mocked(resolveRestaurantCloudRun).mockResolvedValueOnce(service('original-bucket')).mockResolvedValue(service('changed-bucket'));
  const storage = await createDocumentStorage('test');
  fetchMock.mockResolvedValueOnce(Response.json({ generation: '3', contentType: 'text/plain' })).mockResolvedValueOnce(new Response('old text'))
    .mockResolvedValueOnce(Response.json({ generation: '4' })).mockResolvedValueOnce(new Response(null, { status: 204 }));
  expect((await storage.read('context/menu.txt')).bytes.toString()).toBe('old text');
  await storage.write('context/menu.txt', Buffer.from('new text'), '3', 'text/plain');
  await storage.delete('context/menu.txt', '4');
  expect(resolveRestaurantCloudRun).toHaveBeenCalledTimes(1);
  expect(fetchMock.mock.calls.every(([url]) => String(url).includes('/b/original-bucket/o'))).toBe(true);
  expect(fetchMock.mock.calls[2][0]).toContain('ifGenerationMatch=3');
  expect(fetchMock.mock.calls[3][0]).toContain('ifGenerationMatch=4');
});

it('rejects a verified service belonging to another restaurant before accessing Storage', async () => {
  await expect(createDocumentStorage('test', service('another-bucket', 'another'))).rejects.toThrow('no pertenece');
  expect(fetchMock).not.toHaveBeenCalled();
});

it('rejects local assets even when a bucket is also configured', async () => {
  const local = service('original-bucket'); local.env.push({ name: 'RESTAURANT_ASSETS_DIR', value: '/app/assets' });
  await expect(createDocumentStorage('test', local)).rejects.toThrow('RESTAURANT_ASSETS_DIR');
  expect(fetchMock).not.toHaveBeenCalled();
});
