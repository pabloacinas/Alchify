import { readFile } from 'node:fs/promises';
import { PGlite } from '@electric-sql/pglite';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { INFORMATION_FIELDS, type RestaurantConfiguration } from '../lib/restaurant-configuration';

const mocks = vi.hoisted(() => ({ transaction: vi.fn(), resolve: vi.fn(), read: vi.fn(), write: vi.fn(), remove: vi.fn() }));
vi.mock('server-only', () => ({}));
vi.mock('./auth', () => ({ requireSession: async () => ({ id: 1 }), auditContext: async () => ({ session: { id: 1, username: 'test-admin' }, metadata: {} }) }));
vi.mock('./db', () => ({ transaction: mocks.transaction }));
vi.mock('./cloud-run', () => ({ resolveRestaurantCloudRun: mocks.resolve }));
vi.mock('./document-storage', () => ({ readDocumentObject: mocks.read, createDocumentStorage: async (id: string) => ({ read: (path: string) => mocks.read(id, path), write: (...args: unknown[]) => mocks.write(id, ...args), delete: (...args: unknown[]) => mocks.remove(id, ...args) }), StorageRequestError: class extends Error { constructor(public status: number) { super(String(status)); } } }));
import { getConfigurationEditorData, saveRestaurantConfiguration } from './restaurant-configuration';
import { StorageRequestError } from './document-storage';

let db: PGlite;
let stored: { bytes: Buffer; generation: string; contentType: string };
beforeEach(async () => {
  vi.resetAllMocks();
  // El motor PostgreSQL está completamente en memoria; no consume DATABASE_URL ni credenciales.
  db = await PGlite.create();
  const sql = await readFile(new URL('./fixtures/restaurant-configuration-test.sql', import.meta.url), 'utf8');
  // PostgreSQL valida el cuerpo SQL de la función tras existir la tabla que referencia.
  const functionStart = sql.indexOf('CREATE FUNCTION next_restaurant_table_id');
  const functionEnd = sql.indexOf('CREATE TABLE mesas', functionStart);
  const functionSql = sql.slice(functionStart, functionEnd);
  await db.exec(sql.slice(0, functionStart) + 'SET check_function_bodies = off;\n' + functionSql + sql.slice(functionEnd));
  mocks.transaction.mockImplementation((work) => db.transaction((client) => work(client)));
  mocks.resolve.mockResolvedValue({ name: 'alchify-test', etag: 'etag', requestTimeoutSeconds: 300, env: [{ name: 'RESTAURANT_ID', value: 'test-restaurant' }, { name: 'SALUDO_GRABACION', value: 'true' }] });
  stored = { bytes: Buffer.from('Hola {restaurant_name}'), generation: '1', contentType: 'text/markdown' };
  mocks.read.mockImplementation(async (_id, path) => { if (path !== 'prompts/system.md') throw new StorageRequestError(404); return stored; });
  mocks.write.mockImplementation(async (_id, _path, bytes, generation, contentType) => { stored = { bytes, generation: String(Number(generation) + 1), contentType }; return { generation: stored.generation }; });
  for (const id of ['test-restaurant', 'other-test-restaurant']) {
    const info: RestaurantConfiguration['information'] = { name: id, assistant_name: 'Ana', timezone: 'Europe/Madrid', language: 'es-ES', contact_email: 'test@example.com', reservation_duration_minutes: 60, max_party_size: 40, numeracion_por_zona: false, active: true, initial_greeting: 'Hola', reservation_farewell: 'Adiós', phone_reservation_farewell: 'Confirmada', sms_reservation_template: '{nombre}', sms_cancellation_message: '{nombre}', whatsapp_reservation_template: '{nombre}' };
    await db.query(`INSERT INTO restaurantes (id, ${INFORMATION_FIELDS.join(', ')}) VALUES ($1, ${INFORMATION_FIELDS.map((_, i) => `$${i + 2}`).join(', ')})`, [id, ...INFORMATION_FIELDS.map((field) => info[field])]);
    await db.query("INSERT INTO restaurant_schedule_periods (restaurant_id, weekday, period_type, start_time, end_time) VALUES ($1, 0, 'kitchen', '13:00', '16:00')", [id]);
    await db.query("INSERT INTO ubicaciones (restaurant_id, id, nombre) VALUES ($1, 'interior', 'Interior'), ($1, 'terraza', 'Terraza')", [id]);
    await db.query("INSERT INTO mesas (restaurant_id, id, ubicacion_id, capacidad, activa) VALUES ($1, 1, 'interior', 4, true)", [id]);
    await db.query("INSERT INTO restaurant_resources (restaurant_id, resource_type, object_path, content_type, required, enabled) VALUES ($1, 'system_prompt', 'prompts/system.md', 'text/markdown', true, true)", [id]);
  }
}, 20_000);
afterEach(async () => { await db?.close(); });

