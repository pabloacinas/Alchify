import 'server-only';
import { createHash, randomUUID } from 'node:crypto';
import type { PoolClient } from 'pg';
import { z } from 'zod';
import { auditContext, requireSession } from './auth';
import { transaction } from './db';
import { resolveRestaurantCloudRun, restaurantRevisionStatus, startRestaurantRevision } from './cloud-run';
import { createDocumentStorage, readDocumentObject, StorageRequestError } from './document-storage';
import { resourceDigest, validateResourceBytes } from './resource-validation';
import { configurationSchema, requestTimeoutSchema, greetingVariantPath, GREETING_PERIODS, INFORMATION_FIELDS, type ConfigurationEditorData, type RestaurantConfiguration, type RestaurantEnvironment } from '../lib/restaurant-configuration';

const digest = (value: unknown) => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const stringId = (value: unknown) => String(value);
const time = (value: unknown) => value == null ? null : String(value).slice(0, 5);
export const configurationSaveSchema = z.object({ version: z.string().regex(/^[a-f0-9]{64}$/), etag: z.string().min(1), configuration: configurationSchema,
  requestTimeoutSeconds: requestTimeoutSchema.optional(),
  uploads: z.array(z.object({ path: z.string(), field: z.string().regex(/^file_[0-9]+$/), generation: z.string().regex(/^[0-9]+$/) }).strict()).max(100),
}).strict();
export type ConfigurationSave = z.infer<typeof configurationSaveSchema>;

function validateRestaurantId(id: string) { if (!/^[a-z0-9-]{1,64}$/.test(id)) throw new Error('Restaurante no válido.'); }

async function readConfiguration(client: PoolClient, id: string, lock = false): Promise<RestaurantConfiguration> {
  const restaurant = await client.query(`SELECT ${INFORMATION_FIELDS.join(', ')} FROM restaurantes WHERE id = $1${lock ? ' FOR UPDATE' : ''}`, [id]);
  if (!restaurant.rows[0]) throw new Error('El restaurante no existe.');
  const suffix = lock ? ' FOR UPDATE' : '';
  const periods = await client.query(`SELECT id, weekday, period_type, start_time, end_time FROM restaurant_schedule_periods WHERE restaurant_id = $1 ORDER BY id${suffix}`, [id]);
  const exceptions = await client.query(`SELECT id, service_date::text, period_type, closed, start_time, end_time FROM restaurant_schedule_exceptions WHERE restaurant_id = $1 ORDER BY id${suffix}`, [id]);
  const locations = await client.query(`SELECT id, nombre FROM ubicaciones WHERE restaurant_id = $1 ORDER BY id${suffix}`, [id]);
  const tables = await client.query(`SELECT pk, id, ubicacion_id, capacidad, activa FROM mesas WHERE restaurant_id = $1 ORDER BY id${suffix}`, [id]);
  const resources = await client.query(`SELECT id, resource_type, object_path, content_type, required, enabled, sort_order, sha256 FROM restaurant_resources WHERE restaurant_id = $1 ORDER BY id${suffix}`, [id]);
  return {
    information: restaurant.rows[0],
    schedule: periods.rows.map((row) => ({ ...row, id: stringId(row.id), start_time: time(row.start_time)!, end_time: time(row.end_time)! })),
    exceptions: exceptions.rows.map((row) => ({ ...row, id: stringId(row.id), start_time: time(row.start_time), end_time: time(row.end_time) })),
    locations: locations.rows.map((row) => ({ ...row, mesas: tables.rows.filter((table) => table.ubicacion_id === row.id).map((table) => ({ pk: stringId(table.pk), id: stringId(table.id), capacidad: table.capacidad, activa: table.activa })) })),
    resources: resources.rows.map((row) => ({ ...row, id: stringId(row.id) })),
  };
}

