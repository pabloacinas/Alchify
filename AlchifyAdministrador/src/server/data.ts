import 'server-only';

import { query } from './db';
export { addMonths, calculateEstimate, currentCycle, dateOnly } from './billing';
import { calculateEstimate, calendarDate, currentCycle, dateOnly } from './billing';
import { fixedMinor, variableLines, type Agreement } from './payment-contract';
import type { AuditEntry, Component, ConsumptionPreview, DashboardData, PlanDetail, PlanSummary, Restaurant, UsageEvent } from '@/lib/types';

const numberValue = (value: unknown) => Number(value ?? 0);

function mapComponent(row: Record<string, unknown>): Component {
  return {
    id: Number(row.id), code: String(row.code), name: String(row.name), description: row.description ? String(row.description) : '',
    fixed_fee: numberValue(row.fixed_fee), meter_code: row.meter_code ? String(row.meter_code) : '', included_units: numberValue(row.included_units),
    unit_label: row.unit_label ? String(row.unit_label) : 'unidades', overage_unit_price: numberValue(row.overage_unit_price),
    is_addon: Boolean(row.is_addon), enabled: Boolean(row.enabled), sort_order: Number(row.sort_order ?? 0),
  };
}

async function activePlanRows() {
  return query<Record<string, unknown>>(`
    SELECT p.id, p.name, p.description, p.currency, p.active, p.updated_at,
      COUNT(DISTINCT s.id)::int AS subscription_count,
      COUNT(DISTINCT bsr.restaurant_id)::int AS restaurant_count,
      COALESCE((SELECT SUM(c2.fixed_fee) FROM billing_plan_components c2 WHERE c2.plan_id = p.id AND c2.enabled), 0) AS monthly_fixed
    FROM billing_plans p
    LEFT JOIN billing_subscriptions s ON s.plan_id = p.id AND s.active = true AND (s.cancellation_effective_at IS NULL OR s.cancellation_effective_at>now())
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL AND (bsr.cancellation_effective_at IS NULL OR bsr.cancellation_effective_at>now())
    LEFT JOIN billing_plan_components c ON c.plan_id = p.id
    GROUP BY p.id
    ORDER BY p.active DESC, p.name, p.id
  `);
}

function mapPlanSummary(row: Record<string, unknown>): PlanSummary {
  return {
    id: String(row.id), name: String(row.name), description: row.description ? String(row.description) : null,
    currency: String(row.currency ?? 'EUR'), active: Boolean(row.active), subscription_count: Number(row.subscription_count ?? 0),
    restaurant_count: Number(row.restaurant_count ?? 0), monthly_fixed: numberValue(row.monthly_fixed), updated_at: new Date(String(row.updated_at)).toISOString(),
  };
}

export async function getDashboard(): Promise<DashboardData> {
  const [plansRows, restaurantsRows, eventCountRows] = await Promise.all([
    activePlanRows(),
    query<Record<string, unknown>>(`
      SELECT r.id, r.name, r.timezone, s.id AS subscription_id, s.starts_on, s.billing_interval_months, s.period_end,s.payment_provider,s.agreement_snapshot,
        bsr.cancellation_effective_at,p.id AS plan_id, p.name AS plan_name,
        COALESCE((SELECT SUM(c.fixed_fee) FROM billing_plan_components c WHERE c.plan_id = p.id AND c.enabled), 0) AS fixed_monthly,
        COALESCE((SELECT SUM(u.quantity) FROM billing_usage_events u WHERE u.subscription_id = s.id AND u.restaurant_id = r.id), 0) AS used_units
      FROM restaurantes r
      LEFT JOIN billing_subscription_restaurants bsr ON bsr.restaurant_id = r.id AND bsr.left_at IS NULL AND (bsr.cancellation_effective_at IS NULL OR bsr.cancellation_effective_at>now())
      LEFT JOIN billing_subscriptions s ON s.id = bsr.subscription_id AND s.active = true AND (s.cancellation_effective_at IS NULL OR s.cancellation_effective_at>now())
      LEFT JOIN billing_plans p ON p.id = s.plan_id AND (p.active = true OR s.payment_provider='stripe')
      ORDER BY r.name, r.id
    `),
    query<{ count: number }>('SELECT COUNT(*)::int AS count FROM billing_usage_events'),
  ]);
  const plans = plansRows.map(mapPlanSummary);
  const restaurants = restaurantsRows.map((row) => ({
    id: String(row.id), name: String(row.name), timezone: String(row.timezone ?? 'Europe/Madrid'), subscription_id: row.subscription_id ? Number(row.subscription_id) : null,
    plan_id: row.plan_id ? String(row.plan_id) : null, plan_name: row.agreement_snapshot ? (row.agreement_snapshot as Agreement).name : row.plan_name ? String(row.plan_name) : null,
    fixed_monthly: row.agreement_snapshot ? fixedMinor(row.agreement_snapshot as Agreement)/100/Number(row.billing_interval_months) : numberValue(row.fixed_monthly),
    used_units: numberValue(row.used_units), next_charge_on: row.cancellation_effective_at ? null : row.payment_provider==='stripe' ? (row.period_end ? new Date(String(row.period_end)).toISOString() : null) : row.starts_on && row.billing_interval_months ? currentCycle(dateOnly(row.starts_on as string | Date), Number(row.billing_interval_months), calendarDate(new Date(), String(row.timezone))).end : null,
  }));
  return {
    restaurants, plans,
    totals: { restaurants: restaurants.length, activePlans: plans.filter((plan) => plan.active).length, monthlyFixed: plans.reduce((sum, plan) => sum + plan.monthly_fixed, 0), usageEvents: Number(eventCountRows[0]?.count ?? 0) },
  };
}

