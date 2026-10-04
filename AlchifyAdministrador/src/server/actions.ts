'use server';

import { randomUUID } from 'node:crypto';
import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';
import { z } from 'zod';
import { telephonyEnvironmentSnapshot, validateCloudRunEnvironment } from '@/lib/cloud-env-validation';
import { completeBackendEnvironment } from '@/lib/environment-catalog';

import {
  BILLING_COMPONENT_CODES,
  BILLING_CURRENCIES,
  BILLING_METER_CODES,
  BILLING_USAGE_SOURCES,
  meterIsValidForComponent,
} from '@/lib/billing-options';
import { login as authenticate, logout as clearSession, auditContext, updatePassword } from './auth';
import { transaction } from './db';
import { getCloudRunServiceConfig, replaceCloudRunEnvironment, syncEconomicsJobForService } from './cloud-run';
import { fixedMinor, variableLines, type Agreement } from './payment-contract';

const componentSchema = z.object({
  code: z.enum(BILLING_COMPONENT_CODES), name: z.string().trim().min(1).max(160), description: z.string().max(2000),
  fixed_fee: z.number().finite().min(0), meter_code: z.enum(BILLING_METER_CODES), included_units: z.number().finite().min(0), unit_label: z.string().trim().max(40),
  overage_unit_price: z.number().finite().min(0), is_addon: z.boolean(), enabled: z.boolean(), sort_order: z.number().int().min(0).max(999),
}).superRefine((component, context) => {
  if (!meterIsValidForComponent(component.code, component.meter_code)) {
    context.addIssue({ code: z.ZodIssueCode.custom, path: ['meter_code'], message: 'El contador no corresponde al componente seleccionado.' });
  }
});
const planSchema = z.object({ id: z.string().trim().max(64).optional(), name: z.string().trim().min(1).max(160), description: z.string().max(4000), currency: z.enum(BILLING_CURRENCIES).default('EUR'), active: z.boolean(), components: z.array(componentSchema).max(BILLING_COMPONENT_CODES.length), expectedVersion: z.string().optional() });
const subscriptionSchema = z.object({ id: z.number().int().positive().optional(), plan_id: z.string().trim().min(1).max(64), display_name: z.string().trim().max(160), starts_on: z.string().date(), billing_interval_months: z.number().int().min(1).max(120), active: z.boolean(), restaurant_ids: z.array(z.string().trim().min(1).max(64)).max(500), expectedVersion: z.string().datetime({ offset: true }).optional(), payment_provider:z.enum(['local','stripe']).default('local'),payer_email:z.string().trim().max(254).optional(),stripe_tax_enabled:z.boolean().default(false) }).refine((value) => !value.active || value.restaurant_ids.length > 0, { message: 'Una suscripción activa necesita al menos un restaurante.' });
const usageSchema = z.object({ id: z.number().int().positive().optional(), subscription_id: z.number().int().positive(), restaurant_id: z.string().trim().min(1).max(64), meter_code: z.enum(BILLING_METER_CODES), quantity: z.number().finite().min(0), occurred_at: z.string().datetime({ offset: true }), source: z.enum(BILLING_USAGE_SOURCES.map((source) => source.code) as [string, ...string[]]), reference: z.string().trim().max(160).nullable(), details: z.record(z.string(), z.unknown()), expectedVersion: z.string().datetime({ offset: true }).optional() });

function jsonValue(value: unknown) { return value == null ? null : JSON.stringify(value); }
function parseJson<T>(formData: FormData, key: string) { return JSON.parse(String(formData.get(key) ?? '{}')) as T; }
function errorMessage(error: unknown) { return error instanceof Error ? error.message : 'No se pudo completar la operación.'; }

const cloudEnvSchema = z.array(z.object({
  name: z.string().trim().min(1).max(200).regex(/^[A-Za-z_][A-Za-z0-9_]*$/),
  value: z.string().max(32_000),
})).max(300);