function environmentFromService(service: Awaited<ReturnType<typeof resolveRestaurantCloudRun>>): RestaurantEnvironment {
  const value = (name: string) => service.env.find((item) => item.name === name)?.value.trim();
  const boolean = (name: string) => ['1', 'true', 'yes', 'on'].includes(value(name)?.toLowerCase() || 'false');
  return { serviceName: service.name, etag: service.etag, mode: value('ALCHIFY_MODE')?.toLowerCase() || 'complete', voice: value('GEMINI_LIVE_VOICE') || 'Umbriel',
    dynamicGreeting: boolean('SALUDO_GRABACION'), durationOverride: null, durationVariable: null, transferEnabled: boolean('CALL_TRANSFER_ENABLED'), requestTimeoutSeconds: service.requestTimeoutSeconds };
}

export async function getConfigurationEditorData(id: string): Promise<ConfigurationEditorData> {
  await requireSession(); validateRestaurantId(id);
  const { configuration, pendingBatch, pendingTimeout } = await transaction(async (client) => {
    await client.query('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ');
    const configuration = await readConfiguration(client, id);
    const saved = await client.query(`SELECT batch_id, metadata FROM admin_audit_log WHERE restaurant_id = $1 AND action = 'restaurant.configuration_saved' ORDER BY id DESC LIMIT 1`, [id]);
    let pendingBatch: string | null = null;
    let pendingTimeout: number | undefined;
    if (saved.rows[0]?.metadata.version === digest(configuration)) {
      const finished = await client.query(`SELECT after_snapshot, metadata FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.deployment_finished' ORDER BY id DESC LIMIT 1`, [id, saved.rows[0].batch_id]);
      const requested = await client.query(`SELECT metadata FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.deployment_requested' ORDER BY id DESC LIMIT 1`, [id, saved.rows[0].batch_id]);
      if (finished.rows[0]?.after_snapshot?.status !== 'ready' || finished.rows[0]?.metadata.marker !== requested.rows[0]?.metadata.marker) {
        if (configuration.information.active) pendingBatch = saved.rows[0].batch_id;
        const parsedTimeout = requestTimeoutSchema.safeParse(saved.rows[0].metadata.requestTimeoutSeconds);
        if (parsedTimeout.success) pendingTimeout = parsedTimeout.data;
      }
    }
    return { configuration, pendingBatch, pendingTimeout };
  });
  let environment: RestaurantEnvironment | null = null, cloudError: string | undefined;
  try { environment = environmentFromService(await resolveRestaurantCloudRun(id)); }
  catch (error) { cloudError = (error as Error).message; }
  return { configuration, version: digest(configuration), environment, cloudError, pendingBatch,
    requestTimeoutSeconds: pendingTimeout ?? environment?.requestTimeoutSeconds };
}

export async function getConfigurationAsset(id: string, resourceId: string, period?: string | null) {
  await requireSession(); validateRestaurantId(id);
  if (!/^[1-9][0-9]*$/.test(resourceId)) throw new Error('Recurso no válido.');
  const data = await transaction(async (client) => {
    const row = await client.query('SELECT resource_type, object_path FROM restaurant_resources WHERE restaurant_id = $1 AND id = $2', [id, resourceId]);
    if (!row.rows[0]) throw new Error('El recurso no existe en este restaurante.');
    return row.rows[0] as { resource_type: string; object_path: string };
  });
  let path = data.object_path;
  if (period) {
    if (data.resource_type !== 'greeting_audio') throw new Error('El recurso no es un saludo grabado.');
    const environment = environmentFromService(await resolveRestaurantCloudRun(id));
    const variant = greetingVariantPath(path, environment.voice, period);
    if (!variant) throw new Error('La ruta no admite variantes de saludo.');
    path = variant;
  }
  try { return { ...await readDocumentObject(id, path), path }; }
  catch (error) { if (error instanceof StorageRequestError && error.status === 404) return { path, generation: '0', bytes: Buffer.alloc(0), contentType: 'application/octet-stream' }; throw error; }
}

type Context = Awaited<ReturnType<typeof auditContext>>;
async function audit(client: PoolClient, context: Context, id: string, batch: string, action: string, before: unknown, after: unknown, metadata: unknown = {}) {
  await client.query(`INSERT INTO admin_audit_log (batch_id, admin_user_id, username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot, metadata)
    VALUES ($1, $2, $3, $4, 'restaurant_configuration', $5, $5, $6::jsonb, $7::jsonb, $8::jsonb)`,
  [batch, context.session.id, context.session.username, action, id, JSON.stringify(before), JSON.stringify(after), JSON.stringify({ ...context.metadata, ...metadata as object })]);
}