export async function getPlanDetail(planId: string): Promise<PlanDetail | null> {
  const plans = await query<Record<string, unknown>>(`
    SELECT p.id, p.name, p.description, p.currency, p.active, p.updated_at,
      COUNT(DISTINCT s.id)::int AS subscription_count, COUNT(DISTINCT bsr.restaurant_id)::int AS restaurant_count,
      COALESCE((SELECT SUM(c2.fixed_fee) FROM billing_plan_components c2 WHERE c2.plan_id = p.id AND c2.enabled), 0) AS monthly_fixed
    FROM billing_plans p LEFT JOIN billing_subscriptions s ON s.plan_id = p.id AND s.active = true AND (s.cancellation_effective_at IS NULL OR s.cancellation_effective_at>now())
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL AND (bsr.cancellation_effective_at IS NULL OR bsr.cancellation_effective_at>now()) LEFT JOIN billing_plan_components c ON c.plan_id = p.id
    WHERE p.id = $1 GROUP BY p.id
  `, [planId]);
  if (!plans[0]) return null;
  const [components, subscriptions] = await Promise.all([
    query<Record<string, unknown>>('SELECT * FROM billing_plan_components WHERE plan_id = $1 ORDER BY sort_order, id', [planId]),
    query<Record<string, unknown>>(`
      SELECT s.*,
        COALESCE(json_agg(json_build_object('id', r.id, 'name', r.name, 'timezone', r.timezone) ORDER BY r.name) FILTER (WHERE r.id IS NOT NULL), '[]') AS members
      FROM billing_subscriptions s LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL AND (bsr.cancellation_effective_at IS NULL OR bsr.cancellation_effective_at>now()) LEFT JOIN restaurantes r ON r.id = bsr.restaurant_id
      WHERE s.plan_id = $1 GROUP BY s.id ORDER BY s.active DESC, s.id DESC
    `, [planId]),
  ]);
  return {
    ...mapPlanSummary(plans[0]),
    components: components.map(mapComponent),
    subscriptions: subscriptions.map((row) => ({
      id: Number(row.id), plan_id: String(row.plan_id), display_name: row.display_name ? String(row.display_name) : null,
      payment_provider:String(row.payment_provider),cancellation_effective_at:row.cancellation_effective_at?new Date(String(row.cancellation_effective_at)).toISOString():null,
      starts_on: dateOnly(row.starts_on as string | Date), billing_interval_months: Number(row.billing_interval_months), active: Boolean(row.active), updated_at: new Date(String(row.updated_at)).toISOString(), members: (row.members as Restaurant[] | null) ?? [],
    })),
  };
}

export async function getRestaurants(): Promise<Restaurant[]> {
  const rows = await query<Record<string, unknown>>('SELECT id, name, timezone FROM restaurantes ORDER BY name, id');
  return rows.map((row) => ({ id: String(row.id), name: String(row.name), timezone: String(row.timezone ?? 'Europe/Madrid') }));
}

export async function getUsageEvents(): Promise<UsageEvent[]> {
  const rows = await query<Record<string, unknown>>(`
    SELECT u.id, u.subscription_id, u.restaurant_id, r.name AS restaurant_name, u.meter_code, u.quantity,
      u.occurred_at, u.source, u.reference, u.details, u.updated_at
    FROM billing_usage_events u JOIN restaurantes r ON r.id = u.restaurant_id
    ORDER BY u.occurred_at DESC, u.id DESC LIMIT 500
  `);
  return rows.map((row) => ({ id: Number(row.id), subscription_id: Number(row.subscription_id), restaurant_id: String(row.restaurant_id), restaurant_name: String(row.restaurant_name), meter_code: String(row.meter_code), quantity: numberValue(row.quantity), occurred_at: new Date(String(row.occurred_at)).toISOString(), source: String(row.source), reference: row.reference ? String(row.reference) : null, details: (row.details as Record<string, never>) ?? {}, updated_at: new Date(String(row.updated_at)).toISOString() }));
}

export async function getSubscriptionOptions() {
  const rows = await query<Record<string, unknown>>(`
    SELECT s.id, s.plan_id, p.name AS plan_name, s.display_name, s.active,
      COALESCE(json_agg(json_build_object('id', r.id, 'name', r.name) ORDER BY r.name) FILTER (WHERE r.id IS NOT NULL), '[]') AS members
    FROM billing_subscriptions s JOIN billing_plans p ON p.id = s.plan_id
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL AND (bsr.cancellation_effective_at IS NULL OR bsr.cancellation_effective_at>now()) LEFT JOIN restaurantes r ON r.id = bsr.restaurant_id
    GROUP BY s.id, p.name ORDER BY s.active DESC, s.id DESC
  `);
  return rows.map((row) => ({ id: Number(row.id), plan_id: String(row.plan_id), plan_name: String(row.plan_name), display_name: row.display_name ? String(row.display_name) : null, active: Boolean(row.active), members: (row.members as Array<{ id: string; name: string }>) ?? [] }));
}

