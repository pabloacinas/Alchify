import { beforeEach, describe, expect, it, vi } from 'vitest';
vi.mock('server-only', () => ({}));
vi.mock('google-auth-library', () => ({ GoogleAuth: class { async getClient() { return { getAccessToken: async () => 'test-token' }; } }, ExternalAccountClient: { fromJSON: vi.fn() } }));
import { getCloudRunServiceConfig, resolveRestaurantCloudRun, restaurantRevisionStatus, startRestaurantRevision, syncEconomicsJobForService } from './cloud-run';

const fetchMock = vi.fn();
const serviceName = 'alchify-test';
const servicePath = 'projects/alchify/locations/europe-southwest1/services/alchify-test';
const operation = 'projects/alchify/locations/europe-southwest1/operations/op-1';
const service = { name: servicePath, etag: 'etag', uri: 'https://alchify-test.example.run.app',
  template: { annotations: { preserved: 'yes', 'alchify.co/configuration-batch': 'batch' }, containers: [{ image: 'image@sha256:123', env: [{ name: 'RESTAURANT_ID', value: 'test' }, { name: 'TOKEN', value: 'private' }] }] },
  latestCreatedRevision: `${servicePath}/revisions/rev-2`, latestReadyRevision: `${servicePath}/revisions/rev-2`, trafficStatuses: [{ revision: 'rev-2', percent: 100 }] };

beforeEach(() => {
  vi.stubEnv('VERCEL', '0'); vi.stubEnv('VERCEL_OIDC_TOKEN', ''); vi.stubEnv('GCP_PROJECT_ID', 'alchify'); vi.stubEnv('GCP_RUN_REGION', 'europe-southwest1');
  vi.stubGlobal('fetch', fetchMock); fetchMock.mockReset();
});