function checkIds(before: RestaurantConfiguration, after: RestaurantConfiguration) {
  for (const section of ['schedule', 'exceptions', 'resources'] as const) {
    const ids = new Set(before[section].map((row) => row.id));
    if (after[section].some((row) => row.id !== null && !ids.has(row.id))) throw new Error('Un registro no pertenece a este restaurante. Recarga la configuración.');
  }
  const ids = new Set(before.locations.flatMap((l) => l.mesas.map((m) => m.pk)));
  if (after.locations.flatMap((l) => l.mesas).some((m) => m.pk !== null && !ids.has(m.pk))) throw new Error('Una mesa no pertenece a este restaurante.');
  for (const row of after.resources) {
    const old = before.resources.find((other) => other.id === row.id);
    if (row.sha256 !== (old?.sha256 ?? null)) throw new Error('El checksum se calcula automáticamente; recarga la configuración.');
  }
}

async function savePhysicalLayout(client: PoolClient, id: string, before: RestaurantConfiguration, after: RestaurantConfiguration) {
  const newTables = after.locations.flatMap((l) => l.mesas.map((m) => ({ ...m, ubicacion_id: l.id })));
  for (const location of before.locations) {
    for (const table of location.mesas) {
      const next = newTables.find((m) => m.pk !== null && m.pk === table.pk);
      if (next && next.ubicacion_id !== location.id) {
        const used = await client.query('SELECT 1 FROM reservas_mesas WHERE restaurant_id = $1 AND mesa_pk = $2 LIMIT 1', [id, table.pk]);
        if (used.rows.length) throw new Error(`La mesa ${table.id} tiene historial de reservas y no se puede trasladar.`);
      }
      if (next && next.capacidad < table.capacidad) {
        const used = await client.query(`SELECT 1 FROM reservas_mesas rm JOIN reservas r ON r.restaurant_id = rm.restaurant_id AND r.id = rm.reserva_id
          WHERE rm.restaurant_id = $1 AND rm.mesa_pk = $2 AND r.fin > now() AND r.estado IN ('pendiente', 'confirmada') LIMIT 1`, [id, table.pk]);
        if (used.rows.length) throw new Error(`La mesa ${table.id} tiene reservas futuras. No se puede reducir su capacidad.`);
      }
    }
  }
  if (after.information.numeracion_por_zona && !before.information.numeracion_por_zona) {
    await client.query('UPDATE restaurantes SET numeracion_por_zona = true WHERE id = $1', [id]);
  }
  for (const location of before.locations) if (after.locations.some((l) => (l.id === location.id && l.nombre !== location.nombre) || (l.id !== location.id && l.nombre === location.nombre))) await client.query('UPDATE ubicaciones SET nombre = $1 WHERE restaurant_id = $2 AND id = $3', [`__configuration_${randomUUID()}`, id, location.id]);
  for (const location of after.locations) await client.query(`INSERT INTO ubicaciones (restaurant_id, id, nombre) VALUES ($1, $2, $3)
    ON CONFLICT (restaurant_id, id) DO UPDATE SET nombre = EXCLUDED.nombre`, [id, location.id, location.nombre]);
  // Free removed numbers first; changing a display number never changes a PK.
  for (const location of before.locations) for (const table of location.mesas) {
    if (!newTables.some((m) => m.pk !== null && m.pk === table.pk)) {
      await client.query('DELETE FROM reservas_mesas WHERE restaurant_id = $1 AND mesa_pk = $2', [id, table.pk]);
      await client.query('DELETE FROM mesas WHERE restaurant_id = $1 AND pk = $2', [id, table.pk]);
    }
  }
  let temporary = [...before.locations.flatMap((l) => l.mesas), ...newTables].reduce((max, table) => table.id !== null && BigInt(table.id) > max ? BigInt(table.id) : max, 0n);
  for (const location of before.locations) for (const table of location.mesas) {
    const next = newTables.find((m) => m.pk !== null && m.pk === table.pk);
    if (next && (next.id !== table.id || next.ubicacion_id !== location.id)) {
      temporary += 1n;
      if (temporary > 9223372036854775807n) throw new Error('No hay números temporales disponibles para renumerar.');
      await client.query('UPDATE mesas SET id = $1 WHERE restaurant_id = $2 AND pk = $3', [String(temporary), id, table.pk]);
    }
  }
  await client.query("SELECT set_config('app.restaurant_id', $1, true)", [id]);
  for (const table of newTables.filter((m) => m.pk !== null)) {
    await client.query('UPDATE mesas SET id = $1, ubicacion_id = $2, capacidad = $3, activa = $4 WHERE restaurant_id = $5 AND pk = $6', [table.id, table.ubicacion_id, table.capacidad, table.activa, id, table.pk]);
  }
  // Explicit numbers precede automatically generated ones.
  for (const table of newTables.filter((m) => m.pk === null).sort((a, b) => Number(a.id === null) - Number(b.id === null))) {
    await client.query('INSERT INTO mesas (restaurant_id, id, ubicacion_id, capacidad, activa) VALUES ($1, $2, $3, $4, $5)', [id, table.id, table.ubicacion_id, table.capacidad, table.activa]);
  }
  for (const location of before.locations) if (!after.locations.some((l) => l.id === location.id)) {
    const used = await client.query('SELECT 1 FROM reservas WHERE restaurant_id = $1 AND ubicacion_id = $2 LIMIT 1', [id, location.id]);
    if (used.rows.length) throw new Error(`La ubicación ${location.nombre} tiene historial de reservas y no se puede eliminar.`);
    await client.query('DELETE FROM ubicaciones WHERE restaurant_id = $1 AND id = $2', [id, location.id]);
  }
}