export async function getConsumptionPreviews(): Promise<ConsumptionPreview[]> {
  const subscriptions = await query<Record<string, unknown>>(`
    SELECT s.*,
      p.name AS plan_name, p.currency,
      COALESCE(json_agg(json_build_object('id', r.id, 'name', r.name, 'timezone', r.timezone) ORDER BY r.name)
        FILTER (WHERE r.id IS NOT NULL), '[]') AS members
    FROM billing_subscriptions s
    JOIN billing_plans p ON p.id = s.plan_id AND (p.active = true OR s.payment_provider='stripe')
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id
      AND bsr.joined_at < COALESCE(s.period_end,now()) AND (bsr.left_at IS NULL OR bsr.left_at>COALESCE(s.period_start,now()))
    LEFT JOIN restaurantes r ON r.id = bsr.restaurant_id
    WHERE s.active = true AND (s.cancellation_effective_at IS NULL OR s.cancellation_effective_at>now())
    GROUP BY s.id, p.name, p.currency
    ORDER BY p.name, s.id
  `);
  const previews: ConsumptionPreview[] = [];
  for (const row of subscriptions) {
    const members = (row.members as Restaurant[]) ?? [];
    // A pool can be viewed from each member zone, matching the staff backend.
    for (const periodZone of row.payment_provider==='stripe' ? ['UTC'] : members.length ? [...new Set(members.map((member) => member.timezone))].sort() : ["UTC"]) {
    const cycle = currentCycle(dateOnly(row.starts_on as string | Date), Number(row.billing_interval_months), calendarDate(new Date(), periodZone));
    const stripePeriod=row.payment_provider==='stripe' && row.period_start && row.period_end;
    const start=stripePeriod?new Date(String(row.period_start)).toISOString():cycle.start;
    const end=stripePeriod?new Date(Math.min(new Date(String(row.period_end)).valueOf(),row.cancellation_effective_at?new Date(String(row.cancellation_effective_at)).valueOf():Infinity)).toISOString():cycle.end;
    const [componentRows, eventRows] = await Promise.all([
      query<Record<string, unknown>>('SELECT * FROM billing_plan_components WHERE plan_id = $1 ORDER BY sort_order, id', [row.plan_id]),
      query<Record<string, unknown>>(stripePeriod ? `SELECT meter_code,quantity FROM billing_usage_events WHERE subscription_id=$1
        AND occurred_at>=$2::timestamptz AND occurred_at<$3::timestamptz AND source<>'demo'` : `SELECT meter_code, quantity FROM billing_usage_events
        WHERE subscription_id = $1
          AND occurred_at >= ($2::date::timestamp AT TIME ZONE $4)
          AND occurred_at < ($3::date::timestamp AT TIME ZONE $4)`, stripePeriod?[row.id,start,end]:[row.id,cycle.start,cycle.end,periodZone]),
    ]);
    const agreement=row.agreement_snapshot as Agreement|null;
    const estimate=calculateEstimate(agreement ? agreement.components.map(c=>mapComponent({...c,id:0})) : componentRows.map(mapComponent),eventRows.map(event=>({meter_code:String(event.meter_code),quantity:numberValue(event.quantity)})),Number(row.billing_interval_months));
    if (agreement) {
      const lines=variableLines(agreement,eventRows.map(event=>({meter_code:String(event.meter_code),quantity:String(event.quantity)})));
      estimate.fixedAmount=fixedMinor(agreement)/100;
      estimate.variableAmount=lines.reduce((sum,line)=>sum+line.amount_minor,0)/100;
      estimate.currentTotal=estimate.fixedAmount+estimate.variableAmount;
      estimate.meters=estimate.meters.map(meter=>({...meter,variable:(lines.find(line=>line.code===meter.code)?.amount_minor??0)/100}));
    }
    previews.push({
      subscription: {
        id: Number(row.id), plan_id: String(row.plan_id), display_name: row.display_name ? String(row.display_name) : null,
        starts_on: dateOnly(row.starts_on as string | Date), billing_interval_months: Number(row.billing_interval_months), active: true,
        updated_at: new Date(String(row.updated_at)).toISOString(), members: (row.members as Restaurant[]) ?? [],
      },
      plan_name: agreement?.name??String(row.plan_name), currency: agreement?.currency??String(row.currency), period_timezone: periodZone, cycle_start: start, cycle_end: end,estimate,
    });
    }
  }
  return previews;
}

export async function getAuditLog(): Promise<AuditEntry[]> {
  const rows = await query<Record<string, unknown>>('SELECT id, batch_id, username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot, metadata, created_at FROM admin_audit_log ORDER BY created_at DESC, id DESC LIMIT 250');
  return rows.map((row) => ({ id: Number(row.id), batch_id: row.batch_id ? String(row.batch_id) : null, username_snapshot: String(row.username_snapshot), action: String(row.action), entity_type: String(row.entity_type), entity_id: row.entity_id ? String(row.entity_id) : null, restaurant_id: row.restaurant_id ? String(row.restaurant_id) : null, before_snapshot: (row.before_snapshot as never) ?? null, after_snapshot: (row.after_snapshot as never) ?? null, metadata: (row.metadata as Record<string, never>) ?? {}, created_at: new Date(String(row.created_at)).toISOString() }));
}

// ─── NEW QUERIES ────────────────────────────────────────────────────────────