async function audit(client: import('pg').PoolClient, session: { id: number; username: string }, action: string, entityType: string, entityId: string | null, before: unknown, after: unknown, metadata: unknown = {}, batchId: string | null = null) {
  await client.query(
    `INSERT INTO admin_audit_log (batch_id, admin_user_id, username_snapshot, action, entity_type, entity_id, before_snapshot, after_snapshot, metadata)
     VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb, $9::jsonb)`,
    [batchId, session.id, session.username, action, entityType, entityId, jsonValue(before), jsonValue(after), JSON.stringify(metadata ?? {})],
  );
}

export async function loginAction(_previous: { error?: string }, formData: FormData) {
  const username = String(formData.get('username') ?? '');
  const password = String(formData.get('password') ?? '');
  if (!username || !password) return { error: 'Introduce usuario y contraseña.' };
  try {
    if (!(await authenticate(username, password))) return { error: 'Usuario o contraseña incorrectos.' };
  } catch (error) {
    return { error: errorMessage(error) };
  }
  redirect('/inicio');
}

export async function logoutAction() { await clearSession(); redirect('/login'); }

export async function refreshCloudRunEnvironmentAction(serviceName: string) {
  await auditContext();
  if (!/^alchify-[a-z0-9-]+$/.test(serviceName)) return { error: 'Servicio de Cloud Run no válido.' };
  try {
    return { service: await getCloudRunServiceConfig(serviceName) };
  } catch (error) {
    return { error: errorMessage(error) };
  }
}

export async function saveCloudRunEnvironmentAction(formData: FormData) {
  const { session, metadata } = await auditContext();
  const service = String(formData.get('service') ?? '').trim();
  const expectedEtag = String(formData.get('etag') ?? '') || null;
  if (!/^alchify-[a-z0-9-]+$/.test(service)) return { error: 'Servicio de Cloud Run no válido.' };
  let env;
  try { env = cloudEnvSchema.parse(JSON.parse(String(formData.get('env') ?? '[]'))); }
  catch { return { error: 'Hay nombres o valores de variables no válidos.' }; }
  if (new Set(env.map((item) => item.name)).size !== env.length) return { error: 'No puede haber variables duplicadas.' };
  env = completeBackendEnvironment(env);
  const environmentError = validateCloudRunEnvironment(env);
  if (environmentError) return { error: environmentError };

  try {
    const updated = await replaceCloudRunEnvironment(service, env, expectedEtag);
    let economicsJob: Awaited<ReturnType<typeof syncEconomicsJobForService>> = null;
    let economicsJobWarning: string | null = null;
    try {
      economicsJob = await syncEconomicsJobForService(service, updated.after.env);
      if (economicsJob?.status === 'missing') {
        economicsJobWarning = `El Job económico ${economicsJob.jobName} no existe todavía; el servicio sí se actualizó.`;
      }
    } catch (error) {
      economicsJobWarning = `El servicio se actualizó, pero no se pudo sincronizar el Job económico: ${errorMessage(error)}`;
    }
    const summarize = (items: Array<{ name: string; value: string }>) => ({
      variable_names: items.map((item) => item.name),
      variable_count: items.length,
      telephony: telephonyEnvironmentSnapshot(items),
    });
    await transaction(async (client) => {
      await audit(
        client,
        session,
        'cloud_run.environment_updated',
        'cloud_run_service',
        service,
        summarize(updated.before.env),
        {
          ...summarize(updated.after.env),
          latest_ready_revision: updated.after.latestReadyRevision,
          economics_job: economicsJob,
        },
        { ...metadata, economics_job_warning: economicsJobWarning },
      );
    });
    revalidatePath('/configuracion');
    return {
      ok: true,
      latestReadyRevision: updated.after.latestReadyRevision,
      warning: economicsJobWarning,
    };
  } catch (error) {
    return { error: errorMessage(error) };
  }
}