async function saveRows(client: PoolClient, id: string, before: RestaurantConfiguration, after: RestaurantConfiguration) {
  for (const [section, table, fields] of [
    ['schedule', 'restaurant_schedule_periods', ['weekday', 'period_type', 'start_time', 'end_time']],
    ['exceptions', 'restaurant_schedule_exceptions', ['service_date', 'period_type', 'closed', 'start_time', 'end_time']],
    ['resources', 'restaurant_resources', ['resource_type', 'object_path', 'content_type', 'required', 'enabled', 'sort_order', 'sha256']],
  ] as const) {
    // Todas las tablas y columnas provienen de esta lista fija, nunca de la petición.
    for (const row of before[section]) if (!after[section].some((next) => next.id === row.id)) await client.query(`DELETE FROM ${table} WHERE restaurant_id = $1 AND id = $2`, [id, row.id]);
    if (section === 'resources') for (const row of before.resources) if (after.resources.some((next) => next.id === row.id && (next.object_path !== row.object_path || next.resource_type !== row.resource_type))) await client.query('UPDATE restaurant_resources SET object_path = $1 WHERE restaurant_id = $2 AND id = $3', [`__configuration_${randomUUID()}`, id, row.id]);
    for (const row of after[section]) {
      const record = row as unknown as Record<string, unknown>;
      const values = fields.map((field) => section === 'exceptions' && record.closed && (field === 'start_time' || field === 'end_time') ? null : record[field]);
      if (row.id) await client.query(`UPDATE ${table} SET ${fields.map((field, index) => `${field} = $${index + 1}`).join(', ')} WHERE restaurant_id = $${fields.length + 1} AND id = $${fields.length + 2}`, [...values, id, row.id]);
      else await client.query(`INSERT INTO ${table} (${fields.join(', ')}, restaurant_id) VALUES (${[...values, id].map((_, index) => `$${index + 1}`).join(', ')})`, [...values, id]);
    }
  }
}

