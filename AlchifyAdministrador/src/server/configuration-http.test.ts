import { beforeEach, describe, expect, it, vi } from 'vitest';
vi.mock('server-only', () => ({}));
vi.mock('./auth', () => ({ getSession: vi.fn() }));
import { getSession } from './auth';
import { authorizeConfigurationRequest, boundedRequest } from './configuration-http';
import { CONFIGURATION_BODY_LIMIT } from '../lib/restaurant-configuration';

beforeEach(() => { vi.mocked(getSession).mockResolvedValue({ id: 1, username: 'test', sessionVersion: 1 }); });

describe('private configuration HTTP boundary', () => {
  it('requires a session for reads and writes', async () => {
    vi.mocked(getSession).mockResolvedValue(null);
    await expect(authorizeConfigurationRequest(new Request('https://admin.example/api'))).rejects.toMatchObject({ status: 401 });
  });
  it('rejects absent or cross-site Origin on mutations', async () => {
    for (const origin of [null, 'https://other.example']) {
      const request = new Request('https://admin.example/api', { headers: origin ? { origin } : {} });
      await expect(authorizeConfigurationRequest(request, true)).rejects.toMatchObject({ status: 403 });
    }
    await expect(authorizeConfigurationRequest(new Request('https://admin.example/api', { headers: { origin: 'https://admin.example' } }), true)).resolves.toBeUndefined();
  });
  it('bounds the actual body even without Content-Length', async () => {
    const request = new Request('https://admin.example/api', { method: 'POST', body: new Uint8Array(CONFIGURATION_BODY_LIMIT + 1) });
    await expect(boundedRequest(request)).rejects.toMatchObject({ status: 413 });
  });
  it('preserves multipart files for the route handler', async () => {
    const form = new FormData(); form.set('payload', '{}'); form.set('file_0', new Blob(['text']), 'menu.txt');
    const request = new Request('https://admin.example/api', { method: 'POST', body: form });
    const parsed = await (await boundedRequest(request)).formData();
    expect(parsed.get('payload')).toBe('{}'); expect(await (parsed.get('file_0') as File).text()).toBe('text');
  });
});