export async function savePlanAction(formData: FormData) {
  const { session } = await auditContext();
  let payload;
  try { payload = planSchema.parse(parseJson<unknown>(formData, 'payload')); } catch { return { error: 'Revisa el nombre, moneda, precios y límites del plan.' }; }
  if (new Set(payload.components.map((component) => component.code)).size !== payload.components.length) return { error: 'Cada código de componente debe ser único dentro del plan.' };
  const planId = payload.id || `${payload.name.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '').slice(0, 48) || 'plan'}-${randomUUID().slice(0, 8)}`;
  try {
    await transaction(async (client) => {
      const existing = await client.query<Record<string, unknown>>('SELECT * FROM billing_plans WHERE id = $1 FOR UPDATE', [planId]);
      const beforePlan = existing.rows[0] ?? null;
      if (beforePlan && payload.expectedVersion) {
        const version = beforePlan.updated_at ? new Date(String(beforePlan.updated_at)).toISOString() : '';
        if (version !== payload.expectedVersion) throw new Error('El plan ha cambiado en otra ventana. Recarga y vuelve a revisar el resumen.');
      }
      if (beforePlan) {
        await client.query('UPDATE billing_plans SET name = $1, description = $2, currency = $3, active = $4, updated_at = now() WHERE id = $5', [payload.name, payload.description || null, payload.currency, payload.active, planId]);
      } else {
        await client.query('INSERT INTO billing_plans (id, name, description, currency, active) VALUES ($1, $2, $3, $4, $5)', [planId, payload.name, payload.description || null, payload.currency, payload.active]);
      }
      await audit(client, session, beforePlan ? 'plan.updated' : 'plan.created', 'billing_plan', planId, beforePlan, payload, { component_count: payload.components.length });
      const oldComponents = await client.query<Record<string, unknown>>('SELECT * FROM billing_plan_components WHERE plan_id = $1 FOR UPDATE', [planId]);
      const incomingCodes = new Set<string>(payload.components.map((component) => component.code));
      for (const old of oldComponents.rows) {
        if (!incomingCodes.has(String(old.code))) {
          await audit(client, session, 'component.deleted', 'billing_plan_component', `${planId}:${old.code}`, old, null);
          await client.query('DELETE FROM billing_plan_components WHERE plan_id = $1 AND code = $2', [planId, old.code]);
        }
      }
      for (const component of payload.components) {
        const old = oldComponents.rows.find((row) => String(row.code) === component.code) ?? null;
        await client.query(
          `INSERT INTO billing_plan_components (plan_id, code, name, description, fixed_fee, meter_code, included_units, unit_label, overage_unit_price, is_addon, enabled, sort_order)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
           ON CONFLICT (plan_id, code) DO UPDATE SET name=EXCLUDED.name, description=EXCLUDED.description, fixed_fee=EXCLUDED.fixed_fee,
             meter_code=EXCLUDED.meter_code, included_units=EXCLUDED.included_units, unit_label=EXCLUDED.unit_label,
             overage_unit_price=EXCLUDED.overage_unit_price, is_addon=EXCLUDED.is_addon, enabled=EXCLUDED.enabled, sort_order=EXCLUDED.sort_order`,
          [planId, component.code, component.name, component.description || null, component.fixed_fee, component.meter_code || null, component.included_units, component.unit_label || null, component.overage_unit_price, component.is_addon, component.enabled, component.sort_order],
        );
        await audit(client, session, old ? 'component.updated' : 'component.created', 'billing_plan_component', `${planId}:${component.code}`, old, component);
      }
    });
    revalidatePath('/inicio'); revalidatePath('/planes'); revalidatePath(`/planes/${planId}`);
    return { ok: true, id: planId };
  } catch (error) { return { error: errorMessage(error) }; }
}

export async function duplicatePlanAction(formData: FormData) {
  const { session } = await auditContext();
  const sourceId = String(formData.get('plan_id') ?? '');
  const name = String(formData.get('name') ?? '').trim();
  if (!sourceId || !name) return { error: 'Indica un nombre para el duplicado.' };
  try {
    const id = `${name.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '').slice(0, 48) || 'plan'}-${randomUUID().slice(0, 8)}`;
    await transaction(async (client) => {
      const source = await client.query<Record<string, unknown>>('SELECT * FROM billing_plans WHERE id = $1 FOR UPDATE', [sourceId]);
      if (!source.rows[0]) throw new Error('El plan original no existe.');
      const components = await client.query<Record<string, unknown>>('SELECT * FROM billing_plan_components WHERE plan_id = $1 ORDER BY sort_order, id', [sourceId]);
      await client.query('INSERT INTO billing_plans (id, name, description, currency, active) VALUES ($1,$2,$3,$4,true)', [id, name, source.rows[0].description, source.rows[0].currency]);
      for (const component of components.rows) await client.query('INSERT INTO billing_plan_components (plan_id, code, name, description, fixed_fee, meter_code, included_units, unit_label, overage_unit_price, is_addon, enabled, sort_order) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)', [id, component.code, component.name, component.description, component.fixed_fee, component.meter_code, component.included_units, component.unit_label, component.overage_unit_price, component.is_addon, component.enabled, component.sort_order]);
      await audit(client, session, 'plan.duplicated', 'billing_plan', id, null, { source_plan_id: sourceId, name, components: components.rows });
    });
    revalidatePath('/planes');
    return { ok: true, id };
  } catch (error) { return { error: errorMessage(error) }; }
}