type PreviousObject = Awaited<ReturnType<typeof readDocumentObject>>;
export async function saveRestaurantConfiguration(id: string, input: unknown, files: Map<string, Buffer>) {
  const context = await auditContext(); validateRestaurantId(id);
  const payload = configurationSaveSchema.parse(input);
  const service = await resolveRestaurantCloudRun(id);
  if (service.etag !== payload.etag) throw new Error('Cloud Run cambió desde que abriste la pestaña. Recarga antes de guardar.');
  const environment = environmentFromService(service), batch = randomUUID();
  const requestTimeoutSeconds = payload.requestTimeoutSeconds ?? service.requestTimeoutSeconds;
  const proposed = payload.configuration;
  if (proposed.information.active && environment.mode !== 'integrated' && (!proposed.locations.length || !proposed.schedule.some((s) => s.period_type === 'kitchen'))) throw new Error('Un restaurante activo necesita ubicaciones y horario de cocina.');
  const rollback: Array<{ path: string; generation: string; previous: PreviousObject | null }> = [];
  let storagePromise: ReturnType<typeof createDocumentStorage> | undefined;
  const storage = () => storagePromise ??= createDocumentStorage(id, service);
  try {
    const result = await transaction(async (client) => {
      const before = await readConfiguration(client, id, true);
      if (digest(before) !== payload.version) throw new Error('La configuración cambió en otra ventana. Recarga antes de guardar.');
      checkIds(before, proposed);
      const allowedPaths = new Set(proposed.resources.map((r) => r.object_path));
      for (const resource of proposed.resources.filter((r) => r.resource_type === 'greeting_audio')) for (const period of GREETING_PERIODS) {
        const path = greetingVariantPath(resource.object_path, environment.voice, period); if (path) allowedPaths.add(path);
      }
      if (new Set(payload.uploads.map((u) => u.path)).size !== payload.uploads.length || new Set(payload.uploads.map((u) => u.field)).size !== payload.uploads.length) throw new Error('Hay archivos duplicados.');
      if (payload.uploads.some((u) => !allowedPaths.has(u.path) || !files.has(u.field)) || files.size !== payload.uploads.length) throw new Error('Un archivo no corresponde a los recursos configurados.');
      const objects = new Map<string, { bytes: Buffer; previous: PreviousObject | null; contentType: string }>();
      const readObject = async (path: string) => {
        try { return await (await storage()).read(path); }
        catch (error) { if (error instanceof StorageRequestError && error.status === 404) return null; throw error; }
      };
      for (const upload of payload.uploads) {
        const previous = await readObject(upload.path);
        if ((previous?.generation ?? '0') !== upload.generation) throw new Error(`El archivo ${upload.path} cambió. Recárgalo antes de guardar.`);
        const bytes = files.get(upload.field)!;
        const resource = proposed.resources.find((r) => r.object_path === upload.path) || { resource_type: 'greeting_audio' as const, object_path: upload.path };
        const validated = await validateResourceBytes(resource, bytes);
        objects.set(upload.path, { bytes, previous, contentType: validated.contentType });
      }
      const active = proposed.resources.filter((r) => r.enabled);
      if (proposed.information.active && active.filter((r) => r.resource_type === 'system_prompt').length !== 1) throw new Error('Debe existir exactamente un prompt principal habilitado.');
      if (proposed.information.active && !environment.dynamicGreeting && active.filter((r) => r.resource_type === 'greeting_audio').length !== 1) throw new Error('El modo grabado necesita exactamente un recurso de saludo habilitado.');
      for (const resource of proposed.resources) {
        let object = objects.get(resource.object_path);
        const old = before.resources.find((r) => r.id === resource.id);
        if (!object && (resource.enabled || old?.object_path !== resource.object_path)) {
          const previous = await readObject(resource.object_path);
          if (!previous) {
            // Generated greetings do not consume WAV resources, even if a legacy
            // resource still carries the required flag. Match backend readiness.
            const required = resource.resource_type === 'greeting_audio'
              ? !environment.dynamicGreeting
              : resource.required || resource.resource_type === 'system_prompt';
            if (required) throw new Error(`No existe el recurso ${resource.object_path}. Selecciona un archivo para subirlo.`);
            continue;
          }
          const validated = await validateResourceBytes(resource, previous.bytes);
          if (old?.object_path === resource.object_path && resource.sha256 && resourceDigest(previous.bytes) !== resource.sha256) throw new Error(`El checksum de ${resource.object_path} no coincide. Carga el archivo y vuelve a guardarlo.`);
          object = { bytes: previous.bytes, previous, contentType: validated.contentType };
        }
        if (object) { resource.sha256 = resourceDigest(object.bytes); resource.content_type = object.contentType; }
      }
      // Validar también las variantes existentes que tendrán prioridad sobre el WAV general.
      for (const resource of active.filter((r) => r.resource_type === 'greeting_audio')) for (const period of GREETING_PERIODS) {
        const path = greetingVariantPath(resource.object_path, environment.voice, period);
        if (path && !objects.has(path)) { const existing = await readObject(path); if (existing) await validateResourceBytes({ resource_type: 'greeting_audio', object_path: path }, existing.bytes); }
      }
      for (const [path, object] of objects) {
        const uploaded = await (await storage()).write(path, object.bytes, object.previous?.generation ?? '0', object.contentType);
        rollback.push({ path, generation: uploaded.generation, previous: object.previous });
      }
      await savePhysicalLayout(client, id, before, proposed);
      await saveRows(client, id, before, proposed);
      await client.query(`UPDATE restaurantes SET ${INFORMATION_FIELDS.map((field, index) => `${field} = $${index + 1}`).join(', ')}, updated_at = now() WHERE id = $${INFORMATION_FIELDS.length + 1}`, [...INFORMATION_FIELDS.map((field) => proposed.information[field]), id]);
      const after = await readConfiguration(client, id);
      const version = digest(after);
      await audit(client, context, id, batch, 'restaurant.configuration_saved',
        { ...before, requestTimeoutSeconds: service.requestTimeoutSeconds }, { ...after, requestTimeoutSeconds },
        { version, service: service.name, environmentVersion: digest(service.env), requestTimeoutSecondsBefore: service.requestTimeoutSeconds, requestTimeoutSeconds, files: rollback.map((o) => ({ path: o.path, before_generation: o.previous?.generation ?? null, after_generation: o.generation })), deployment: after.information.active ? 'pending' : 'inactive' });
      return { configuration: after, version, environment, requestTimeoutSeconds, batchId: batch, inactive: !after.information.active };
    });
    return result;
  } catch (error) {
    const failures: string[] = [];
    for (const object of rollback.toReversed()) {
      try {
        if (object.previous) await (await storage()).write(object.path, object.previous.bytes, object.generation, object.previous.contentType);
        else await (await storage()).delete(object.path, object.generation);
      } catch { failures.push(object.path); }
    }
    if (failures.length) {
      await transaction((client) => audit(client, context, id, batch, 'restaurant.storage_restore_failed', null, { paths: failures }));
      throw new Error(`No se guardó la configuración y no se pudieron restaurar estos archivos: ${failures.join(', ')}. Revisa Storage antes de reintentar.`);
    }
    throw error;
  }
}

