import { beforeEach, describe, expect, it, vi } from 'vitest';
import { INFORMATION_FIELDS, type RestaurantConfiguration } from '../lib/restaurant-configuration';

const mocks = vi.hoisted(() => ({ query: vi.fn(), transaction: vi.fn(), context: vi.fn(), session: vi.fn(), resolve: vi.fn(), start: vi.fn(), status: vi.fn(), read: vi.fn(), write: vi.fn(), remove: vi.fn() }));
vi.mock('server-only', () => ({}));
vi.mock('./auth', () => ({ auditContext: mocks.context, requireSession: mocks.session }));
vi.mock('./db', () => ({ transaction: mocks.transaction }));
vi.mock('./cloud-run', () => ({ resolveRestaurantCloudRun: mocks.resolve, startRestaurantRevision: mocks.start, restaurantRevisionStatus: mocks.status }));
vi.mock('./document-storage', () => ({ readDocumentObject: mocks.read, createDocumentStorage: async (id: string) => ({ read: (path: string) => mocks.read(id, path), write: (...args: unknown[]) => mocks.write(id, ...args), delete: (...args: unknown[]) => mocks.remove(id, ...args) }), StorageRequestError: class extends Error { constructor(public status: number) { super(String(status)); } } }));

import { StorageRequestError } from './document-storage';
import { deployRestaurantConfiguration, getConfigurationAsset, getConfigurationEditorData, getRestaurantDeploymentStatus, saveRestaurantConfiguration } from './restaurant-configuration';

let configuration: RestaurantConfiguration;
let entries: Array<{ batch_id: string; action: string; metadata: Record<string, unknown>; after_snapshot: unknown }>;
let objects: Map<string, { bytes: Buffer; generation: string; contentType: string }>;
const restaurantId = 'test-restaurant';
const service = { name: 'alchify-test', etag: 'etag-1', requestTimeoutSeconds: 300, env: [{ name: 'RESTAURANT_ID', value: restaurantId }, { name: 'SALUDO_GRABACION', value: 'true' }] };