export async function deletePlanAction(formData: FormData) {
  const { session } = await auditContext();
  const id = String(formData.get('plan_id') ?? '');
  const confirmation = String(formData.get('confirmation') ?? '');
  if (!id) return { error: 'Plan no válido.' };
  try {
    const batchId = randomUUID();
    await transaction(async (client) => {
      const plan = await client.query<Record<string, unknown>>('SELECT * FROM billing_plans WHERE id = $1 FOR UPDATE', [id]);
      if (!plan.rows[0]) throw new Error('El plan no existe.');
      if (confirmation !== String(plan.rows[0].name)) throw new Error('La confirmación no coincide con el nombre del plan.');
      const subscriptions = await client.query<Record<string, unknown>>('SELECT * FROM billing_subscriptions WHERE plan_id = $1 FOR UPDATE', [id]);
      if (subscriptions.rows.some(row=>row.payment_provider==='stripe')) throw new Error('Este plan tiene contratos Stripe con historial financiero. Archívalo desactivándolo; no se puede borrar.');
      const components = await client.query<Record<string, unknown>>('SELECT * FROM billing_plan_components WHERE plan_id = $1 FOR UPDATE', [id]);
      const subscriptionIds = subscriptions.rows.map((row) => Number(row.id));
      const memberships = subscriptionIds.length ? await client.query<Record<string, unknown>>('SELECT * FROM billing_subscription_restaurants WHERE subscription_id = ANY($1::bigint[])', [subscriptionIds]) : { rows: [] };
      const events = subscriptionIds.length ? await client.query<Record<string, unknown>>('SELECT * FROM billing_usage_events WHERE subscription_id = ANY($1::bigint[])', [subscriptionIds]) : { rows: [] };
      await audit(client, session, 'plan.deleted', 'billing_plan', id, { plan: plan.rows[0], components: components.rows, subscriptions: subscriptions.rows, memberships: memberships.rows, events: events.rows }, null, {}, batchId);
      for (const component of components.rows) await audit(client, session, 'component.deleted.cascade', 'billing_plan_component', `${id}:${component.code}`, component, null, {}, batchId);
      for (const subscription of subscriptions.rows) await audit(client, session, 'subscription.deleted.cascade', 'billing_subscription', String(subscription.id), subscription, null, {}, batchId);
      for (const membership of memberships.rows) await audit(client, session, 'membership.deleted.cascade', 'billing_subscription_restaurant', `${membership.subscription_id}:${membership.restaurant_id}`, membership, null, {}, batchId);
      for (const event of events.rows) await audit(client, session, 'usage.deleted.cascade', 'billing_usage_event', String(event.id), event, null, {}, batchId);
      await client.query('DELETE FROM billing_usage_events WHERE subscription_id = ANY($1::bigint[])', [subscriptionIds]);
      await client.query('DELETE FROM billing_subscription_restaurants WHERE subscription_id = ANY($1::bigint[])', [subscriptionIds]);
      await client.query('DELETE FROM billing_subscriptions WHERE plan_id = $1', [id]);
      await client.query('DELETE FROM billing_plan_components WHERE plan_id = $1', [id]);
      await client.query('DELETE FROM billing_plans WHERE id = $1', [id]);
    });
    revalidatePath('/inicio'); revalidatePath('/planes'); revalidatePath('/consumo');
    return { ok: true };
  } catch (error) { return { error: errorMessage(error) }; }
}