async function savedBatch(client: PoolClient, id: string, batch: string) {
  if (!z.uuid().safeParse(batch).success) throw new Error('Guardado no válido.');
  const saved = await client.query(`SELECT metadata FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.configuration_saved' ORDER BY id DESC LIMIT 1`, [id, batch]);
  if (!saved.rows[0]) throw new Error('El guardado no pertenece a este restaurante.');
  const current = await readConfiguration(client, id, true);
  const latest = await client.query(`SELECT batch_id FROM admin_audit_log WHERE restaurant_id = $1 AND action = 'restaurant.configuration_saved' ORDER BY id DESC LIMIT 1`, [id]);
  if (latest.rows[0]?.batch_id !== batch) throw new Error('Hay un guardado posterior. Recarga antes de desplegar.');
  if (saved.rows[0].metadata.version !== digest(current)) throw new Error('Hay cambios posteriores a este guardado. Recarga antes de desplegar.');
  if (!current.information.active) throw new Error('El restaurante está inactivo; no se puede desplegar una revisión.');
  return saved.rows[0].metadata as { version: string; service: string; environmentVersion: string; requestTimeoutSeconds?: number; requestTimeoutSecondsBefore?: number };
}

export async function deployRestaurantConfiguration(id: string, batch: string) {
  const context = await auditContext(); validateRestaurantId(id);
  // Registrar la intención antes de tocar Google Cloud. Si la auditoría falla, no desplegar.
  const attempt = await transaction(async (client) => {
    const saved = await savedBatch(client, id, batch);
    const previous = await client.query(`SELECT metadata FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.deployment_requested' ORDER BY id DESC LIMIT 1`, [id, batch]);
    if (previous.rows[0]) {
      const started = await client.query(`SELECT metadata FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.deployment_started' AND metadata->>'marker' = $3 ORDER BY id DESC LIMIT 1`, [id, batch, previous.rows[0].metadata.marker]);
      const status = await restaurantRevisionStatus(saved.service, id, started.rows[0]?.metadata.operation ?? null, previous.rows[0].metadata.marker, saved.requestTimeoutSeconds);
      if (status.status !== 'failed') {
        await recordDeploymentFinished(client, context, id, batch, previous.rows[0].metadata.marker, status);
        return { reused: true as const, status };
      }
    }
    const service = await resolveRestaurantCloudRun(id);
    if (service.name !== saved.service) throw new Error('El servicio del restaurante cambió. Recarga antes de desplegar.');
    if (digest(service.env) !== saved.environmentVersion) throw new Error('Las variables de entorno cambiaron desde el guardado. Recarga y revisa la configuración antes de desplegar.');
    if (saved.requestTimeoutSecondsBefore !== undefined && service.requestTimeoutSeconds !== saved.requestTimeoutSecondsBefore && service.requestTimeoutSeconds !== saved.requestTimeoutSeconds) {
      throw new Error('El límite de conexión cambió desde el guardado. Recarga antes de desplegar.');
    }
    // Cada reintento necesita un valor distinto para forzar otra revisión.
    const marker = `${batch}:${randomUUID()}`;
    await audit(client, context, id, batch, 'restaurant.deployment_requested', null, null, { marker, service: service.name, requestTimeoutSeconds: saved.requestTimeoutSeconds });
    return { reused: false as const, marker, serviceName: service.name, etag: service.etag, requestTimeoutSeconds: saved.requestTimeoutSeconds };
  });
  if (attempt.reused) return { batchId: batch, ...attempt.status };
  return transaction(async (client) => {
    await savedBatch(client, id, batch);
    const latest = await client.query(`SELECT metadata FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.deployment_requested' ORDER BY id DESC LIMIT 1`, [id, batch]);
    if (latest.rows[0]?.metadata.marker !== attempt.marker) return { batchId: batch, status: 'pending' as const };
    const operation = await startRestaurantRevision(attempt.serviceName, id, attempt.marker, attempt.etag, attempt.requestTimeoutSeconds);
    await audit(client, context, id, batch, 'restaurant.deployment_started', null, null, { operation, marker: attempt.marker, service: attempt.serviceName });
    return { batchId: batch, status: 'pending' as const };
  });
}

