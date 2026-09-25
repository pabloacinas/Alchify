import 'server-only';

import { createHash } from 'node:crypto';
import { auditContext, requireSession } from './auth';
import { query, transaction } from './db';
import { deleteDocumentObject, readDocumentObject, writeDocumentObject } from './document-storage';

export type AdminDocument = {
  id: string;
  restaurant_id: string;
  resource_type: string;
  object_path: string;
  content_type: string | null;
  enabled: boolean;
  required: boolean;
  sha256: string | null;
};

const documentResourceFilter = `resource_type IN ('system_prompt', 'restaurant_instructions', 'context_document')`;

const digest = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex');
const editable = (path: string) => /\.(txt|md)$/i.test(path);
const versionValid = (version: string) => /^[a-f0-9]{64}$/.test(version);

function validateRestaurant(restaurantId: string) {
  if (!/^[a-z0-9-]{1,64}$/.test(restaurantId)) throw new Error('Restaurante no válido.');
}

async function lockedDocument(client: import('pg').PoolClient, restaurantId: string, documentId: number) {
  const result = await client.query<AdminDocument>(
    `SELECT id, restaurant_id, resource_type, object_path, content_type, enabled, required, sha256
     FROM restaurant_resources WHERE id = $1 AND restaurant_id = $2 AND ${documentResourceFilter} FOR UPDATE`,
    [documentId, restaurantId],
  );
  if (!result.rows[0]) throw new Error('El documento no existe en este restaurante.');
  return result.rows[0];
}

async function audit(client: import('pg').PoolClient, context: Awaited<ReturnType<typeof auditContext>>, action: string, restaurantId: string, documentId: string | number, before: unknown, after: unknown) {
  await client.query(
    `INSERT INTO admin_audit_log (admin_user_id, username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot, metadata)
     VALUES ($1, $2, $3, 'restaurant_resource', $4, $5, $6::jsonb, $7::jsonb, $8::jsonb)`,
    [context.session.id, context.session.username, action, String(documentId), restaurantId, JSON.stringify(before), JSON.stringify(after), JSON.stringify(context.metadata)],
  );
}

export async function listAdminDocuments(restaurantId: string) {
  await requireSession();
  validateRestaurant(restaurantId);
  return query<AdminDocument>(
    `SELECT id, restaurant_id, resource_type, object_path, content_type, enabled, required, sha256
     FROM restaurant_resources WHERE restaurant_id = $1 AND ${documentResourceFilter} ORDER BY sort_order, object_path`,
    [restaurantId],
  );
}

export async function getAdminDocument(restaurantId: string, documentId: number) {
  await requireSession();
  validateRestaurant(restaurantId);
  if (!Number.isSafeInteger(documentId) || documentId <= 0) throw new Error('Documento no válido.');
  const rows = await query<AdminDocument>(
    `SELECT id, restaurant_id, resource_type, object_path, content_type, enabled, required, sha256
     FROM restaurant_resources WHERE id = $1 AND restaurant_id = $2 AND ${documentResourceFilter}`,
    [documentId, restaurantId],
  );
  const document = rows[0];
  if (!document) throw new Error('El documento no existe en este restaurante.');
  const object = await readDocumentObject(restaurantId, document.object_path);
  return {
    ...document,
    bytes: object.bytes,
    version: digest(object.bytes),
    editable: editable(document.object_path) && document.enabled,
    deletable: document.resource_type === 'context_document' && !document.required,
  };
}