export async function saveSubscriptionAction(formData: FormData) {
  const { session } = await auditContext();
  let payload;
  try { payload = subscriptionSchema.parse(parseJson<unknown>(formData, 'payload')); } catch { return { error: 'Revisa la fecha, periodicidad y restaurantes.' }; }
  try {
    const result = await transaction(async (client) => {
      const existing = payload.id ? await client.query<Record<string, unknown>>('SELECT * FROM billing_subscriptions WHERE id = $1 FOR UPDATE', [payload.id]) : { rows: [] };
      let id = payload.id;
      if (existing.rows[0]?.payment_provider === 'stripe') throw new Error('Gestiona esta contratación desde Pagos. Sus condiciones económicas están conservadas.');
      if (existing.rows[0]?.cancellation_requested_at) throw new Error('Esta suscripción tiene una baja programada o efectiva. Crea una nueva contratación para cambiar sus condiciones.');
      if (payload.payment_provider === 'stripe') {
        if (payload.id) throw new Error('Para vincular un acuerdo local, crea una nueva contratación Stripe. El anterior se cerrará al confirmar el pago.');
        if (!payload.restaurant_ids.length || new Set(payload.restaurant_ids).size !== payload.restaurant_ids.length) throw new Error('Selecciona restaurantes distintos.');
        if (!payload.payer_email || !z.email().safeParse(payload.payer_email).success) throw new Error('Indica el correo del pagador.');
        if (![1,3,6,12,24].includes(payload.billing_interval_months)) throw new Error('Selecciona una periodicidad admitida por Stripe.');
        const restaurants=await client.query('SELECT id FROM restaurantes WHERE id=ANY($1::text[]) ORDER BY id FOR UPDATE',[payload.restaurant_ids]);
        if (restaurants.rows.length!==payload.restaurant_ids.length) throw new Error('Hay restaurantes que no existen.');
        const occupied=await client.query(`SELECT 1 FROM billing_subscription_restaurants m JOIN billing_subscriptions s ON s.id=m.subscription_id
          WHERE m.restaurant_id=ANY($1::text[]) AND m.left_at IS NULL AND s.payment_provider='stripe'
          AND (m.cancellation_effective_at IS NULL OR m.cancellation_effective_at>now())
          AND (s.cancellation_effective_at IS NULL OR s.cancellation_effective_at>now())`,[payload.restaurant_ids]);
        if (occupied.rows.length) throw new Error('Un restaurante ya tiene una contratación Stripe vigente.');
        const draft=await client.query(`SELECT id FROM billing_subscriptions WHERE payment_provider='stripe'
          AND stripe_subscription_id IS NULL AND cancellation_effective_at IS NULL
          AND pending_restaurant_ids ?| $1::text[]`,[payload.restaurant_ids]);
        if (draft.rows.length) throw new Error('Un restaurante ya tiene una contratación pendiente. Genera o cancela su enlace desde Pagos.');
        const plan=(await client.query('SELECT * FROM billing_plans WHERE id=$1 AND active=true FOR SHARE',[payload.plan_id])).rows[0];
        if (!plan) throw new Error('El plan no existe o está inactivo.');
        const components=(await client.query(`SELECT code,name,description,fixed_fee::text,meter_code,included_units::text,unit_label,
          overage_unit_price::text,enabled,is_addon,sort_order FROM billing_plan_components WHERE plan_id=$1 ORDER BY sort_order,id`,[payload.plan_id])).rows;
        const agreement:Agreement={name:plan.name,description:plan.description,currency:plan.currency,interval_months:payload.billing_interval_months,components:components as Agreement['components']};
        if (fixedMinor(agreement)<=0) throw new Error('El acuerdo Stripe necesita una cuota fija mayor que cero.');
        variableLines(agreement,[]);
        const inserted=await client.query<{id:number;updated_at:Date}>(`INSERT INTO billing_subscriptions
          (plan_id,display_name,starts_on,billing_interval_months,active,payment_provider,payer_email,stripe_tax_enabled,agreement_snapshot,pending_restaurant_ids,payment_status)
          VALUES ($1,$2,$3,$4,false,'stripe',$5,$6,$7::jsonb,$8::jsonb,'pending_payment') RETURNING id,updated_at`,
          [payload.plan_id,payload.display_name||null,payload.starts_on,payload.billing_interval_months,payload.payer_email,payload.stripe_tax_enabled,JSON.stringify(agreement),JSON.stringify(payload.restaurant_ids)]);
        await audit(client,session,'subscription.stripe_created','billing_subscription',String(inserted.rows[0].id),null,{...payload,active:false,agreement_snapshot:agreement});
        return {id:Number(inserted.rows[0].id),updatedAt:inserted.rows[0].updated_at.toISOString()};
      }
      if (existing.rows[0] && String(existing.rows[0].plan_id) !== payload.plan_id) throw new Error('La suscripción no pertenece a este plan.');
      if (existing.rows[0] && payload.expectedVersion && new Date(String(existing.rows[0].updated_at)).toISOString() !== payload.expectedVersion) throw new Error('La suscripción ha cambiado en otra ventana. Recarga antes de guardar.');
      let updatedAt: string;
      if (existing.rows[0]) {
        const updated = await client.query<{ updated_at: Date }>('UPDATE billing_subscriptions SET display_name=$1, starts_on=$2, billing_interval_months=$3, active=$4, updated_at=now() WHERE id=$5 RETURNING updated_at', [payload.display_name || null, payload.starts_on, payload.billing_interval_months, payload.active, id]);
        updatedAt = updated.rows[0].updated_at.toISOString();
      } else {
        const inserted = await client.query<{ id: number; updated_at: Date }>('INSERT INTO billing_subscriptions (plan_id, display_name, starts_on, billing_interval_months, active) VALUES ($1,$2,$3,$4,$5) RETURNING id, updated_at', [payload.plan_id, payload.display_name || null, payload.starts_on, payload.billing_interval_months, payload.active]);
        id = Number(inserted.rows[0].id);
        updatedAt = inserted.rows[0].updated_at.toISOString();
      }
      const beforeMembers = await client.query<Record<string, unknown>>('SELECT * FROM billing_subscription_restaurants WHERE subscription_id = $1', [id]);
      await client.query(`UPDATE billing_subscription_restaurants SET left_at = LEAST(COALESCE(cancellation_effective_at,now()),now())
        WHERE subscription_id = $1 AND left_at IS NULL
          AND ($2::boolean = false OR NOT (restaurant_id = ANY($3::text[])))`, [id, payload.active, payload.restaurant_ids]);
      if (payload.active) for (const restaurantId of payload.restaurant_ids) {
        const paid=await client.query(`SELECT 1 FROM billing_subscription_restaurants m JOIN billing_subscriptions s ON s.id=m.subscription_id
          WHERE m.restaurant_id=$1 AND m.left_at IS NULL AND s.payment_provider='stripe'
          AND (m.cancellation_effective_at IS NULL OR m.cancellation_effective_at>now())
          AND (s.cancellation_effective_at IS NULL OR s.cancellation_effective_at>now())`,[restaurantId]);
        if (paid.rows.length) throw new Error('No se puede sustituir una contratación Stripe vigente desde un acuerdo local.');
        await client.query('UPDATE billing_subscription_restaurants SET left_at = LEAST(COALESCE(cancellation_effective_at,now()),now()) WHERE restaurant_id = $1 AND left_at IS NULL AND subscription_id <> $2', [restaurantId, id]);
        await client.query(`INSERT INTO billing_subscription_restaurants (subscription_id, restaurant_id, joined_at, left_at)
          SELECT $1::bigint,$2::varchar(64),now(),NULL::timestamptz WHERE NOT EXISTS (
            SELECT 1 FROM billing_subscription_restaurants
            WHERE subscription_id = $1::bigint AND restaurant_id = $2::varchar(64) AND left_at IS NULL
          )`, [id, restaurantId]);
      }
      await audit(client, session, existing.rows[0] ? 'subscription.updated' : 'subscription.created', 'billing_subscription', String(id), existing.rows[0] ?? null, payload, { members_before: beforeMembers.rows, members_after: payload.restaurant_ids });
      return { id, updatedAt };
    });
    revalidatePath('/inicio'); revalidatePath('/planes'); revalidatePath('/pagos');
    return { ok: true, id: result.id, updatedAt: result.updatedAt };
  } catch (error) { return { error: errorMessage(error) }; }
}

