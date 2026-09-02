import 'server-only';

import { query } from './db';
export { addMonths, calculateEstimate, currentCycle, dateOnly } from './billing';
import { calculateEstimate, currentCycle, dateOnly } from './billing';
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
    LEFT JOIN billing_subscriptions s ON s.plan_id = p.id AND s.active = true
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL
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
      SELECT r.id, r.name, r.timezone, s.id AS subscription_id, s.starts_on, s.billing_interval_months, p.id AS plan_id, p.name AS plan_name,
        COALESCE((SELECT SUM(c.fixed_fee) FROM billing_plan_components c WHERE c.plan_id = p.id AND c.enabled), 0) AS fixed_monthly,
        COALESCE((SELECT SUM(u.quantity) FROM billing_usage_events u WHERE u.subscription_id = s.id AND u.restaurant_id = r.id), 0) AS used_units
      FROM restaurantes r
      LEFT JOIN billing_subscription_restaurants bsr ON bsr.restaurant_id = r.id AND bsr.left_at IS NULL
      LEFT JOIN billing_subscriptions s ON s.id = bsr.subscription_id AND s.active = true
      LEFT JOIN billing_plans p ON p.id = s.plan_id AND p.active = true
      ORDER BY r.name, r.id
    `),
    query<{ count: number }>('SELECT COUNT(*)::int AS count FROM billing_usage_events'),
  ]);
  const plans = plansRows.map(mapPlanSummary);
  const restaurants = restaurantsRows.map((row) => ({
    id: String(row.id), name: String(row.name), timezone: String(row.timezone ?? 'Europe/Madrid'), subscription_id: row.subscription_id ? Number(row.subscription_id) : null,
    plan_id: row.plan_id ? String(row.plan_id) : null, plan_name: row.plan_name ? String(row.plan_name) : null, fixed_monthly: numberValue(row.fixed_monthly),
    used_units: numberValue(row.used_units), next_charge_on: row.starts_on && row.billing_interval_months ? currentCycle(dateOnly(row.starts_on as string | Date), Number(row.billing_interval_months)).end : null,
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
    FROM billing_plans p LEFT JOIN billing_subscriptions s ON s.plan_id = p.id AND s.active = true
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL LEFT JOIN billing_plan_components c ON c.plan_id = p.id
    WHERE p.id = $1 GROUP BY p.id
  `, [planId]);
  if (!plans[0]) return null;
  const [components, subscriptions] = await Promise.all([
    query<Record<string, unknown>>('SELECT * FROM billing_plan_components WHERE plan_id = $1 ORDER BY sort_order, id', [planId]),
    query<Record<string, unknown>>(`
      SELECT s.id, s.plan_id, s.display_name, s.starts_on, s.billing_interval_months, s.active, s.updated_at,
        COALESCE(json_agg(json_build_object('id', r.id, 'name', r.name, 'timezone', r.timezone) ORDER BY r.name) FILTER (WHERE r.id IS NOT NULL), '[]') AS members
      FROM billing_subscriptions s LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL LEFT JOIN restaurantes r ON r.id = bsr.restaurant_id
      WHERE s.plan_id = $1 GROUP BY s.id ORDER BY s.active DESC, s.id DESC
    `, [planId]),
  ]);
  return {
    ...mapPlanSummary(plans[0]),
    components: components.map(mapComponent),
    subscriptions: subscriptions.map((row) => ({
      id: Number(row.id), plan_id: String(row.plan_id), display_name: row.display_name ? String(row.display_name) : null,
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
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL LEFT JOIN restaurantes r ON r.id = bsr.restaurant_id
    GROUP BY s.id, p.name ORDER BY s.active DESC, s.id DESC
  `);
  return rows.map((row) => ({ id: Number(row.id), plan_id: String(row.plan_id), plan_name: String(row.plan_name), display_name: row.display_name ? String(row.display_name) : null, active: Boolean(row.active), members: (row.members as Array<{ id: string; name: string }>) ?? [] }));
}

export async function getConsumptionPreviews(): Promise<ConsumptionPreview[]> {
  const subscriptions = await query<Record<string, unknown>>(`
    SELECT s.id, s.plan_id, s.display_name, s.starts_on, s.billing_interval_months, s.active, s.updated_at,
      p.name AS plan_name, p.currency,
      COALESCE(json_agg(json_build_object('id', r.id, 'name', r.name, 'timezone', r.timezone) ORDER BY r.name)
        FILTER (WHERE r.id IS NOT NULL), '[]') AS members
    FROM billing_subscriptions s
    JOIN billing_plans p ON p.id = s.plan_id AND p.active = true
    LEFT JOIN billing_subscription_restaurants bsr ON bsr.subscription_id = s.id AND bsr.left_at IS NULL
    LEFT JOIN restaurantes r ON r.id = bsr.restaurant_id
    WHERE s.active = true
    GROUP BY s.id, p.name, p.currency
    ORDER BY p.name, s.id
  `);
  const previews: ConsumptionPreview[] = [];
  for (const row of subscriptions) {
    const cycle = currentCycle(dateOnly(row.starts_on as string | Date), Number(row.billing_interval_months));
    const [componentRows, eventRows] = await Promise.all([
      query<Record<string, unknown>>('SELECT * FROM billing_plan_components WHERE plan_id = $1 ORDER BY sort_order, id', [row.plan_id]),
      query<Record<string, unknown>>(`SELECT meter_code, quantity FROM billing_usage_events
        WHERE subscription_id = $1 AND occurred_at >= $2::date AND occurred_at < $3::date`, [row.id, cycle.start, cycle.end]),
    ]);
    previews.push({
      subscription: {
        id: Number(row.id), plan_id: String(row.plan_id), display_name: row.display_name ? String(row.display_name) : null,
        starts_on: dateOnly(row.starts_on as string | Date), billing_interval_months: Number(row.billing_interval_months), active: true,
        updated_at: new Date(String(row.updated_at)).toISOString(), members: (row.members as Restaurant[]) ?? [],
      },
      plan_name: String(row.plan_name), currency: String(row.currency), cycle_start: cycle.start, cycle_end: cycle.end,
      estimate: calculateEstimate(componentRows.map(mapComponent), eventRows.map((event) => ({ meter_code: String(event.meter_code), quantity: numberValue(event.quantity) })), Number(row.billing_interval_months)),
    });
  }
  return previews;
}

export async function getAuditLog(): Promise<AuditEntry[]> {
  const rows = await query<Record<string, unknown>>('SELECT id, batch_id, username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot, metadata, created_at FROM admin_audit_log ORDER BY created_at DESC, id DESC LIMIT 250');
  return rows.map((row) => ({ id: Number(row.id), batch_id: row.batch_id ? String(row.batch_id) : null, username_snapshot: String(row.username_snapshot), action: String(row.action), entity_type: String(row.entity_type), entity_id: row.entity_id ? String(row.entity_id) : null, restaurant_id: row.restaurant_id ? String(row.restaurant_id) : null, before_snapshot: (row.before_snapshot as never) ?? null, after_snapshot: (row.after_snapshot as never) ?? null, metadata: (row.metadata as Record<string, never>) ?? {}, created_at: new Date(String(row.created_at)).toISOString() }));
}