export async function createAdminDocument(restaurantId: string, filename: string, content: string) {
  const context = await auditContext();
  validateRestaurant(restaurantId);
  if (!/^[a-z0-9][a-z0-9_-]{0,79}\.txt$/.test(filename)) throw new Error('El nombre debe ser un archivo .txt válido.');
  if (!content.trim() || content.length > 100_000) throw new Error('El contenido debe tener entre 1 y 100.000 caracteres.');
  const path = `context/${filename}`;
  const bytes = Buffer.from(content, 'utf8');
  let uploadedGeneration: string | null = null;
  try {
    return await transaction(async (client) => {
      const restaurant = await client.query('SELECT id FROM restaurantes WHERE id = $1 FOR SHARE', [restaurantId]);
      if (!restaurant.rows[0]) throw new Error('El restaurante no existe.');
      const duplicate = await client.query('SELECT id FROM restaurant_resources WHERE restaurant_id = $1 AND resource_type = $2 AND object_path = $3', [restaurantId, 'context_document', path]);
      if (duplicate.rows[0]) throw new Error('Ya existe un documento con ese nombre.');
      const object = await writeDocumentObject(restaurantId, path, bytes, '0', 'text/plain; charset=utf-8');
      uploadedGeneration = object.generation;
      const saved = await client.query<AdminDocument>(
        `INSERT INTO restaurant_resources (restaurant_id, resource_type, object_path, content_type, required, enabled, sort_order, sha256)
         VALUES ($1, 'context_document', $2, 'text/plain', false, true, 100, $3)
         RETURNING id, restaurant_id, resource_type, object_path, content_type, enabled, required, sha256`,
        [restaurantId, path, digest(bytes)],
      );
      const row = saved.rows[0];
      await audit(client, context, 'document.created', restaurantId, row.id, null, row);
      return row;
    });
  } catch (error) {
    if (uploadedGeneration) {
      try { await deleteDocumentObject(restaurantId, path, uploadedGeneration); } catch { /* Conservar el error original. */ }
    }
    throw error;
  }
}

export async function updateAdminDocument(restaurantId: string, documentId: number, content: string, version: string) {
  const context = await auditContext();
  validateRestaurant(restaurantId);
  if (!Number.isSafeInteger(documentId) || documentId <= 0 || !versionValid(version)) throw new Error('Documento o versión no válidos.');
  if (!content.trim() || content.length > 100_000) throw new Error('El contenido debe tener entre 1 y 100.000 caracteres.');
  let rollback: { path: string; bytes: Buffer; generation: string; contentType: string } | null = null;
  try {
    return await transaction(async (client) => {
      const row = await lockedDocument(client, restaurantId, documentId);
      if (!row.enabled || !editable(row.object_path)) throw new Error('Este documento es de solo lectura.');
      const previous = await readDocumentObject(restaurantId, row.object_path);
      if (digest(previous.bytes) !== version) throw new Error('El documento cambió. Recarga antes de guardar.');
      const bytes = Buffer.from(content, 'utf8');
      const nextHash = digest(bytes);
      const contentType = row.content_type || 'text/plain';
      const uploaded = await writeDocumentObject(restaurantId, row.object_path, bytes, previous.generation, `${contentType}; charset=utf-8`);
      rollback = { path: row.object_path, bytes: previous.bytes, generation: uploaded.generation, contentType };
      await client.query('UPDATE restaurant_resources SET sha256 = $1 WHERE id = $2 AND restaurant_id = $3', [nextHash, row.id, restaurantId]);
      const after = { ...row, sha256: nextHash };
      await audit(client, context, 'document.updated', restaurantId, row.id, row, after);
      return after;
    });
  } catch (error) {
    if (rollback) {
      const { path, bytes, generation, contentType } = rollback;
      try { await writeDocumentObject(restaurantId, path, bytes, generation, `${contentType}; charset=utf-8`); } catch { /* No pisar otra edición concurrente. */ }
    }
    throw error;
  }
}

export async function deleteAdminDocument(restaurantId: string, documentId: number, version: string) {
  const context = await auditContext();
  validateRestaurant(restaurantId);
  if (!Number.isSafeInteger(documentId) || documentId <= 0 || !versionValid(version)) throw new Error('Documento o versión no válidos.');
  let rollback: { path: string; bytes: Buffer; contentType: string } | null = null;
  try {
    await transaction(async (client) => {
      const row = await lockedDocument(client, restaurantId, documentId);
      if (row.resource_type !== 'context_document' || row.required) throw new Error('Este documento no se puede eliminar.');
      const previous = await readDocumentObject(restaurantId, row.object_path);
      if (digest(previous.bytes) !== version) throw new Error('El documento cambió. Recarga antes de eliminar.');
      await deleteDocumentObject(restaurantId, row.object_path, previous.generation);
      rollback = { path: row.object_path, bytes: previous.bytes, contentType: previous.contentType };
      await client.query('DELETE FROM restaurant_resources WHERE id = $1 AND restaurant_id = $2', [documentId, restaurantId]);
      await audit(client, context, 'document.deleted', restaurantId, documentId, row, null);
    });
  } catch (error) {
    if (rollback) {
      const { path, bytes, contentType } = rollback;
      try { await writeDocumentObject(restaurantId, path, bytes, '0', contentType); } catch { /* No pisar otra edición concurrente. */ }
    }
    throw error;
  }
}