async function payload() {
  const data = await getConfigurationEditorData('test-restaurant');
  return { version: data.version, etag: 'etag', configuration: data.configuration, uploads: [] as Array<{ path: string; field: string; generation: string }> };
}

describe('configuration against ephemeral PostgreSQL constraints', () => {
  it('persists the requested timeout in the audit and restores it without adding a restaurant column', async () => {
    const result = await saveRestaurantConfiguration('test-restaurant', { ...await payload(), requestTimeoutSeconds: 3600 }, new Map());
    const audit = await db.query<{ before_snapshot: { requestTimeoutSeconds: number }; after_snapshot: { requestTimeoutSeconds: number }; metadata: { requestTimeoutSeconds: number } }>('SELECT before_snapshot, after_snapshot, metadata FROM admin_audit_log');
    expect(audit.rows[0].before_snapshot.requestTimeoutSeconds).toBe(300);
    expect(audit.rows[0].after_snapshot.requestTimeoutSeconds).toBe(3600);
    expect(audit.rows[0].metadata.requestTimeoutSeconds).toBe(3600);
    const fresh = await getConfigurationEditorData('test-restaurant');
    expect(fresh.pendingBatch).toBe(result.batchId);
    expect(fresh.requestTimeoutSeconds).toBe(3600);
    expect(fresh.environment?.requestTimeoutSeconds).toBe(300);
    expect(fresh.configuration).not.toHaveProperty('requestTimeoutSeconds');
  });
  it('enables zone numbers and swaps visible numbers without changing table identities', async () => {
    const input = await payload();
    const originalPk = input.configuration.locations[0].mesas[0].pk;
    input.configuration.information.numeracion_por_zona = true;
    input.configuration.locations[0].mesas.push({ pk: null, id: '2', capacidad: 4, activa: true });
    input.configuration.locations[1].mesas.push({ pk: null, id: '1', capacidad: 4, activa: true });
    await saveRestaurantConfiguration('test-restaurant', input, new Map());
    const swap = await payload();
    const secondPk = swap.configuration.locations[0].mesas[1].pk;
    swap.configuration.locations[0].mesas[0].id = '2';
    swap.configuration.locations[0].mesas[1].id = '1';
    const saved = await saveRestaurantConfiguration('test-restaurant', swap, new Map());
    expect(saved.configuration.locations[0].mesas).toEqual([
      expect.objectContaining({ pk: secondPk, id: '1' }),
      expect.objectContaining({ pk: originalPk, id: '2' }),
    ]);
    const global = await payload(); global.configuration.information.numeracion_por_zona = false;
    await expect(saveRestaurantConfiguration('test-restaurant', global, new Map())).rejects.toThrow();
    expect((await payload()).configuration.information.numeracion_por_zona).toBe(true);
    expect((await db.query('SELECT * FROM admin_audit_log')).rows).toHaveLength(2);
  });
  it('persists split dinner hours without a WAV in generated mode and audits the schedule', async () => {
    await db.query("INSERT INTO restaurant_resources (restaurant_id, resource_type, object_path, content_type, required, enabled) VALUES ('test-restaurant', 'greeting_audio', 'audio/greeting.wav', 'audio/wav', true, true)");
    const input = await payload(); input.configuration.schedule[0].end_time = '15:45';
    input.configuration.schedule.push(
      { id: null, weekday: 0, period_type: 'kitchen', start_time: '20:00', end_time: '21:30' },
      { id: null, weekday: 0, period_type: 'kitchen', start_time: '22:45', end_time: '23:30' },
    );
    const result = await saveRestaurantConfiguration('test-restaurant', input, new Map());
    expect(result.configuration.schedule.map(({ start_time, end_time }) => [start_time, end_time])).toEqual([['13:00', '15:45'], ['20:00', '21:30'], ['22:45', '23:30']]);
    const audit = await db.query<{ before_snapshot: RestaurantConfiguration; after_snapshot: RestaurantConfiguration }>('SELECT before_snapshot, after_snapshot FROM admin_audit_log');
    expect(audit.rows).toHaveLength(1); expect(audit.rows[0].before_snapshot.schedule).toHaveLength(1);
    expect(audit.rows[0].after_snapshot.schedule).toHaveLength(3);
    expect((await db.query("SELECT * FROM restaurant_schedule_periods WHERE restaurant_id = 'other-test-restaurant'")).rows).toHaveLength(1);
    expect(mocks.write).not.toHaveBeenCalled(); expect(mocks.remove).not.toHaveBeenCalled();
  });
  it('persists a complete configuration with tenant-local new table numbers and a single audited batch', async () => {
    const input = await payload(); input.configuration.information.name = 'Updated';
    input.configuration.schedule[0].start_time = '12:30';
    input.configuration.exceptions.push({ id: null, service_date: '2026-12-25', period_type: 'kitchen', closed: true, start_time: null, end_time: null });
    input.configuration.locations[0].mesas.push({ pk: null, id: null, capacidad: 6, activa: true });
    const result = await saveRestaurantConfiguration('test-restaurant', input, new Map());
    expect(result.configuration.information.name).toBe('Updated');
    expect(result.configuration.schedule[0].start_time).toBe('12:30'); expect(result.configuration.exceptions[0].service_date).toBe('2026-12-25');
    expect(result.configuration.locations[0].mesas.map((m) => m.id)).toEqual(['1', '2']);
    const other = await db.query<{ name: string }>("SELECT name FROM restaurantes WHERE id = 'other-test-restaurant'"); expect(other.rows[0].name).toBe('other-test-restaurant');
    const audit = await db.query<{ batch_id: string; before_snapshot: RestaurantConfiguration; after_snapshot: RestaurantConfiguration }>('SELECT batch_id, before_snapshot, after_snapshot FROM admin_audit_log');
    expect(audit.rows).toHaveLength(1); expect(audit.rows[0].batch_id).toBe(result.batchId); expect(audit.rows[0].before_snapshot.information.name).toBe('test-restaurant');
    expect(audit.rows[0].after_snapshot.locations[0].mesas).toHaveLength(2);
  });
  it('swaps unique location names without violating intermediate constraints', async () => {
    const input = await payload(); input.configuration.locations[0].nombre = 'Terraza'; input.configuration.locations[1].nombre = 'Interior';
    const result = await saveRestaurantConfiguration('test-restaurant', input, new Map());
    expect(result.configuration.locations.map((l) => l.nombre)).toEqual(['Terraza', 'Interior']);
  });
  it('physically deletes the last table and assignments, preserves reservations and audits the change', async () => {
    await db.exec(`INSERT INTO reservas (restaurant_id, ubicacion_id, inicio, fin, estado) VALUES ('test-restaurant', 'interior', '2026-01-01 12:00Z', '2026-01-01 13:00Z', 'finalizada');
      INSERT INTO reservas_mesas VALUES ('test-restaurant', 1, 1, '2026-01-01 12:00Z', '2026-01-01 13:00Z');`);
    const input = await payload(); input.configuration.locations[0].mesas = [];
    const saved = await saveRestaurantConfiguration('test-restaurant', input, new Map());
    expect(saved.configuration.locations.every((l) => l.mesas.length === 0)).toBe(true);
    expect((await db.query("SELECT * FROM mesas WHERE restaurant_id = 'test-restaurant'")).rows).toHaveLength(0);
    expect((await db.query('SELECT * FROM reservas_mesas')).rows).toHaveLength(0);
    expect((await db.query('SELECT * FROM reservas')).rows).toHaveLength(1);
    expect((await db.query("SELECT * FROM mesas WHERE restaurant_id = 'other-test-restaurant'")).rows).toHaveLength(1);
    const audit = await db.query<{ before_snapshot: RestaurantConfiguration; after_snapshot: RestaurantConfiguration }>('SELECT before_snapshot, after_snapshot FROM admin_audit_log');
    expect(audit.rows).toHaveLength(1);
    expect(audit.rows[0].before_snapshot.locations[0].mesas).toHaveLength(1);
    expect(audit.rows[0].after_snapshot.locations[0].mesas).toHaveLength(0);
  });
  it('rolls back database changes and restores Storage when PostgreSQL rejects the audit', async () => {
    await db.exec(`CREATE FUNCTION reject_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'test audit failure'; END $$;
      CREATE TRIGGER audit_failure BEFORE INSERT ON admin_audit_log FOR EACH ROW EXECUTE FUNCTION reject_audit();`);
    const input = await payload(); input.configuration.information.name = 'Must roll back'; input.configuration.schedule[0].start_time = '12:00';
    input.configuration.locations[0].mesas = [];
    input.uploads.push({ path: 'prompts/system.md', field: 'file_0', generation: '1' });
    await expect(saveRestaurantConfiguration('test-restaurant', input, new Map([['file_0', Buffer.from('Nuevo {restaurant_name}')]]))).rejects.toThrow('test audit failure');
    expect((await payload()).configuration.information.name).toBe('test-restaurant'); expect((await payload()).configuration.schedule[0].start_time).toBe('13:00');
    expect((await payload()).configuration.locations[0].mesas).toHaveLength(1);
    expect(stored.bytes.toString()).toBe('Hola {restaurant_name}'); expect(mocks.write).toHaveBeenCalledTimes(2);
  });
});