async function recordDeploymentFinished(client: PoolClient, context: Context, id: string, batch: string, marker: string, status: Awaited<ReturnType<typeof restaurantRevisionStatus>>) {
  if (status.status === 'pending') return;
  const recorded = await client.query(`SELECT after_snapshot FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.deployment_finished' AND metadata->>'marker' = $3 ORDER BY id DESC LIMIT 1`, [id, batch, marker]);
  if (recorded.rows[0]?.after_snapshot?.status !== status.status) await audit(client, context, id, batch, 'restaurant.deployment_finished', null, status, { marker });
}

export async function getRestaurantDeploymentStatus(id: string, batch: string) {
  const context = await auditContext(); validateRestaurantId(id);
  return transaction(async (client) => {
    const saved = await savedBatch(client, id, batch);
    const requested = await client.query(`SELECT metadata FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.deployment_requested' ORDER BY id DESC LIMIT 1`, [id, batch]);
    if (!requested.rows[0]) return { status: 'failed' as const, error: 'La configuración está guardada, pero el despliegue no se inició. Puedes reintentarlo.' };
    const { marker } = requested.rows[0].metadata;
    const started = await client.query(`SELECT metadata FROM admin_audit_log WHERE restaurant_id = $1 AND batch_id = $2 AND action = 'restaurant.deployment_started' AND metadata->>'marker' = $3 ORDER BY id DESC LIMIT 1`, [id, batch, marker]);
    // El marcador permite recuperar el estado incluso si la respuesta o el registro de la operación se perdieron.
    const status = await restaurantRevisionStatus(saved.service, id, started.rows[0]?.metadata.operation ?? null, marker, saved.requestTimeoutSeconds);
    await recordDeploymentFinished(client, context, id, batch, marker, status);
    return status;
  });
}