export async function getNeedAttention() {
  const [callsError, callsStuck, economicsError, msgDead, msgRetry, pushDead] = await Promise.all([
    query<Record<string, unknown>>(`SELECT l.id, l.restaurant_id, r.name AS restaurant_name, l.iniciada_en, l.estado, l.telefono
      FROM llamadas l JOIN restaurantes r ON r.id = l.restaurant_id WHERE l.estado = 'error' ORDER BY l.iniciada_en DESC LIMIT 10`),
    query<Record<string, unknown>>(`SELECT l.id, l.restaurant_id, r.name AS restaurant_name, l.iniciada_en, l.estado
      FROM llamadas l JOIN restaurantes r ON r.id = l.restaurant_id
      WHERE l.estado = 'en_curso' AND l.iniciada_en < NOW() - INTERVAL '30 minutes' ORDER BY l.iniciada_en DESC LIMIT 10`),
    query<Record<string, unknown>>(`SELECT ce.call_id, ce.restaurant_id, r.name AS restaurant_name, ce.last_error, ce.created_at, ce.status
      FROM call_economics ce JOIN restaurantes r ON r.id = ce.restaurant_id
      WHERE ce.status = 'error' AND ce.last_error IS NOT NULL ORDER BY ce.created_at DESC LIMIT 10`),
    query<Record<string, unknown>>(`SELECT md.id, md.restaurant_id, r.name AS restaurant_name, md.channel, md.last_error, md.created_at
      FROM message_deliveries md JOIN restaurantes r ON r.id = md.restaurant_id
      WHERE md.status = 'dead' ORDER BY md.created_at DESC LIMIT 10`),
    query<Record<string, unknown>>(`SELECT md.id, md.restaurant_id, r.name AS restaurant_name, md.channel, md.created_at
      FROM message_deliveries md JOIN restaurantes r ON r.id = md.restaurant_id
      WHERE md.status = 'retry' ORDER BY md.created_at DESC LIMIT 10`),
    query<Record<string, unknown>>(`SELECT pd.id, pd.restaurant_id, r.name AS restaurant_name, pd.last_error, pd.created_at
      FROM push_deliveries pd JOIN restaurantes r ON r.id = pd.restaurant_id
      WHERE pd.status = 'dead' ORDER BY pd.created_at DESC LIMIT 10`),
  ]);

  const incidents: Array<{
    type: string; severity: 'error' | 'warning'; entityId: string; restaurantId: string;
    restaurantName: string; occurredAt: string; summary: string; details?: string;
  }> = [];

  for (const row of callsError) {
    incidents.push({ type: 'call_error', severity: 'error', entityId: String(row.id), restaurantId: String(row.restaurant_id), restaurantName: String(row.restaurant_name), occurredAt: new Date(String(row.iniciada_en)).toISOString(), summary: 'Llamada con error' });
  }
  for (const row of callsStuck) {
    incidents.push({ type: 'call_stuck', severity: 'warning', entityId: String(row.id), restaurantId: String(row.restaurant_id), restaurantName: String(row.restaurant_name), occurredAt: new Date(String(row.iniciada_en)).toISOString(), summary: 'Llamada en curso >30 min (posiblemente atascada)' });
  }
  for (const row of economicsError) {
    incidents.push({ type: 'economics_error', severity: 'error', entityId: String(row.call_id), restaurantId: String(row.restaurant_id), restaurantName: String(row.restaurant_name), occurredAt: new Date(String(row.created_at)).toISOString(), summary: String(row.last_error ?? 'Error en costes'), details: String(row.last_error ?? '') });
  }
  for (const row of msgDead) {
    incidents.push({ type: 'message_dead', severity: 'error', entityId: String(row.id), restaurantId: String(row.restaurant_id), restaurantName: String(row.restaurant_name), occurredAt: new Date(String(row.created_at)).toISOString(), summary: `Mensaje ${row.channel} fallido permanentemente` });
  }
  for (const row of msgRetry) {
    incidents.push({ type: 'message_retry', severity: 'warning', entityId: String(row.id), restaurantId: String(row.restaurant_id), restaurantName: String(row.restaurant_name), occurredAt: new Date(String(row.created_at)).toISOString(), summary: `Mensaje ${row.channel} en reintento` });
  }
  for (const row of pushDead) {
    incidents.push({ type: 'push_dead', severity: 'error', entityId: String(row.id), restaurantId: String(row.restaurant_id), restaurantName: String(row.restaurant_name), occurredAt: new Date(String(row.created_at)).toISOString(), summary: 'Notificación push fallida permanentemente' });
  }

  return incidents.sort((a, b) => new Date(b.occurredAt).getTime() - new Date(a.occurredAt).getTime()).slice(0, 50);
}

export async function getTodaySummary() {
  const rows = await query<Record<string, unknown>>(`
    SELECT
      (SELECT COUNT(*)::int FROM llamadas e JOIN restaurantes r ON r.id = e.restaurant_id WHERE e.iniciada_en >= ((now() AT TIME ZONE r.timezone)::date::timestamp AT TIME ZONE r.timezone)) AS calls_today,
      (SELECT COALESCE(SUM(EXTRACT(EPOCH FROM (finalizada_en - iniciada_en))), 0)::numeric(10,1) FROM llamadas e JOIN restaurantes r ON r.id = e.restaurant_id WHERE e.iniciada_en >= ((now() AT TIME ZONE r.timezone)::date::timestamp AT TIME ZONE r.timezone) AND finalizada_en IS NOT NULL) AS minutes_today,
      (SELECT COUNT(*)::int FROM llamadas e JOIN restaurantes r ON r.id = e.restaurant_id WHERE e.iniciada_en >= ((now() AT TIME ZONE r.timezone)::date::timestamp AT TIME ZONE r.timezone) AND estado = 'error') AS errors_today,
      (SELECT COUNT(*)::int FROM reservas e JOIN restaurantes r ON r.id = e.restaurant_id WHERE e.creado_en >= ((now() AT TIME ZONE r.timezone)::date::timestamp AT TIME ZONE r.timezone) AND origen = 'voz') AS voice_reservations,
      (SELECT COUNT(*)::int FROM reservation_provider_operations e JOIN restaurantes r ON r.id = e.restaurant_id
        WHERE e.created_at >= ((now() AT TIME ZONE r.timezone)::date::timestamp AT TIME ZONE r.timezone) AND operation_type = 'create' AND status = 'succeeded') AS integrated_reservations,
      (SELECT COALESCE(SUM(ce.total_call_cost), 0)::numeric(14,4) FROM call_economics ce JOIN restaurantes r ON r.id = ce.restaurant_id WHERE ce.created_at >= ((now() AT TIME ZONE r.timezone)::date::timestamp AT TIME ZONE r.timezone)) AS cost_today
  `);
  const row = rows[0];
  return {
    callsToday: Number(row?.calls_today ?? 0),
    minutesToday: Number(row?.minutes_today ?? 0),
    errorsToday: Number(row?.errors_today ?? 0),
    voiceReservations: Number(row?.voice_reservations ?? 0),
    integratedReservations: Number(row?.integrated_reservations ?? 0),
    costToday: Number(row?.cost_today ?? 0),
  };
}