export async function saveUsageEventAction(formData: FormData) {
  const { session } = await auditContext();
  let payload;
  try { payload = usageSchema.parse(parseJson<unknown>(formData, 'payload')); } catch { return { error: 'Revisa el restaurante, contador, fecha y cantidad.' }; }
  try {
    const result = await transaction(async (client) => {
      const member = await client.query(`SELECT 1 FROM billing_subscription_restaurants
        WHERE subscription_id = $1 AND restaurant_id = $2 AND joined_at <= $3::timestamptz
          AND (left_at IS NULL OR left_at > $3::timestamptz) AND (cancellation_effective_at IS NULL OR cancellation_effective_at>$3::timestamptz)`, [payload.subscription_id, payload.restaurant_id, payload.occurred_at]);
      if (!member.rows[0]) throw new Error('El restaurante no pertenece a esa suscripción en la fecha indicada.');
      const old = payload.id ? await client.query<Record<string, unknown>>('SELECT * FROM billing_usage_events WHERE id = $1 FOR UPDATE', [payload.id]) : { rows: [] };
      if (old.rows[0] && payload.expectedVersion && new Date(String(old.rows[0].updated_at)).toISOString() !== payload.expectedVersion) throw new Error('El evento ha cambiado en otra ventana. Recarga antes de guardar.');
      let id = payload.id;
      const values = [payload.subscription_id, payload.restaurant_id, payload.meter_code, payload.quantity, payload.occurred_at, payload.source, payload.reference, JSON.stringify(payload.details)];
      if (old.rows[0]) { await client.query('UPDATE billing_usage_events SET subscription_id=$1, restaurant_id=$2, meter_code=$3, quantity=$4, occurred_at=$5, source=$6, reference=$7, details=$8::jsonb, updated_at=now() WHERE id=$9', [...values, id]); }
      else id = Number((await client.query<{ id: number }>('INSERT INTO billing_usage_events (subscription_id, restaurant_id, meter_code, quantity, occurred_at, source, reference, details) VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb) RETURNING id', values)).rows[0].id);
      await audit(client, session, old.rows[0] ? 'usage.updated' : 'usage.created', 'billing_usage_event', String(id), old.rows[0] ?? null, payload);
      return id;
    });
    revalidatePath('/inicio'); revalidatePath('/consumo');
    return { ok: true, id: result };
  } catch (error) { return { error: errorMessage(error) }; }
}

