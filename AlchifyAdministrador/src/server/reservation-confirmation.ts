'use server';

import { auditContext, requireSession } from './auth';
import { transaction } from './db';
import { resolveRestaurantCloudRun } from './cloud-run';

async function environment(id: string) {
  if (!/^[a-z0-9-]{1,64}$/.test(id)) throw new Error('Restaurante no válido.');
  const service = await resolveRestaurantCloudRun(id);
  const value = (name: string) => service.env.find((item) => item.name === name)?.value.trim().toLowerCase();
  return { enabled: (value('ALCHIFY_MODE') || 'complete') === 'complete', fallback: value('RESERVATIONS_REQUIRE_CONFIRMATION') === 'true' };
}

export async function getReservationConfirmation(id: string) {
  await requireSession();
  const env = await environment(id);
  return transaction(async (client) => {
    const result = await client.query('SELECT reservations_require_confirmation FROM restaurantes WHERE id = $1', [id]);
    if (!result.rows[0]) throw new Error('El restaurante no existe.');
    return { required: result.rows[0].reservations_require_confirmation ?? env.fallback, enabled: env.enabled };
  });
}

export async function saveReservationConfirmation(id: string, required: boolean, expected: boolean) {
  try {
    const context = await auditContext();
    if (typeof required !== 'boolean' || typeof expected !== 'boolean') throw new Error('La política debe ser true o false.');
    const env = await environment(id);
    if (!env.enabled) throw new Error('Las reservas de este restaurante las gestiona el proveedor externo.');
    return await transaction(async (client) => {
      const result = await client.query('SELECT reservations_require_confirmation FROM restaurantes WHERE id = $1 FOR UPDATE', [id]);
      if (!result.rows[0]) throw new Error('El restaurante no existe.');
      const before = result.rows[0].reservations_require_confirmation ?? env.fallback;
      if (before !== expected) throw new Error('La configuración ha cambiado. Recarga y vuelve a intentarlo.');
      await client.query('UPDATE restaurantes SET reservations_require_confirmation = $1, updated_at = now() WHERE id = $2', [required, id]);
      await client.query(`INSERT INTO admin_audit_log (admin_user_id, username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot, metadata)
        VALUES ($1, $2, 'reservation_confirmation.updated', 'restaurant', $3, $3, $4::jsonb, $5::jsonb, $6::jsonb)`,
      [context.session.id, context.session.username, id, JSON.stringify({ required: before }), JSON.stringify({ required }), JSON.stringify(context.metadata)]);
      return { required, enabled: true };
    });
  } catch (reason) { return { error: reason instanceof Error ? reason.message : 'No se pudo guardar la configuración.' }; }
}