export async function getRestaurantListSummary() {
  const rows = await query<Record<string, unknown>>(`
    SELECT r.id, r.name, r.active, r.timezone,
      p.name AS plan_name,
      (SELECT COUNT(*) FROM llamadas l WHERE l.restaurant_id = r.id AND l.iniciada_en >= ((now() AT TIME ZONE r.timezone)::date::timestamp AT TIME ZONE r.timezone)) AS calls_today,
      (SELECT COUNT(*) FROM llamadas l WHERE l.restaurant_id = r.id AND l.estado = 'error') AS error_count,
      (SELECT COALESCE(SUM(ce.total_call_cost), 0) FROM call_economics ce WHERE ce.restaurant_id = r.id AND ce.created_at >= (date_trunc('month', now() AT TIME ZONE r.timezone) AT TIME ZONE r.timezone)) AS cost_month
    FROM restaurantes r
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.restaurant_id = r.id AND bsr.left_at IS NULL AND (bsr.cancellation_effective_at IS NULL OR bsr.cancellation_effective_at>now())
    LEFT JOIN billing_subscriptions s ON s.id = bsr.subscription_id AND s.active = true AND (s.cancellation_effective_at IS NULL OR s.cancellation_effective_at>now())
    LEFT JOIN billing_plans p ON p.id = s.plan_id
    ORDER BY r.active DESC, r.name
  `);
  return rows.map((row) => ({
    id: String(row.id), name: String(row.name), active: Boolean(row.active), timezone: String(row.timezone ?? 'Europe/Madrid'),
    plan_name: row.plan_name ? String(row.plan_name) : null, calls_today: Number(row.calls_today ?? 0),
    error_count: Number(row.error_count ?? 0), cost_month: Number(row.cost_month ?? 0),
  }));
}

export async function getCallsList(restaurantId?: string, estado?: string, offset = 0, limit = 100) {
  const conditions: string[] = [];
  const params: unknown[] = [];
  let idx = 1;

  if (restaurantId) { conditions.push(`l.restaurant_id = $${idx++}`); params.push(restaurantId); }
  if (estado) { conditions.push(`l.estado = $${idx++}`); params.push(estado); }

  const where = conditions.length ? 'WHERE ' + conditions.join(' AND ') : '';
  const rows = await query<Record<string, unknown>>(`
    SELECT l.id, l.restaurant_id, r.name AS restaurant_name, l.telefono, l.iniciada_en,
      l.finalizada_en, l.estado, l.codigo_reserva, l.call_sid, l.numero_turnos,
      l.latencia_media_turno_s, l.reserva_id, l.reserva_proveedor, l.reserva_externa_id,
      COALESCE(ce.total_call_cost, 0) AS total_call_cost,
      EXTRACT(EPOCH FROM (l.finalizada_en - l.iniciada_en))::numeric(10,1) AS duracion_s
    FROM llamadas l
    JOIN restaurantes r ON r.id = l.restaurant_id
    LEFT JOIN call_economics ce ON ce.call_id = l.id AND ce.restaurant_id = l.restaurant_id
    ${where}
    ORDER BY l.iniciada_en DESC
    LIMIT $${idx++} OFFSET $${idx}
  `, [...params, limit, offset]);

  const countRow = await query<{ count: number }>(`SELECT COUNT(*)::int AS count FROM llamadas l ${where}`, params);

  return {
    calls: rows.map((row) => ({
      id: Number(row.id), restaurant_id: String(row.restaurant_id), restaurant_name: String(row.restaurant_name),
      telefono: String(row.telefono), iniciada_en: new Date(String(row.iniciada_en)).toISOString(),
      finalizada_en: row.finalizada_en ? new Date(String(row.finalizada_en)).toISOString() : null,
      estado: String(row.estado), codigo_reserva: row.codigo_reserva ? String(row.codigo_reserva) : null,
      call_sid: row.call_sid ? String(row.call_sid) : null, numero_turnos: Number(row.numero_turnos ?? 0),
      latencia_media_turno_s: row.latencia_media_turno_s != null ? Number(row.latencia_media_turno_s) : null,
      reserva_id: row.reserva_id ? Number(row.reserva_id) : null,
      reserva_proveedor: row.reserva_proveedor ? String(row.reserva_proveedor) : null,
      reserva_externa_id: row.reserva_externa_id ? String(row.reserva_externa_id) : null,
      total_call_cost: Number(row.total_call_cost ?? 0), duracion_s: row.duracion_s ? Number(row.duracion_s) : null,
    })),
    total: Number(countRow[0]?.count ?? 0),
  };
}

export async function getCallDetail(callId: number) {
  const rows = await query<Record<string, unknown>>(`
    SELECT l.*, r.name AS restaurant_name
    FROM llamadas l JOIN restaurantes r ON r.id = l.restaurant_id
    WHERE l.id = $1
  `, [callId]);
  if (!rows[0]) return null;
  const row = rows[0];
  return {
    id: Number(row.id), restaurant_id: String(row.restaurant_id), restaurant_name: String(row.restaurant_name),
    telefono: String(row.telefono), iniciada_en: new Date(String(row.iniciada_en)).toISOString(),
    finalizada_en: row.finalizada_en ? new Date(String(row.finalizada_en)).toISOString() : null,
    estado: String(row.estado), codigo_reserva: row.codigo_reserva ? String(row.codigo_reserva) : null,
    call_sid: row.call_sid ? String(row.call_sid) : null, transferida_a: row.transferida_a ? String(row.transferida_a) : null,
    log_crudo: row.log_crudo ? String(row.log_crudo) : null,
    log_real: row.log_real ? String(row.log_real) : null,
    latencia_saludo_inicial_s: row.latencia_saludo_inicial_s != null ? Number(row.latencia_saludo_inicial_s) : null,
    latencia_media_turno_s: row.latencia_media_turno_s != null ? Number(row.latencia_media_turno_s) : null,
    latencia_min_turno_s: row.latencia_min_turno_s != null ? Number(row.latencia_min_turno_s) : null,
    latencia_max_turno_s: row.latencia_max_turno_s != null ? Number(row.latencia_max_turno_s) : null,
    numero_turnos: Number(row.numero_turnos ?? 0), reserva_id: row.reserva_id ? Number(row.reserva_id) : null,
    reserva_proveedor: row.reserva_proveedor ? String(row.reserva_proveedor) : null,
    reserva_externa_id: row.reserva_externa_id ? String(row.reserva_externa_id) : null,
  };
}