beforeEach(() => {
  vi.resetAllMocks(); entries = [];
  configuration = {
    information: { name: 'Test', assistant_name: 'Ana', timezone: 'Europe/Madrid', language: 'es-ES', contact_email: 'test@example.com', reservation_duration_minutes: 60, max_party_size: 40, numeracion_por_zona: false, active: true, initial_greeting: 'Hola', reservation_farewell: 'Adiós', phone_reservation_farewell: 'Confirmada', sms_reservation_template: '{nombre}', sms_cancellation_message: '{nombre}', whatsapp_reservation_template: '{nombre}' },
    schedule: [{ id: '1', weekday: 0, period_type: 'kitchen', start_time: '13:00', end_time: '16:00' }], exceptions: [],
    locations: [{ id: 'interior', nombre: 'Interior', mesas: [{ pk: '1', id: '1', capacidad: 4, activa: true }] }],
    resources: [{ id: '1', resource_type: 'system_prompt', object_path: 'prompts/system.md', content_type: 'text/markdown', required: true, enabled: true, sort_order: 0, sha256: null }],
  };
  objects = new Map([['prompts/system.md', { bytes: Buffer.from('Hola {restaurant_name}'), generation: '1', contentType: 'text/markdown' }]]);
  mocks.context.mockResolvedValue({ session: { id: 1, username: 'admin' }, metadata: {} }); mocks.session.mockResolvedValue({ id: 1 }); mocks.resolve.mockResolvedValue(service);
  mocks.start.mockResolvedValue('projects/alchify/locations/europe-southwest1/operations/test-op'); mocks.status.mockResolvedValue({ status: 'pending' });
  mocks.read.mockImplementation(async (_id, path) => { const object = objects.get(path); if (!object) throw new StorageRequestError(404); return object; });
  mocks.write.mockImplementation(async (_id, path, bytes, expected, contentType) => {
    const previous = objects.get(path); if ((previous?.generation ?? '0') !== expected) throw new Error('Generation changed');
    const generation = String(Number(expected) + 1); objects.set(path, { bytes, generation, contentType }); return { generation };
  });
  mocks.remove.mockImplementation(async (_id, path) => { objects.delete(path); });
  mocks.transaction.mockImplementation(async (work) => {
    const before = structuredClone(configuration), audit = structuredClone(entries);
    try { return await work({ query: mocks.query }); }
    catch (error) { configuration = before; entries = audit; throw error; }
  });
  mocks.query.mockImplementation(async (sql: string, values: unknown[] = []) => {
    if (sql.includes('FROM restaurantes')) return { rows: [structuredClone(configuration.information)] };
    if (sql.includes('FROM restaurant_schedule_periods')) return { rows: structuredClone(configuration.schedule) };
    if (sql.includes('FROM restaurant_schedule_exceptions')) return { rows: structuredClone(configuration.exceptions) };
    if (sql.includes('FROM ubicaciones')) return { rows: configuration.locations.map(({ id, nombre }) => ({ id, nombre })) };
    if (sql.startsWith('SELECT') && sql.includes('FROM mesas')) return { rows: configuration.locations.flatMap((l) => l.mesas.map((m) => ({ ...m, ubicacion_id: l.id }))) };
    if (sql.startsWith('SELECT') && sql.includes('FROM restaurant_resources')) return { rows: structuredClone(configuration.resources) };
    if (sql.includes('FROM admin_audit_log')) {
      const action = sql.includes('configuration_saved') ? 'restaurant.configuration_saved' : sql.includes('deployment_requested') ? 'restaurant.deployment_requested' : sql.includes('deployment_started') ? 'restaurant.deployment_started' : 'restaurant.deployment_finished';
      return { rows: entries.filter((entry) => entry.action === action && (!values[1] || entry.batch_id === values[1]) && (!values[2] || entry.metadata.marker === values[2])).toReversed().slice(0, 1) };
    }
    if (sql.startsWith('UPDATE restaurantes') && !sql.includes('numeracion_por_zona = true')) configuration.information = Object.fromEntries(INFORMATION_FIELDS.map((field, index) => [field, values[index]])) as RestaurantConfiguration['information'];
    if (sql.startsWith('UPDATE restaurant_resources SET resource_type')) {
      const index = configuration.resources.findIndex((r) => r.id === values[8]);
      if (index >= 0) configuration.resources[index] = { id: String(values[8]), resource_type: values[0] as 'system_prompt', object_path: String(values[1]), content_type: values[2] as string, required: Boolean(values[3]), enabled: Boolean(values[4]), sort_order: Number(values[5]), sha256: values[6] as string };
    }
    if (sql.startsWith('INSERT INTO admin_audit_log')) entries.push({ batch_id: String(values[0]), action: String(values[3]), metadata: JSON.parse(String(values[7])), after_snapshot: JSON.parse(String(values[6])) });
    return { rows: [] };
  });
});

async function payload() {
  const data = await getConfigurationEditorData(restaurantId); mocks.query.mockClear();
  return { version: data.version, etag: 'etag-1', configuration: structuredClone(data.configuration), uploads: [] as Array<{ path: string; field: string; generation: string }> };
}