export async function deleteUsageEventAction(formData: FormData) {
  const { session } = await auditContext();
  const id = Number(formData.get('id'));
  const expectedVersion = String(formData.get('expectedVersion') ?? '');
  if (!Number.isInteger(id) || id <= 0) return { error: 'Evento no válido.' };
  try {
    await transaction(async (client) => {
      const old = await client.query<Record<string, unknown>>('SELECT * FROM billing_usage_events WHERE id = $1 FOR UPDATE', [id]);
      if (!old.rows[0]) throw new Error('El evento ya no existe.');
      if (expectedVersion && new Date(String(old.rows[0].updated_at)).toISOString() !== expectedVersion) throw new Error('El evento ha cambiado en otra ventana. Recarga antes de borrarlo.');
      await audit(client, session, 'usage.deleted', 'billing_usage_event', String(id), old.rows[0], null);
      await client.query('DELETE FROM billing_usage_events WHERE id = $1', [id]);
    });
    revalidatePath('/inicio'); revalidatePath('/consumo');
    return { ok: true };
  } catch (error) { return { error: errorMessage(error) }; }
}

export async function changePasswordAction(formData: FormData) {
  const current = String(formData.get('current_password') ?? '');
  const next = String(formData.get('new_password') ?? '');
  if (next.length < 8) return { error: 'La nueva contraseña debe tener al menos 8 caracteres.' };
  try { await updatePassword(current, next); } catch (error) { return { error: errorMessage(error) }; }
  redirect('/login?changed=1');
}