export async function getCallEconomics(callId: number) {
  const rows = await query<Record<string, unknown>>('SELECT * FROM call_economics WHERE call_id = $1', [callId]);
  return rows.length ? rows[0] : null;
}

export async function getCallCostComponents(callId: number) {
  return query<Record<string, unknown>>('SELECT * FROM call_cost_components WHERE call_id = $1 ORDER BY calculated_at', [callId]);
}

export async function getCallAIUsageEvents(callId: number) {
  return query<Record<string, unknown>>('SELECT * FROM call_ai_usage_events WHERE call_id = $1 ORDER BY session_index, event_index', [callId]);
}

export async function getCallRelated(callId: number) {
  const [reservaRows, notificationRows, pedidoRows] = await Promise.all([
    query<Record<string, unknown>>(`SELECT r.* FROM llamadas l JOIN reservas r ON r.id = l.reserva_id AND r.restaurant_id = l.restaurant_id WHERE l.id = $1`, [callId]),
    query<Record<string, unknown>>(`SELECT ne.* FROM notification_events ne WHERE ne.source_call_id = $1 ORDER BY ne.created_at DESC`, [callId]),
    // Vercel y el workflow backend pueden comenzar a la vez desde Git.
    // Leer el histórico anterior sigue siendo posible antes de la migración.
    query<{ disponible: boolean }>(`SELECT to_regclass('public.pedidos') IS NOT NULL AS disponible`).then(rows => rows[0]?.disponible
      ? query<Record<string, unknown>>(`SELECT p.id,p.referencia,p.estado,p.modalidad,p.total_centimos FROM pedidos p JOIN llamadas l ON l.id=p.source_call_id AND l.restaurant_id=p.restaurant_id WHERE l.id=$1 ORDER BY p.id`, [callId])
      : []),
  ]);
  return {
    reserva: reservaRows[0] ?? null,
    pedidos: pedidoRows,
    notifications: notificationRows,
  };
}

export async function getRestaurantDetail(id: string) {
  const rows = await query<Record<string, unknown>>(`
    SELECT r.id, r.name, r.assistant_name, r.timezone, r.language, r.reservation_duration_minutes, r.max_party_size,
      r.contact_email, r.initial_greeting, r.reservation_farewell, r.phone_reservation_farewell,
      r.sms_reservation_template, r.sms_cancellation_message, r.whatsapp_reservation_template, r.active,
      p.name AS plan_name, s.starts_on, s.billing_interval_months,
      (SELECT COUNT(*) FROM llamadas l WHERE l.restaurant_id = r.id)::int AS total_calls,
      (SELECT COUNT(*) FROM llamadas l WHERE l.restaurant_id = r.id AND l.estado = 'error')::int AS error_calls,
      (SELECT COALESCE(SUM(ce.total_call_cost), 0) FROM call_economics ce WHERE ce.restaurant_id = r.id) AS total_cost,
      (SELECT COALESCE(SUM(ce.total_call_cost), 0) FROM call_economics ce WHERE ce.restaurant_id = r.id AND ce.created_at >= (date_trunc('month', now() AT TIME ZONE r.timezone) AT TIME ZONE r.timezone)) AS month_cost,
      (SELECT COUNT(*)::int FROM llamadas l WHERE l.restaurant_id = r.id AND l.iniciada_en >= ((now() AT TIME ZONE r.timezone)::date::timestamp AT TIME ZONE r.timezone)) AS calls_today
    FROM restaurantes r
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.restaurant_id = r.id AND bsr.left_at IS NULL AND (bsr.cancellation_effective_at IS NULL OR bsr.cancellation_effective_at>now())
    LEFT JOIN billing_subscriptions s ON s.id = bsr.subscription_id AND s.active = true AND (s.cancellation_effective_at IS NULL OR s.cancellation_effective_at>now())
    LEFT JOIN billing_plans p ON p.id = s.plan_id
    WHERE r.id = $1
  `, [id]);
  if (!rows[0]) return null;
  const row = rows[0];

  const [schedule, exceptions, resources, locations] = await Promise.all([
    query<Record<string, unknown>>('SELECT * FROM restaurant_schedule_periods WHERE restaurant_id = $1 ORDER BY weekday, period_type, start_time', [id]),
    query<Record<string, unknown>>('SELECT * FROM restaurant_schedule_exceptions WHERE restaurant_id = $1 ORDER BY service_date DESC LIMIT 50', [id]),
    query<Record<string, unknown>>('SELECT * FROM restaurant_resources WHERE restaurant_id = $1 ORDER BY sort_order, resource_type', [id]),
    query<Record<string, unknown>>(`SELECT u.*, (SELECT json_agg(json_build_object('pk', m.pk, 'id', m.id, 'capacidad', m.capacidad, 'activa', m.activa) ORDER BY m.id) FROM mesas m WHERE m.restaurant_id = u.restaurant_id AND m.ubicacion_id = u.id) AS mesas FROM ubicaciones u WHERE u.restaurant_id = $1 ORDER BY u.nombre`, [id]),
  ]);

  return {
    id: String(row.id), name: String(row.name), assistant_name: String(row.assistant_name),
    timezone: String(row.timezone ?? 'Europe/Madrid'), language: String(row.language ?? 'es-ES'),
    reservation_duration_minutes: Number(row.reservation_duration_minutes ?? 60),
    max_party_size: Number(row.max_party_size ?? 40),
    contact_email: String(row.contact_email), initial_greeting: String(row.initial_greeting ?? ''),
    reservation_farewell: String(row.reservation_farewell ?? ''),
    phone_reservation_farewell: String(row.phone_reservation_farewell ?? ''),
    sms_reservation_template: String(row.sms_reservation_template ?? ''),
    sms_cancellation_message: String(row.sms_cancellation_message ?? ''),
    whatsapp_reservation_template: String(row.whatsapp_reservation_template ?? ''),
    active: Boolean(row.active),
    plan_name: row.plan_name ? String(row.plan_name) : null,
    starts_on: row.starts_on ? dateOnly(row.starts_on as string | Date) : null,
    billing_interval_months: row.billing_interval_months ? Number(row.billing_interval_months) : null,
    total_calls: Number(row.total_calls ?? 0), error_calls: Number(row.error_calls ?? 0),
    total_cost: Number(row.total_cost ?? 0), month_cost: Number(row.month_cost ?? 0),
    calls_today: Number(row.calls_today ?? 0),
    schedule, exceptions, resources, locations,
  };
}