describe('audited restaurant configuration', () => {
  it('reads the effective timeout, audits the requested change and deploys that value', async () => {
    expect((await getConfigurationEditorData(restaurantId)).environment?.requestTimeoutSeconds).toBe(300);
    const result = await saveRestaurantConfiguration(restaurantId, { ...await payload(), requestTimeoutSeconds: 3600 }, new Map());
    const saved = entries.find((entry) => entry.action === 'restaurant.configuration_saved')!;
    expect(saved.metadata).toMatchObject({ requestTimeoutSecondsBefore: 300, requestTimeoutSeconds: 3600 });
    expect(saved.after_snapshot).toMatchObject({ requestTimeoutSeconds: 3600 });
    expect((await getConfigurationEditorData(restaurantId)).requestTimeoutSeconds).toBe(3600);
    await deployRestaurantConfiguration(restaurantId, result.batchId);
    expect(mocks.start).toHaveBeenCalledWith(service.name, restaurantId, expect.any(String), 'etag-1', 3600);
    await getRestaurantDeploymentStatus(restaurantId, result.batchId);
    expect(mocks.status.mock.calls.at(-1)?.[4]).toBe(3600);
  });
  it.each([0, 3601, 1.5, '3600', null])('rejects invalid submitted timeout %s before reading Cloud Run', async (seconds) => {
    const input = await payload(); mocks.resolve.mockClear();
    await expect(saveRestaurantConfiguration(restaurantId, { ...input, requestTimeoutSeconds: seconds }, new Map())).rejects.toThrow();
    expect(mocks.resolve).not.toHaveBeenCalled(); expect(entries).toHaveLength(0);
  });
  it('keeps the current timeout when older clients omit the new field', async () => {
    mocks.resolve.mockResolvedValue({ ...service, requestTimeoutSeconds: 3600 });
    const result = await saveRestaurantConfiguration(restaurantId, await payload(), new Map());
    expect(result.requestTimeoutSeconds).toBe(3600);
    await deployRestaurantConfiguration(restaurantId, result.batchId);
    expect(mocks.start.mock.calls[0][4]).toBe(3600);
  });
  it('restores the pending timeout for an inactive restaurant without deploying', async () => {
    const input = await payload(); input.configuration.information.active = false;
    await saveRestaurantConfiguration(restaurantId, { ...input, requestTimeoutSeconds: 3600 }, new Map());
    const fresh = await getConfigurationEditorData(restaurantId);
    expect(fresh.pendingBatch).toBeNull();
    expect(fresh.requestTimeoutSeconds).toBe(3600);
    expect(fresh.environment?.requestTimeoutSeconds).toBe(300);
    expect(mocks.start).not.toHaveBeenCalled();
  });
  it('rejects superseded batches even when only the timeout changed', async () => {
    const first = await saveRestaurantConfiguration(restaurantId, { ...await payload(), requestTimeoutSeconds: 3600 }, new Map());
    await saveRestaurantConfiguration(restaurantId, { ...await payload(), requestTimeoutSeconds: 1200 }, new Map());
    await expect(deployRestaurantConfiguration(restaurantId, first.batchId)).rejects.toThrow('guardado posterior');
    expect(mocks.start).not.toHaveBeenCalled();
  });
  it('rechecks the latest save after waiting for the restaurant lock', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, { ...await payload(), requestTimeoutSeconds: 3600 }, new Map());
    const query = mocks.query.getMockImplementation()!;
    mocks.query.mockImplementation(async (sql, values) => {
      if (sql.includes('FROM restaurantes') && sql.includes('FOR UPDATE')) {
        entries.push({ ...structuredClone(entries[0]), batch_id: 'a1597173-17e6-45a1-866a-906e76cdd10a' });
      }
      return query(sql, values);
    });
    await expect(deployRestaurantConfiguration(restaurantId, result.batchId)).rejects.toThrow('guardado posterior');
    expect(mocks.start).not.toHaveBeenCalled();
  });
  it('rejects a manual timeout change between save and deployment', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, { ...await payload(), requestTimeoutSeconds: 3600 }, new Map());
    mocks.resolve.mockResolvedValue({ ...service, requestTimeoutSeconds: 1200 });
    await expect(deployRestaurantConfiguration(restaurantId, result.batchId)).rejects.toThrow('límite de conexión cambió');
    expect(mocks.start).not.toHaveBeenCalled();
  });
  it('retries a failed revision when its timeout already changed, retaining the saved target', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, { ...await payload(), requestTimeoutSeconds: 3600 }, new Map());
    await deployRestaurantConfiguration(restaurantId, result.batchId);
    mocks.status.mockResolvedValue({ status: 'failed', error: 'Not ready' });
    mocks.resolve.mockResolvedValue({ ...service, requestTimeoutSeconds: 3600, etag: 'etag-2' });
    await deployRestaurantConfiguration(restaurantId, result.batchId);
    expect(mocks.start).toHaveBeenCalledTimes(2);
    expect(mocks.start.mock.calls[1][4]).toBe(3600);
  });
  it('uses the actual Cloud Run timeout after an applied batch instead of restoring the old target', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, { ...await payload(), requestTimeoutSeconds: 3600 }, new Map());
    await deployRestaurantConfiguration(restaurantId, result.batchId);
    mocks.status.mockResolvedValue({ status: 'ready', revision: 'new-revision' });
    await getRestaurantDeploymentStatus(restaurantId, result.batchId);
    mocks.resolve.mockResolvedValue({ ...service, requestTimeoutSeconds: 1200 });
    const fresh = await getConfigurationEditorData(restaurantId);
    expect(fresh.pendingBatch).toBeNull(); expect(fresh.requestTimeoutSeconds).toBe(1200);
  });
  it('preserves timeouts for a pending batch created by the old editor', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, await payload(), new Map());
    delete entries[0].metadata.requestTimeoutSeconds;
    delete entries[0].metadata.requestTimeoutSecondsBefore;
    await deployRestaurantConfiguration(restaurantId, result.batchId);
    expect(mocks.start.mock.calls[0][4]).toBeUndefined();
  });
  it('rejects unauthenticated mutation before touching SQL, Storage or Cloud Run', async () => {
    mocks.context.mockRejectedValueOnce(new Error('No autorizado'));
    await expect(saveRestaurantConfiguration(restaurantId, {}, new Map())).rejects.toThrow('No autorizado');
    expect(mocks.query).not.toHaveBeenCalled(); expect(mocks.resolve).not.toHaveBeenCalled(); expect(mocks.write).not.toHaveBeenCalled();
  });
  it('saves all information and a before/after audit without initiating deployment', async () => {
    const input = await payload(); input.configuration.information.name = 'Nuevo nombre';
    const result = await saveRestaurantConfiguration(restaurantId, input, new Map());
    expect(result.configuration.information.name).toBe('Nuevo nombre');
    expect(entries[0]).toMatchObject({ action: 'restaurant.configuration_saved', batch_id: result.batchId });
    expect(mocks.start).not.toHaveBeenCalled(); expect(mocks.write).not.toHaveBeenCalled();
    for (const [sql, values] of mocks.query.mock.calls) if (sql.includes('WHERE restaurant_id')) expect(values).toContain(restaurantId);
  });
  it('rejects stale data and cross-tenant record IDs before Storage mutation', async () => {
    const input = await payload(); configuration.information.name = 'Cambio externo';
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map())).rejects.toThrow('otra ventana');
    const fresh = await payload(); fresh.configuration.resources[0].id = '999';
    await expect(saveRestaurantConfiguration(restaurantId, fresh, new Map())).rejects.toThrow('no pertenece');
    expect(mocks.write).not.toHaveBeenCalled();
  });
  it('rejects removal of the mandatory prompt and permits PostgreSQL duration edits', async () => {
    const input = await payload(); input.configuration.resources = [];
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map())).rejects.toThrow('prompt');
    mocks.resolve.mockResolvedValue({ ...service, env: [...service.env, { name: 'RESERVATION_DURATION_MINUTES', value: '90' }] });
    const fresh = await payload(); fresh.configuration.information.reservation_duration_minutes = 120;
    await expect(saveRestaurantConfiguration(restaurantId, fresh, new Map())).resolves.toBeTruthy();
  });
  it('ignores retired duration overrides and accepts boolean spellings', async () => {
    mocks.resolve.mockResolvedValue({ ...service, env: [
      { name: 'RESTAURANT_ID', value: restaurantId }, { name: 'SALUDO_GRABACION', value: 'on' },
      { name: 'RESERVATION_DURATION_HOURS', value: '1.5' }, { name: 'RESERVATION_DURATION_MINUTES', value: '' },
    ] });
    const data = await getConfigurationEditorData(restaurantId);
    expect(data.environment).toMatchObject({ durationOverride: null, durationVariable: null, dynamicGreeting: true });
    await expect(saveRestaurantConfiguration(restaurantId, { version: data.version, etag: 'etag-1', configuration: data.configuration, uploads: [] }, new Map())).resolves.toBeTruthy();
  });
  it('blocks moving tables with reservation history', async () => {
    configuration.locations.push({ id: 'other', nombre: 'Other', mesas: [] });
    const input = await payload(); input.configuration.locations[1].mesas = input.configuration.locations[0].mesas; input.configuration.locations[0].mesas = [];
    const query = mocks.query.getMockImplementation()!;
    mocks.query.mockImplementation(async (sql, values) => sql.includes('FROM reservas_mesas') ? { rows: [{ used: 1 }] } : query(sql, values));
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map())).rejects.toThrow('historial');
  });
  it('allows unrelated edits with missing required WAV when greetings are generated', async () => {
    configuration.resources.push({ id: '2', resource_type: 'greeting_audio', object_path: 'audio/greeting.wav', content_type: 'audio/wav', required: true, enabled: true, sort_order: 1, sha256: null });
    const input = await payload(); input.configuration.schedule[0].end_time = '15:45';
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map())).resolves.toBeTruthy();
    expect(entries).toHaveLength(1); expect(entries[0].action).toBe('restaurant.configuration_saved');
    expect(mocks.write).not.toHaveBeenCalled(); expect(mocks.remove).not.toHaveBeenCalled();
  });
  it('still requires the missing WAV when switching to recorded greetings', async () => {
    configuration.resources.push({ id: '2', resource_type: 'greeting_audio', object_path: 'audio/greeting.wav', content_type: 'audio/wav', required: false, enabled: true, sort_order: 1, sha256: null });
    mocks.resolve.mockResolvedValue({ ...service, env: [{ name: 'RESTAURANT_ID', value: restaurantId }, { name: 'SALUDO_GRABACION', value: 'false' }] });
    const input = await payload(); input.configuration.schedule[0].end_time = '15:45';
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map())).rejects.toThrow('audio/greeting.wav');
    expect(entries).toEqual([]); expect(mocks.write).not.toHaveBeenCalled();
  });
  it('validates a new WAV upload even when greetings are generated', async () => {
    configuration.resources.push({ id: '2', resource_type: 'greeting_audio', object_path: 'audio/greeting.wav', content_type: 'audio/wav', required: true, enabled: true, sort_order: 1, sha256: null });
    const input = await payload(); input.uploads = [{ path: 'audio/greeting.wav', field: 'file_0', generation: '0' }];
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map([['file_0', Buffer.from('not a WAV')]]))).rejects.toThrow('WAV PCM');
    expect(entries).toEqual([]); expect(mocks.write).not.toHaveBeenCalled();
  });
  it('compensates an uploaded file and rolls back SQL when the audit fails', async () => {
    const input = await payload(); input.configuration.information.name = 'No persistir';
    input.uploads = [{ path: 'prompts/system.md', field: 'file_0', generation: '1' }];
    const query = mocks.query.getMockImplementation()!;
    mocks.query.mockImplementation(async (sql, values) => { if (sql.startsWith('INSERT INTO admin_audit_log')) throw new Error('Audit failed'); return query(sql, values); });
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map([['file_0', Buffer.from('Nuevo {restaurant_name}')]]))).rejects.toThrow('Audit failed');
    expect(configuration.information.name).toBe('Test'); expect(entries).toEqual([]);
    expect(objects.get('prompts/system.md')?.bytes.toString()).toBe('Hola {restaurant_name}'); expect(mocks.write).toHaveBeenCalledTimes(2);
  });
  it('rejects a stale Storage generation and unauthorized upload paths', async () => {
    const input = await payload(); input.uploads = [{ path: 'prompts/system.md', field: 'file_0', generation: '0' }];
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map([['file_0', Buffer.from('New')]]))).rejects.toThrow('cambió');
    input.uploads[0].path = 'other/secret.txt';
    await expect(saveRestaurantConfiguration(restaurantId, input, new Map([['file_0', Buffer.from('New')]]))).rejects.toThrow('no corresponde');
    expect(mocks.write).not.toHaveBeenCalled();
  });
  it('saves inactive restaurants without requiring a prompt or deploying them', async () => {
    const input = await payload(); input.configuration.information.active = false; input.configuration.resources = [];
    const result = await saveRestaurantConfiguration(restaurantId, input, new Map());
    expect(result.inactive).toBe(true);
    await expect(deployRestaurantConfiguration(restaurantId, result.batchId)).rejects.toThrow('inactivo'); expect(mocks.start).not.toHaveBeenCalled();
  });
  it('reuses an in-progress deployment on retry and audits successful completion only once', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, await payload(), new Map());
    await deployRestaurantConfiguration(restaurantId, result.batchId); await deployRestaurantConfiguration(restaurantId, result.batchId);
    expect(mocks.start).toHaveBeenCalledTimes(1);
    mocks.status.mockResolvedValue({ status: 'ready', revision: 'new-revision' });
    await getRestaurantDeploymentStatus(restaurantId, result.batchId); await getRestaurantDeploymentStatus(restaurantId, result.batchId);
    expect(entries.filter((entry) => entry.action === 'restaurant.deployment_finished')).toHaveLength(1);
  });
  it('restores pending deployment controls after a page reload and rejects changed environments', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, await payload(), new Map());
    expect((await getConfigurationEditorData(restaurantId)).pendingBatch).toBe(result.batchId);
    mocks.resolve.mockResolvedValue({ ...service, env: [...service.env, { name: 'ALCHIFY_MODE', value: 'integrated' }] });
    await expect(deployRestaurantConfiguration(restaurantId, result.batchId)).rejects.toThrow('variables de entorno cambiaron'); expect(mocks.start).not.toHaveBeenCalled();
  });
  it('records deployment intent before Cloud Run and creates a distinct marker for a failed attempt retry', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, await payload(), new Map());
    const query = mocks.query.getMockImplementation()!;
    mocks.query.mockImplementation(async (sql, values) => { if (sql.startsWith('INSERT INTO admin_audit_log') && values?.[3] === 'restaurant.deployment_requested') throw new Error('Audit denied'); return query(sql, values); });
    await expect(deployRestaurantConfiguration(restaurantId, result.batchId)).rejects.toThrow('Audit denied'); expect(mocks.start).not.toHaveBeenCalled();
    mocks.query.mockImplementation(query);
    await deployRestaurantConfiguration(restaurantId, result.batchId);
    const firstMarker = mocks.start.mock.calls[0][2];
    mocks.status.mockResolvedValue({ status: 'failed', error: 'Revision failed' });
    await deployRestaurantConfiguration(restaurantId, result.batchId);
    expect(mocks.start.mock.calls[1][2]).not.toBe(firstMarker);
    expect(entries.filter((entry) => entry.action === 'restaurant.deployment_requested')).toHaveLength(2);
  });
  it('recovers readiness without creating another revision when the operation response was lost', async () => {
    const result = await saveRestaurantConfiguration(restaurantId, await payload(), new Map());
    const query = mocks.query.getMockImplementation()!;
    mocks.query.mockImplementation(async (sql, values) => { if (sql.startsWith('INSERT INTO admin_audit_log') && values?.[3] === 'restaurant.deployment_started') throw new Error('Operation log failed'); return query(sql, values); });
    await expect(deployRestaurantConfiguration(restaurantId, result.batchId)).rejects.toThrow('Operation log failed');
    expect(entries.filter((entry) => entry.action === 'restaurant.deployment_requested')).toHaveLength(1);
    mocks.query.mockImplementation(query); mocks.status.mockResolvedValue({ status: 'ready', revision: 'rev-2' });
    await expect(getRestaurantDeploymentStatus(restaurantId, result.batchId)).resolves.toMatchObject({ status: 'ready' });
    expect(mocks.status.mock.calls.at(-1)?.[2]).toBe(null); expect(mocks.start).toHaveBeenCalledTimes(1);
  });
  it('requires the resource to belong to the restaurant before serving bytes', async () => {
    const query = mocks.query.getMockImplementation()!;
    mocks.query.mockImplementation(async (sql, values) => sql.includes('FROM restaurant_resources') ? { rows: [] } : query(sql, values));
    await expect(getConfigurationAsset(restaurantId, '999')).rejects.toThrow('no existe'); expect(mocks.read).not.toHaveBeenCalled();
  });
});