describe('restaurant Cloud Run deployment', () => {
  it('reads request timeouts from the service, including the Cloud Run default', async () => {
    for (const [timeout, expected] of [['3600s', 3600], ['300.000s', 300], [undefined, 300]] as const) {
      fetchMock.mockResolvedValueOnce(Response.json({ ...service, template: { ...service.template, timeout } }));
      expect((await getCloudRunServiceConfig(serviceName)).requestTimeoutSeconds).toBe(expected);
    }
  });
  it('changes the timeout through its revision field without changing containers or credentials', async () => {
    fetchMock.mockResolvedValueOnce(Response.json(service)).mockResolvedValueOnce(Response.json({ name: operation }));
    await startRestaurantRevision(serviceName, 'test', 'new-batch', 'etag', 3600);
    const body = JSON.parse(fetchMock.mock.calls[1][1].body);
    expect(body.template.timeout).toBe('3600s');
    expect(body.template.annotations.preserved).toBe('yes');
    expect(body.template).not.toHaveProperty('containers');
    expect(fetchMock.mock.calls[1][0]).toContain('template.timeout');
    expect(JSON.stringify(body)).not.toContain('private');
  });
  it.each([0, 3601, 2.5, NaN])('rejects invalid timeout %s before contacting Cloud Run', async (seconds) => {
    await expect(startRestaurantRevision(serviceName, 'test', 'batch', 'etag', seconds)).rejects.toThrow();
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it('does not confirm a healthy deployment if the requested timeout was not applied', async () => {
    fetchMock.mockResolvedValueOnce(Response.json(service));
    await expect(restaurantRevisionStatus(serviceName, 'test', null, 'batch', 3600)).resolves.toMatchObject({ status: 'failed', error: expect.stringContaining('límite') });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    fetchMock.mockResolvedValueOnce(Response.json({ ...service, template: { ...service.template, timeout: '3600s' } })).mockResolvedValueOnce(Response.json({ status: 'ready' }));
    await expect(restaurantRevisionStatus(serviceName, 'test', null, 'batch', 3600)).resolves.toMatchObject({ status: 'ready' });
  });
  it('registers the Artesa Ferrol economics job for environment synchronization', async () => {
    fetchMock.mockImplementation(async (url: string) => url.includes('/jobs/')
      ? new Response('', { status: 404 }) : Response.json(service));
    await expect(syncEconomicsJobForService('alchify-artesa-ferrol', []))
      .resolves.toEqual({ jobName: 'alchify-economics-reconcile-artesa-ferrol', status: 'missing' });
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/jobs/alchify-economics-reconcile-artesa-ferrol'))).toBe(true);
  });
  it('resolves by RESTAURANT_ID rather than guessing a service name and rejects duplicates', async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ services: [service] }));
    expect((await resolveRestaurantCloudRun('test')).name).toBe(serviceName);
    fetchMock.mockResolvedValueOnce(Response.json({ services: [service, { ...service, name: `${servicePath}-other` }] }));
    await expect(resolveRestaurantCloudRun('test')).rejects.toThrow('único');
  });
  it('changes only the revision marker and directs traffic to latest, preserving annotations and container settings', async () => {
    fetchMock.mockResolvedValueOnce(Response.json(service)).mockResolvedValueOnce(Response.json({ name: operation }));
    await expect(startRestaurantRevision(serviceName, 'test', 'new-batch', 'etag')).resolves.toBe(operation);
    const body = JSON.parse(fetchMock.mock.calls[1][1].body);
    expect(body.template).toEqual({ annotations: { preserved: 'yes', 'alchify.co/configuration-batch': 'new-batch' } });
    expect(body).not.toHaveProperty('template.containers'); expect(JSON.stringify(body)).not.toContain('private');
    expect(fetchMock.mock.calls[1][0]).toContain('updateMask=template.annotations,traffic');
  });
  it('rejects stale etags and another tenant before sending PATCH', async () => {
    fetchMock.mockImplementation(async () => Response.json(service));
    await expect(startRestaurantRevision(serviceName, 'test', 'batch', 'stale')).rejects.toThrow('cambió');
    await expect(startRestaurantRevision(serviceName, 'different', 'batch', 'etag')).rejects.toThrow('no pertenece');
    expect(fetchMock.mock.calls.every((call) => call[1]?.method !== 'PATCH')).toBe(true);
  });
  it('includes a completed onboarding tenant in future releases while preserving other annotations', async () => {
    const onboarding = { ...service, template: { ...service.template, annotations: { ...service.template.annotations, 'alchify.co/onboarding': 'pending' } } };
    fetchMock.mockResolvedValueOnce(Response.json(onboarding)).mockResolvedValueOnce(Response.json({ name: operation }));
    await startRestaurantRevision(serviceName, 'test', 'activation-batch', 'etag');
    const body = JSON.parse(fetchMock.mock.calls[1][1].body);
    expect(body.template.annotations).toEqual({ preserved: 'yes', 'alchify.co/configuration-batch': 'activation-batch' });
    expect(body.template.annotations).not.toHaveProperty('alchify.co/onboarding');
  });
  it('requires completed operation, ready revision, 100% traffic and a healthy endpoint', async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ done: false }));
    await expect(restaurantRevisionStatus(serviceName, 'test', operation, 'batch')).resolves.toEqual({ status: 'pending' });
    fetchMock.mockResolvedValueOnce(Response.json({ done: true })).mockResolvedValueOnce(Response.json(service)).mockResolvedValueOnce(Response.json({ status: 'ready' }));
    await expect(restaurantRevisionStatus(serviceName, 'test', operation, 'batch')).resolves.toEqual({ status: 'ready', revision: 'rev-2' });
    expect(fetchMock.mock.calls.at(-1)?.[0]).toBe(`${service.uri}/health/ready`);
  });
  it('does not report success for an old revision, missing traffic or failed readiness', async () => {
    for (const changed of [{ ...service, latestReadyRevision: `${servicePath}/revisions/rev-1` }, { ...service, trafficStatuses: [{ revision: 'rev-1', percent: 100 }] }]) {
      fetchMock.mockResolvedValueOnce(Response.json({ done: true })).mockResolvedValueOnce(Response.json(changed));
      await expect(restaurantRevisionStatus(serviceName, 'test', operation, 'batch')).resolves.toEqual({ status: 'pending' });
    }
    fetchMock.mockResolvedValueOnce(Response.json({ done: true })).mockResolvedValueOnce(Response.json(service)).mockResolvedValueOnce(new Response('', { status: 503 }));
    await expect(restaurantRevisionStatus(serviceName, 'test', operation, 'batch')).resolves.toMatchObject({ status: 'failed' });
  });
  it('rejects arbitrary operation URLs and propagates provider failures', async () => {
    await expect(restaurantRevisionStatus(serviceName, 'test', 'https://other.example', 'batch')).rejects.toThrow('Operación');
    expect(fetchMock).not.toHaveBeenCalled();
    fetchMock.mockResolvedValueOnce(Response.json({ done: true, error: { message: 'Failed readiness' } }));
    await expect(restaurantRevisionStatus(serviceName, 'test', operation, 'batch')).resolves.toEqual({ status: 'failed', error: 'Failed readiness' });
  });
});