export async function getCostOverview(restaurantId?: string, since?: string) {
  const startDate = since || new Date(Date.now() - 30 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
  const params: unknown[] = [startDate];
  let restCondition = '';
  if (restaurantId) { params.push(restaurantId); restCondition = 'AND ce.restaurant_id = $2'; }

  const rows = await query<Record<string, unknown>>(`
    SELECT
      COUNT(DISTINCT ce.call_id)::int AS total_calls,
      COUNT(DISTINCT ce.call_id) FILTER (WHERE EXISTS (
        SELECT 1 FROM call_cost_components c
        WHERE c.call_id = ce.call_id AND c.restaurant_id = ce.restaurant_id
          AND c.provider = 'twilio' AND c.component_type = 'voice'
          AND c.accuracy = 'provider_actual'
      ))::int AS actual_voice_calls,
      COUNT(DISTINCT ce.call_id) FILTER (WHERE EXISTS (
        SELECT 1 FROM call_cost_components c
        WHERE c.call_id = ce.call_id AND c.restaurant_id = ce.restaurant_id
          AND c.provider = 'twilio' AND c.component_type = 'voice'
          AND c.accuracy = 'usage_calculated'
      ))::int AS provisional_voice_calls,
      COALESCE(SUM(ce.local_duration_seconds), 0)::numeric(14,1) AS total_seconds,
      COALESCE(SUM(ce.total_call_cost), 0)::numeric(14,4) AS total_cost,
      COALESCE(AVG(ce.total_call_cost), 0)::numeric(14,4) AS avg_cost_per_call,
      CASE WHEN SUM(ce.local_duration_seconds) > 0 THEN COALESCE(SUM(ce.total_call_cost), 0) / (SUM(ce.local_duration_seconds) / 60) ELSE 0 END AS avg_cost_per_minute
    FROM call_economics ce JOIN restaurantes rz ON rz.id = ce.restaurant_id
    WHERE ce.created_at >= ($1::date::timestamp AT TIME ZONE rz.timezone) ${restCondition}
  `, params);

  const byRestaurant = await query<Record<string, unknown>>(`
    SELECT r.id, r.name,
      COUNT(DISTINCT ce.call_id)::int AS calls,
      COUNT(DISTINCT ce.call_id) FILTER (WHERE EXISTS (
        SELECT 1 FROM call_cost_components c
        WHERE c.call_id = ce.call_id AND c.restaurant_id = ce.restaurant_id
          AND c.provider = 'twilio' AND c.component_type = 'voice'
          AND c.accuracy = 'provider_actual'
      ))::int AS actual_voice_calls,
      COUNT(DISTINCT ce.call_id) FILTER (WHERE EXISTS (
        SELECT 1 FROM call_cost_components c
        WHERE c.call_id = ce.call_id AND c.restaurant_id = ce.restaurant_id
          AND c.provider = 'twilio' AND c.component_type = 'voice'
          AND c.accuracy = 'usage_calculated'
      ))::int AS provisional_voice_calls,
      COALESCE(SUM(ce.local_duration_seconds) / 60, 0)::numeric(10,1) AS minutes,
      COALESCE(SUM(ce.total_call_cost), 0)::numeric(14,4) AS cost,
      CASE WHEN COUNT(ce.call_id) > 0 THEN COALESCE(SUM(ce.total_call_cost), 0) / COUNT(ce.call_id) ELSE 0 END AS cost_per_call,
      CASE WHEN SUM(ce.local_duration_seconds) > 0 THEN COALESCE(SUM(ce.total_call_cost), 0) / (SUM(ce.local_duration_seconds) / 60) ELSE 0 END AS cost_per_minute
    FROM restaurantes r
    LEFT JOIN call_economics ce ON ce.restaurant_id = r.id AND ce.created_at >= ($1::date::timestamp AT TIME ZONE r.timezone) ${restCondition}
    GROUP BY r.id, r.name
    ORDER BY cost DESC
  `, params);

  const byService = !restaurantId ? await query<Record<string, unknown>>(`
    SELECT ccc.provider, ccc.service,
      COUNT(*)::int AS components,
      COALESCE(SUM(ccc.reporting_amount), 0)::numeric(14,4) AS total
    FROM call_cost_components ccc
    JOIN call_economics ce ON ce.call_id = ccc.call_id AND ce.restaurant_id = ccc.restaurant_id
    JOIN restaurantes rz ON rz.id = ce.restaurant_id
    WHERE ce.created_at >= ($1::date::timestamp AT TIME ZONE rz.timezone)
    GROUP BY ccc.provider, ccc.service
    ORDER BY total DESC
  `, [startDate]) : [];

  return {
    total: rows[0],
    byRestaurant: byRestaurant.map((row) => ({
      id: String(row.id), name: String(row.name), calls: Number(row.calls ?? 0),
      actual_voice_calls: Number(row.actual_voice_calls ?? 0),
      provisional_voice_calls: Number(row.provisional_voice_calls ?? 0),
      minutes: Number(row.minutes ?? 0), cost: Number(row.cost ?? 0),
      cost_per_call: Number(row.cost_per_call ?? 0), cost_per_minute: Number(row.cost_per_minute ?? 0),
    })),
    byService: byService.map((row) => ({
      provider: String(row.provider), service: String(row.service),
      components: Number(row.components ?? 0), total: Number(row.total ?? 0),
    })),
  };
}

export async function getRestaurantActivity(id: string) {
  const [audit, notifications] = await Promise.all([
    query<Record<string, unknown>>('SELECT * FROM admin_audit_log WHERE restaurant_id = $1 ORDER BY created_at DESC LIMIT 50', [id]),
    query<Record<string, unknown>>('SELECT * FROM notification_events WHERE restaurant_id = $1 ORDER BY created_at DESC LIMIT 50', [id]),
  ]);
  return { audit, notifications };
}

export async function getIncidents(restaurantId?: string, type?: string, severity?: string) {
  const params: unknown[] = [];
  if (restaurantId) params.push(restaurantId);

  const restFilter = restaurantId
    ? 'AND alias_rest.restaurant_id = $1'
    : '';

  const unionParts: string[] = [];

  if (!type || type === 'call_error') {
    unionParts.push(`SELECT 'call_error' AS type, 'error' AS severity, l.id AS entity_id, l.restaurant_id, r.name AS restaurant_name, l.iniciada_en AS occurred_at, 'Llamada con error' AS summary, NULL AS details, 'llamada' AS link_type, l.id AS link_id FROM llamadas l JOIN restaurantes r ON r.id = l.restaurant_id ${restFilter.replace('alias_rest', 'l')} WHERE l.estado = 'error'`);
  }
  if (!type || type === 'call_stuck') {
    unionParts.push(`SELECT 'call_stuck' AS type, 'warning' AS severity, l.id AS entity_id, l.restaurant_id, r.name AS restaurant_name, l.iniciada_en AS occurred_at, 'Llamada atascada (>30 min en curso)' AS summary, NULL AS details, 'llamada' AS link_type, l.id AS link_id FROM llamadas l JOIN restaurantes r ON r.id = l.restaurant_id ${restFilter.replace('alias_rest', 'l')} WHERE l.estado = 'en_curso' AND l.iniciada_en < NOW() - INTERVAL '30 minutes'`);
  }
  if (!type || type === 'economics_error') {
    unionParts.push(`SELECT 'economics_error' AS type, 'error' AS severity, ce.call_id AS entity_id, ce.restaurant_id, r.name AS restaurant_name, ce.created_at AS occurred_at, COALESCE(ce.last_error, 'Error en costes') AS summary, ce.last_error AS details, 'llamada' AS link_type, ce.call_id AS link_id FROM call_economics ce JOIN restaurantes r ON r.id = ce.restaurant_id ${restFilter.replace('alias_rest', 'ce')} WHERE ce.status = 'error' AND ce.last_error IS NOT NULL`);
  }
  if (!type || type === 'message_dead') {
    unionParts.push(`SELECT 'message_dead' AS type, 'error' AS severity, md.id AS entity_id, md.restaurant_id, r.name AS restaurant_name, md.created_at AS occurred_at, 'Mensaje ' || md.channel || ' fallido permanentemente' AS summary, md.last_error AS details, 'message_delivery' AS link_type, md.id AS link_id FROM message_deliveries md JOIN restaurantes r ON r.id = md.restaurant_id ${restFilter.replace('alias_rest', 'md')} WHERE md.status = 'dead'`);
  }
  if (!type || type === 'message_retry') {
    unionParts.push(`SELECT 'message_retry' AS type, 'warning' AS severity, md.id AS entity_id, md.restaurant_id, r.name AS restaurant_name, md.created_at AS occurred_at, 'Mensaje ' || md.channel || ' en reintento' AS summary, NULL AS details, 'message_delivery' AS link_type, md.id AS link_id FROM message_deliveries md JOIN restaurantes r ON r.id = md.restaurant_id ${restFilter.replace('alias_rest', 'md')} WHERE md.status = 'retry'`);
  }
  if (!type || type === 'push_dead') {
    unionParts.push(`SELECT 'push_dead' AS type, 'error' AS severity, pd.id AS entity_id, pd.restaurant_id, r.name AS restaurant_name, pd.created_at AS occurred_at, 'Notificación push fallida permanentemente' AS summary, pd.last_error AS details, 'push_delivery' AS link_type, pd.id AS link_id FROM push_deliveries pd JOIN restaurantes r ON r.id = pd.restaurant_id ${restFilter.replace('alias_rest', 'pd')} WHERE pd.status = 'dead'`);
  }

  if (!unionParts.length) return [];

  const sql = unionParts.join(' UNION ALL ') + ' ORDER BY occurred_at DESC LIMIT 200';
  const rows = await query<Record<string, unknown>>(sql, params);
  const filtered = severity
    ? rows.filter((row) => String(row.severity) === severity)
    : rows;

  return filtered.map((row) => ({
    type: String(row.type), severity: String(row.severity) as 'error' | 'warning',
    entity_id: String(row.entity_id), restaurant_id: String(row.restaurant_id),
    restaurant_name: String(row.restaurant_name), occurred_at: new Date(String(row.occurred_at)).toISOString(),
    summary: String(row.summary), details: row.details ? String(row.details) : null,
    link_type: String(row.link_type), link_id: String(row.link_id),
  }));
}
