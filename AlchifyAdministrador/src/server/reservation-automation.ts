'use server';
import { auditContext, requireSession } from './auth';
import { transaction } from './db';
import { resolveRestaurantCloudRun } from './cloud-run';
export type AutomationPolicy = { max_people: number; notice_enabled: boolean; notice_minutes: number };
async function fallback(id: string): Promise<AutomationPolicy> {
  if (!/^[a-z0-9-]{1,64}$/.test(id)) throw new Error('Restaurante no válido.');
  const service = await resolveRestaurantCloudRun(id);
  const env = (name: string) => service.env.find((item) => item.name === name)?.value.trim();
  const threshold = Number(env('ASSISTANT_MAX_PARTY_SIZE') ?? 20);
  const minutes = Number(env('MIN_BOOKING_NOTICE_MINUTES') || 0);
  return { max_people: Math.max(0, threshold - 1), notice_enabled: minutes > 0, notice_minutes: minutes };
}
function effective(row: Record<string, unknown>, defaults: AutomationPolicy): AutomationPolicy {
  return { max_people: (row.assistant_max_people ?? defaults.max_people) as number,
    notice_enabled: (row.booking_notice_enabled ?? defaults.notice_enabled) as boolean,
    notice_minutes: (row.booking_notice_minutes ?? defaults.notice_minutes) as number };
}
function valid(p: AutomationPolicy) {
  if (!p || !Number.isInteger(p.max_people) || p.max_people < 0 || p.max_people > 1000 || typeof p.notice_enabled !== 'boolean' || !Number.isInteger(p.notice_minutes) || p.notice_minutes < 0 || p.notice_minutes > 525600 || (p.notice_enabled && p.notice_minutes < 1)) throw new Error('Revisa el máximo de personas y la antelación en minutos.');
}
export async function getReservationAutomation(id: string) {
  await requireSession();
  const defaults = await fallback(id);
  return transaction(async (client) => {
    const result = await client.query('SELECT assistant_max_people, booking_notice_enabled, booking_notice_minutes FROM restaurantes WHERE id = $1', [id]);
    if (!result.rows[0]) throw new Error('El restaurante no existe.');
    return effective(result.rows[0], defaults);
  });
}
export async function saveReservationAutomation(id: string, values: AutomationPolicy, expected: AutomationPolicy) {
  try {
    const context = await auditContext(); valid(values); valid(expected);
    const defaults = await fallback(id);
    return await transaction(async (client) => {
      const result = await client.query('SELECT assistant_max_people, booking_notice_enabled, booking_notice_minutes FROM restaurantes WHERE id = $1 FOR UPDATE', [id]);
      if (!result.rows[0]) throw new Error('El restaurante no existe.');
      const before = effective(result.rows[0], defaults);
      if (before.max_people !== expected.max_people || before.notice_enabled !== expected.notice_enabled || before.notice_minutes !== expected.notice_minutes) throw new Error('La configuración ha cambiado. Recarga y vuelve a intentarlo.');
      await client.query('UPDATE restaurantes SET assistant_max_people = $1, booking_notice_enabled = $2, booking_notice_minutes = $3, updated_at = now() WHERE id = $4', [values.max_people, values.notice_enabled, values.notice_minutes, id]);
      await client.query(`INSERT INTO admin_audit_log (admin_user_id, username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot, metadata)
        VALUES ($1, $2, 'reservation_automation.updated', 'restaurant', $3, $3, $4::jsonb, $5::jsonb, $6::jsonb)`,
      [context.session.id, context.session.username, id, JSON.stringify(before), JSON.stringify(values), JSON.stringify(context.metadata)]);
      return { values };
    });
  } catch (reason) { return { error: reason instanceof Error ? reason.message : 'No se pudo guardar.' }; }
}
