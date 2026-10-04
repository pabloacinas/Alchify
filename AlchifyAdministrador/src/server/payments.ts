import 'server-only';
import { randomUUID } from 'node:crypto';
import type Stripe from 'stripe';
import type { PoolClient } from 'pg';
import { query, transaction } from './db';
import { stripeClient, billingBaseUrl } from './stripe';
import { fixedMinor, variableLines, type Agreement } from './payment-contract';

export type PaymentSubscription = {
  id: number; plan_id: string; display_name: string | null; starts_on: string; billing_interval_months: number;
  active: boolean; payment_provider: string; payer_email: string | null; stripe_tax_enabled: boolean;
  agreement_snapshot: Agreement | null; pending_restaurant_ids: string[]; stripe_customer_id: string | null;
  stripe_subscription_id: string | null; payment_status: string | null; checkout_session_id: string | null;
  checkout_url: string | null; checkout_expires_at: Date | null; checkout_generation: number;
  period_start: Date | null; period_end: Date | null; cancellation_requested_at: Date | null;
  cancellation_effective_at: Date | null; updated_at: Date;
};
type Operation = { id: string; subscription_id: number; kind: string; payload: Record<string, unknown>; status: string;created_at:Date };
type Actor = { id: number; username: string };
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const asId = (object: string | { id: string } | null | undefined) => typeof object === 'string' ? object : object?.id;
const instant = (seconds: number) => new Date(seconds * 1000);
const stamp = (value: Date | string) => new Date(value).toISOString();
const operationKey = (sub: number, start: Date | string, end: Date | string) => `alchify:${sub}:${stamp(start)}:${stamp(end)}`;

async function recordAudit(client: PoolClient, actor: Actor | null, action: string, id: number | string, before: unknown, after: unknown) {
  await client.query(`INSERT INTO admin_audit_log (admin_user_id, username_snapshot, action, entity_type, entity_id, before_snapshot, after_snapshot, metadata)
    VALUES ($1,$2,$3,'billing_subscription',$4,$5::jsonb,$6::jsonb,$7::jsonb)`,
  [actor?.id ?? null, actor?.username ?? 'stripe', action, String(id), JSON.stringify(before), JSON.stringify(after), JSON.stringify({ actor_type: actor ? 'admin' : 'stripe' })]);
}

export async function enqueuePaymentOperation(id: number, kind: 'checkout' | 'cancel' | 'tax', payload: Record<string, unknown>, actor: Actor) {
  return transaction(async client => {
    const sub = (await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE id=$1 FOR UPDATE', [id])).rows[0];
    if (!sub) throw new Error('La suscripción no existe.');
    if (sub.payment_provider !== 'stripe' && kind !== 'cancel') throw new Error('Esta contratación no utiliza Stripe.');
    if (kind === 'checkout' && (sub.stripe_subscription_id || sub.cancellation_requested_at)) throw new Error('La contratación ya está vinculada o cancelada.');
    if (kind === 'cancel' && sub.cancellation_effective_at && new Date(sub.cancellation_effective_at) <= new Date()) throw new Error('La contratación ya terminó.');
    const pending = (await client.query<Operation>(`SELECT * FROM billing_payment_operations
      WHERE subscription_id=$1 AND kind=$2 AND status <> 'done' ORDER BY created_at LIMIT 1`, [id, kind])).rows[0];
    if (pending) {
      if (JSON.stringify(pending.payload) !== JSON.stringify(payload)) throw new Error('Hay una operación pendiente. Complétala antes de cambiar su alcance.');
      return pending.id;
    }
    const operationId = randomUUID();
    await client.query('INSERT INTO billing_payment_operations (id,subscription_id,kind,payload) VALUES ($1,$2,$3,$4::jsonb)', [operationId,id,kind,JSON.stringify(payload)]);
    await recordAudit(client,actor,`subscription.${kind}_requested`,id,sub,{ operation_id: operationId, ...payload });
    return operationId;
  });
}

export async function processPaymentOperation(id: string) {
  if (!uuidPattern.test(id)) throw new Error('Operación no válida.');
  try {
    await transaction(async client=>{
      const op=(await client.query<Operation>('SELECT * FROM billing_payment_operations WHERE id=$1',[id])).rows[0];
      if (!op || op.status==='done' || op.kind!=='cancel' || op.payload.mode!=='immediate') return;
      const sub=(await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE id=$1 FOR UPDATE',[op.subscription_id])).rows[0];
      if(sub?.stripe_subscription_id && sub.period_start) await closeCycle(client,sub,new Date(sub.period_start),new Date(op.created_at));
    });
    return await transaction(async client => {
      const op = (await client.query<Operation>('SELECT * FROM billing_payment_operations WHERE id=$1 FOR UPDATE',[id])).rows[0];
      if (!op) throw new Error('La operación no existe.');
      const sub = (await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE id=$1 FOR UPDATE',[op.subscription_id])).rows[0];
      if (op.status === 'done') return { checkout_url: sub.checkout_url };
      const before={...sub};
      if (op.kind === 'checkout') await createCheckout(client,sub,op);
      else if (op.kind === 'cancel') await cancelAgreement(client,sub,op);
      else if (op.kind === 'tax') await changeTax(client,sub,op);
      else throw new Error('Operación desconocida.');
      await client.query("UPDATE billing_payment_operations SET status='done',error=NULL,updated_at=now() WHERE id=$1",[id]);
      const after=(await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE id=$1',[sub.id])).rows[0];
      await recordAudit(client,null,`subscription.${op.kind}_completed`,sub.id,before,{...after,operation_id:id});
      return { checkout_url: sub.checkout_url };
    });
  } catch (error) {
    await query("UPDATE billing_payment_operations SET status='failed',error=$2,updated_at=now() WHERE id=$1 AND status <> 'done'",[id,error instanceof Error ? error.message.slice(0,500) : 'Error de Stripe']);
    throw error;
  }
}

async function createCheckout(client: PoolClient, sub: PaymentSubscription, op: Operation) {
  const stripe = stripeClient();
  const agreement = sub.agreement_snapshot;
  if (!agreement || !sub.payer_email) throw new Error('Faltan las condiciones o el correo del pagador.');
  if (![1,3,6,12,24].includes(agreement.interval_months)) throw new Error('Stripe admite aquí ciclos de 1, 3, 6, 12 o 24 meses.');
  if (sub.checkout_session_id) {
    const previous = await stripe.checkout.sessions.retrieve(sub.checkout_session_id);
    if (previous.status === 'complete') throw new Error('El enlace ya se pagó. Sincroniza antes de generar otro.');
    if (previous.status === 'open' && !op.payload.regenerate) { sub.checkout_url = previous.url; return; }
    if (previous.status === 'open') await stripe.checkout.sessions.expire(previous.id);
  }
  let customer = sub.stripe_customer_id;
  if (!customer) {
    for await (const candidate of stripe.customers.list({email:sub.payer_email,limit:100})) {
      if (candidate.metadata?.alchify_subscription_id===String(sub.id)) {customer=candidate.id;break;}
    }
    customer ??= (await stripe.customers.create({ email: sub.payer_email, metadata: { alchify_subscription_id: String(sub.id) } },{ idempotencyKey: `customer:${sub.id}` })).id;
  }
  // An API success followed by a local rollback must not create another subscription days later.
  for await (const previous of stripe.checkout.sessions.list({customer,limit:100})) {
    if (previous.metadata?.operation_id !== op.id) continue;
    await client.query(`UPDATE billing_subscriptions SET stripe_customer_id=$2,checkout_session_id=$3,checkout_url=$4,
      checkout_expires_at=$5,updated_at=now() WHERE id=$1`,[sub.id,customer,previous.id,previous.status==='open'?previous.url:null,instant(previous.expires_at)]);
    // Recover the mapping even if the customer paid after an interrupted local save.
    sub.checkout_url=previous.status==='open'?previous.url:null;
    if (previous.status==='complete' && asId(previous.subscription)) {
      const remote=await stripe.subscriptions.retrieve(asId(previous.subscription)!);
      await client.query('UPDATE billing_subscriptions SET stripe_subscription_id=$2 WHERE id=$1',[sub.id,remote.id]);
      const recovered={...sub,stripe_customer_id:customer,stripe_subscription_id:remote.id};
      await syncSubscription(client,recovered,remote);
      if (asId(remote.latest_invoice)) await syncInvoice(client,recovered,await stripe.invoices.retrieve(asId(remote.latest_invoice)!));
    }
    return;
  }
  const base = billingBaseUrl();
  const checkout = await stripe.checkout.sessions.create({
    mode: 'subscription', customer, allowed_payment_method_types: ['card'], billing_address_collection: 'required',
    customer_update: { address: 'auto', name: 'auto' }, tax_id_collection: { enabled: true },
    automatic_tax: { enabled: sub.stripe_tax_enabled }, client_reference_id: String(sub.id),
    metadata: { alchify_subscription_id: String(sub.id), operation_id: op.id },
    subscription_data: { metadata: { alchify_subscription_id: String(sub.id) } },
    line_items: [{ quantity: 1, price_data: { currency: agreement.currency.toLowerCase(), unit_amount: fixedMinor(agreement),
      recurring: { interval: 'month', interval_count: agreement.interval_months }, tax_behavior: 'exclusive',
      product_data: { name: sub.display_name || agreement.name } } }],
    success_url: `${base}/pago/completado?session_id={CHECKOUT_SESSION_ID}`, cancel_url: `${base}/pago/cancelado`,
  },{ idempotencyKey: `checkout:${op.id}` });
  if (checkout.status !== 'open') throw new Error('La sesión anterior ya terminó. Sincroniza o genera una operación nueva.');
  await client.query(`UPDATE billing_subscriptions SET stripe_customer_id=$2,checkout_session_id=$3,checkout_url=$4,
    checkout_expires_at=$5,checkout_generation=checkout_generation+1,updated_at=now() WHERE id=$1`,
    [sub.id,customer,checkout.id,checkout.url,instant(checkout.expires_at)]);
  sub.checkout_url = checkout.url;
}

async function changeTax(client: PoolClient, sub: PaymentSubscription, op: Operation) {
  const enabled = Boolean(op.payload.enabled);
  if (sub.stripe_subscription_id) await stripeClient().subscriptions.update(sub.stripe_subscription_id,{ automatic_tax: { enabled } },{idempotencyKey:`tax:${op.id}`});
  else if (sub.checkout_session_id) {
    const session = await stripeClient().checkout.sessions.retrieve(sub.checkout_session_id);
    if (session.status === 'complete') throw new Error('Sincroniza el pago antes de cambiar los impuestos.');
    if (session.status === 'open') await stripeClient().checkout.sessions.expire(session.id);
  }
  await client.query(`UPDATE billing_subscriptions SET stripe_tax_enabled=$2,checkout_url=NULL,checkout_session_id=NULL,
    checkout_expires_at=NULL,updated_at=now() WHERE id=$1`,[sub.id,enabled]);
}

async function cancelAgreement(client: PoolClient, sub: PaymentSubscription, op: Operation) {
  const now = new Date();
  let end = now;
  if (sub.stripe_subscription_id) {
    const stripe = stripeClient();
    const remote = await stripe.subscriptions.retrieve(sub.stripe_subscription_id);
    end = remote.status === 'canceled' ? instant(remote.ended_at ?? remote.canceled_at ?? Math.floor(now.valueOf()/1000))
      : op.payload.mode === 'immediate' ? new Date(op.created_at) : instant(remote.items.data[0].current_period_end);
    if (sub.cancellation_effective_at && new Date(sub.cancellation_effective_at)<end) end=new Date(sub.cancellation_effective_at);
    if (remote.status !== 'canceled') {
      if (end<=now) await stripe.subscriptions.cancel(remote.id,{ invoice_now: false, prorate: false },{ idempotencyKey: `cancel:${op.id}` });
      else await stripe.subscriptions.update(remote.id,end.valueOf()===remote.items.data[0].current_period_end*1000
        ? { cancel_at_period_end: true } : {cancel_at:Math.floor(end.valueOf()/1000)}, { idempotencyKey: `cancel:${op.id}` });
    }
  } else if (sub.payment_provider === 'stripe') {
    if (sub.checkout_session_id) {
      const session = await stripeClient().checkout.sessions.retrieve(sub.checkout_session_id);
      if (session.status === 'complete') throw new Error('Sincroniza el primer pago antes de cancelar.');
      if (session.status === 'open') await stripeClient().checkout.sessions.expire(session.id);
    }
  } else if (op.payload.mode !== 'immediate') {
    const { currentCycle, calendarDate } = await import('./billing');
    // Each local membership preserves its own calendar/timezone cutoff.
    const members = (await client.query<{id:number; timezone:string}>(`SELECT m.id,r.timezone FROM billing_subscription_restaurants m
      JOIN restaurantes r ON r.id=m.restaurant_id WHERE m.subscription_id=$1 AND m.left_at IS NULL`,[sub.id])).rows;
    if (!members.length) throw new Error('La suscripción no tiene miembros vigentes.');
    const { Temporal } = await import('@js-temporal/polyfill');
    const ends: Date[] = [];
    for (const member of members) {
      const day = currentCycle(sub.starts_on,sub.billing_interval_months,calendarDate(now,member.timezone)).end;
      const cutoff = new Date(Number(Temporal.PlainDate.from(day).toZonedDateTime(member.timezone).epochMilliseconds));
      ends.push(cutoff);
      await client.query(`UPDATE billing_subscription_restaurants SET cancellation_requested_at=COALESCE(cancellation_requested_at,now()),
        cancellation_effective_at=LEAST(COALESCE(cancellation_effective_at,$2),$2) WHERE id=$1`,[member.id,cutoff]);
    }
    end = new Date(Math.max(...ends.map(value => value.valueOf())));
  }
  await client.query(`UPDATE billing_subscriptions SET cancellation_requested_at=COALESCE(cancellation_requested_at,now()),
    cancellation_effective_at=$2,active=CASE WHEN $2::timestamptz<=now() THEN false ELSE active END,
    checkout_url=NULL,updated_at=now() WHERE id=$1`,[sub.id,end]);
  await client.query(`UPDATE billing_subscription_restaurants SET cancellation_requested_at=COALESCE(cancellation_requested_at,now()),
    cancellation_effective_at=LEAST(COALESCE(cancellation_effective_at,$2),$2) WHERE subscription_id=$1 AND left_at IS NULL`,[sub.id,end]);
  if (sub.stripe_subscription_id && end <= now && sub.period_start) await settleFinal(client,sub,end);
}

export async function processStripeEvent(event: Stripe.Event) {
  const allowed = /^(checkout\.session\.(completed|expired)|customer\.subscription\.(created|updated|deleted)|invoice\.(created|finalized|paid|payment_failed|payment_action_required|voided|marked_uncollectible)|charge\.(refunded|dispute\.created))$/;
  if (!allowed.test(event.type)) return;
  if (event.livemode !== Boolean(process.env.STRIPE_SECRET_KEY?.includes('_live_'))) throw new Error('El evento pertenece a otro entorno Stripe.');
  const object = event.data.object as { id: string };
  await query(`INSERT INTO billing_stripe_events (id,event_type,object_id) VALUES ($1,$2,$3) ON CONFLICT(id) DO NOTHING`,[event.id,event.type,object.id]);
  try {
    // Commit the ledger snapshot before external invoice writes. A provider success followed
    // by a SQL rollback must reuse the same quantities and prices on its next attempt.
    if (event.type.startsWith('invoice.')) {
      const invoice=await stripeClient().invoices.retrieve(object.id);
      if (invoice.billing_reason==='subscription_cycle' && invoice.period_end>invoice.period_start) await transaction(async client=>{
        const sub=(await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE stripe_subscription_id=$1 FOR UPDATE',
          [asId(invoice.parent?.subscription_details?.subscription)??''])).rows[0];
        if (sub && asId(invoice.customer)===sub.stripe_customer_id) await closeCycle(client,sub,instant(invoice.period_start),instant(invoice.period_end));
      });
    } else if (event.type.startsWith('customer.subscription.')) {
      const remote=await stripeClient().subscriptions.retrieve(object.id);
      if(remote.status==='canceled') await transaction(async client=>{
        const sub=(await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE stripe_subscription_id=$1 FOR UPDATE',[remote.id])).rows[0];
        if(sub?.period_start && asId(remote.customer)===sub.stripe_customer_id) {
          const end=instant(remote.ended_at??remote.canceled_at!);
          await closeCycle(client,sub,new Date(sub.period_start),sub.cancellation_effective_at?new Date(Math.min(end.valueOf(),new Date(sub.cancellation_effective_at).valueOf())):end);
        }
      });
    }
    await transaction(async client => {
      const saved = (await client.query<{status:string}>('SELECT status FROM billing_stripe_events WHERE id=$1 FOR UPDATE',[event.id])).rows[0];
      if (saved.status === 'done') return;
      const stripe = stripeClient();
      if (event.type.startsWith('checkout.session.')) {
        const checkout = await stripe.checkout.sessions.retrieve(object.id);
        const sub = (await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE checkout_session_id=$1 FOR UPDATE',[checkout.id])).rows[0];
        if (sub && checkout.status === 'complete' && asId(checkout.subscription)) {
          if (asId(checkout.customer) !== sub.stripe_customer_id) throw new Error('El pagador no coincide.');
          await client.query('UPDATE billing_subscriptions SET stripe_subscription_id=$2,updated_at=now() WHERE id=$1',[sub.id,asId(checkout.subscription)]);
          const remote = await stripe.subscriptions.retrieve(asId(checkout.subscription)!);
          await syncSubscription(client,{...sub,stripe_subscription_id:remote.id},remote);
          if (asId(remote.latest_invoice)) await syncInvoice(client,{...sub,stripe_subscription_id:remote.id},await stripe.invoices.retrieve(asId(remote.latest_invoice)!));
        } else if (sub && checkout.status === 'expired') await client.query("UPDATE billing_subscriptions SET checkout_url=NULL,payment_status='checkout_expired',updated_at=now() WHERE id=$1",[sub.id]);
      } else if (event.type.startsWith('customer.subscription.')) {
        const remote = await stripe.subscriptions.retrieve(object.id);
        const sub = (await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE stripe_subscription_id=$1 FOR UPDATE',[remote.id])).rows[0];
        if (sub) {
          await syncSubscription(client,sub,remote);
        }
      } else if (event.type.startsWith('invoice.')) {
        const invoice = await stripe.invoices.retrieve(object.id);
        const remoteId = asId(invoice.parent?.subscription_details?.subscription);
        const sub = (await client.query<PaymentSubscription>(`SELECT * FROM billing_subscriptions
          WHERE stripe_subscription_id=$1 OR (id::text=$2 AND payment_provider='stripe') ORDER BY id LIMIT 1 FOR UPDATE`,
          [remoteId ?? '',invoice.metadata?.alchify_subscription_id ?? ''])).rows[0];
        if (sub) {
          if (asId(invoice.customer) !== sub.stripe_customer_id) throw new Error('La factura no pertenece al pagador.');
          if (invoice.billing_reason === 'subscription_cycle') await enrichRenewal(client,sub,invoice);
          await syncInvoice(client,sub,await stripe.invoices.retrieve(invoice.id));
          if (remoteId) await syncSubscription(client,sub,await stripe.subscriptions.retrieve(remoteId));
        }
      } else {
        // Financial incidents stay visible without changing technical capabilities.
        await recordAudit(client,null,event.type,object.id,null,{ stripe_event_id: event.id });
      }
      await client.query("UPDATE billing_stripe_events SET status='done',error=NULL,processed_at=now() WHERE id=$1",[event.id]);
    });
  } catch (error) {
    await query("UPDATE billing_stripe_events SET status='failed',error=$2 WHERE id=$1 AND status <> 'done'",[event.id,error instanceof Error ? error.message.slice(0,500) : 'Error de sincronización']);
    throw error;
  }
}

async function syncSubscription(client: PoolClient, sub: PaymentSubscription, remote: Stripe.Subscription) {
  if (asId(remote.customer) !== sub.stripe_customer_id) throw new Error('La suscripción Stripe no pertenece al pagador.');
  // The local cancellation request is authoritative, including delayed bridge delivery.
  if (sub.cancellation_effective_at && remote.status!=='canceled' && !remote.cancel_at_period_end && !remote.cancel_at) {
    const deadline=new Date(sub.cancellation_effective_at);
    remote=deadline<=new Date()
      ? await stripeClient().subscriptions.cancel(remote.id,{invoice_now:false,prorate:false})
      : await stripeClient().subscriptions.update(remote.id,{cancel_at:Math.floor(deadline.valueOf()/1000)});
  }
  const item = remote.items.data[0];
  let cutoff = remote.status === 'canceled' ? instant(remote.ended_at ?? remote.canceled_at!)
    : remote.cancel_at ? instant(remote.cancel_at) : remote.cancel_at_period_end ? instant(item.current_period_end) : sub.cancellation_effective_at;
  if (sub.cancellation_effective_at && (!cutoff || new Date(sub.cancellation_effective_at)<cutoff)) cutoff=new Date(sub.cancellation_effective_at);
  await client.query(`UPDATE billing_subscriptions SET payment_status=$2,period_start=$3,period_end=$4,
    stripe_tax_enabled=$5,cancellation_effective_at=$6,cancellation_requested_at=CASE WHEN $6::timestamptz IS NOT NULL THEN COALESCE(cancellation_requested_at,now()) ELSE cancellation_requested_at END,
    active=CASE WHEN $2 IN ('canceled','unpaid','incomplete_expired') THEN false ELSE active END,updated_at=now() WHERE id=$1`,
    [sub.id,remote.status,instant(item.current_period_start),instant(item.current_period_end),remote.automatic_tax.enabled,cutoff]);
  if (cutoff) await client.query(`UPDATE billing_subscription_restaurants SET cancellation_requested_at=COALESCE(cancellation_requested_at,now()),
    cancellation_effective_at=LEAST(COALESCE(cancellation_effective_at,$2),$2) WHERE subscription_id=$1 AND left_at IS NULL`,[sub.id,cutoff]);
  if (remote.status==='canceled' && cutoff && sub.period_start) await settleFinal(client,sub,new Date(cutoff));
}

async function syncInvoice(client: PoolClient, sub: PaymentSubscription, invoice: Stripe.Invoice) {
  await client.query(`INSERT INTO billing_invoices (stripe_invoice_id,subscription_id,status,currency,total_minor,paid_minor,hosted_url,pdf_url,created_at)
    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) ON CONFLICT(stripe_invoice_id) DO UPDATE SET
    status=EXCLUDED.status,total_minor=EXCLUDED.total_minor,paid_minor=EXCLUDED.paid_minor,hosted_url=EXCLUDED.hosted_url,pdf_url=EXCLUDED.pdf_url,updated_at=now()`,
    [invoice.id,sub.id,invoice.status ?? 'draft',invoice.currency.toUpperCase(),invoice.total,invoice.amount_paid,invoice.hosted_invoice_url,invoice.invoice_pdf,instant(invoice.created)]);
  // A final/variable-only invoice must never activate or extend a contract.
  if (invoice.status === 'paid' && ['subscription_create','subscription_cycle'].includes(invoice.billing_reason ?? '')) {
    const remote = await stripeClient().subscriptions.retrieve(sub.stripe_subscription_id!);
    if (!['active','past_due'].includes(remote.status)) return;
    const lines=invoice.lines?.has_more ? (await stripeClient().invoices.listLineItems(invoice.id,{limit:100})).data : invoice.lines?.data;
    const paidLine=lines?.find(line=>line.parent?.type==='subscription_item_details' && !line.parent.subscription_item_details?.proration);
    if (!paidLine) throw new Error('La factura pagada no contiene el periodo de la cuota fija.');
    const paidStart=instant(paidLine.period.start),paidEnd=instant(paidLine.period.end);
    await client.query(`UPDATE billing_subscriptions SET active=true,paid_through=GREATEST(paid_through,$2),
      starts_on=CASE WHEN paid_through IS NULL THEN ($3::timestamptz AT TIME ZONE 'UTC')::date ELSE starts_on END,updated_at=now() WHERE id=$1`,
      [sub.id,paidEnd,paidStart]);
    // Only the initial payment opens memberships. Later renewals never resurrect departed members.
    if (invoice.billing_reason === 'subscription_create') {
      const ids = sub.pending_restaurant_ids;
      await client.query('SELECT id FROM restaurantes WHERE id=ANY($1::text[]) ORDER BY id FOR UPDATE',[ids]);
      const existing = (await client.query<{subscription_id:number;restaurant_id:string;cancellation_effective_at:Date|null}>(`SELECT subscription_id,restaurant_id,cancellation_effective_at FROM billing_subscription_restaurants
        WHERE restaurant_id=ANY($1::text[]) AND left_at IS NULL FOR UPDATE`,[ids])).rows;
      for (const member of existing) {
        if (Number(member.subscription_id) === Number(sub.id)) continue;
        const old = (await client.query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE id=$1',[member.subscription_id])).rows[0];
        const cutoff=member.cancellation_effective_at??old.cancellation_effective_at;
        if (old.payment_provider === 'stripe' && (!cutoff || new Date(cutoff)>paidStart)) throw new Error('Un restaurante ya pertenece a otra contratación Stripe vigente.');
        await client.query(`UPDATE billing_subscription_restaurants SET left_at=LEAST(COALESCE(cancellation_effective_at,$2),$2)
          WHERE restaurant_id=$1 AND left_at IS NULL AND subscription_id<>$3`,[member.restaurant_id,paidStart,sub.id]);
      }
      for (const id of ids) await client.query(`INSERT INTO billing_subscription_restaurants (subscription_id,restaurant_id,joined_at)
        SELECT $1,$2,$3 WHERE NOT EXISTS (SELECT 1 FROM billing_subscription_restaurants WHERE subscription_id=$1 AND restaurant_id=$2 AND left_at IS NULL)`,
        [sub.id,id,paidStart]);
      await recordAudit(client,null,'subscription.payment_activated',sub.id,null,{ invoice_id: invoice.id, restaurant_ids: ids });
    }
  }
}

async function closeCycle(client: PoolClient, sub: PaymentSubscription, start: Date, end: Date) {
  if (end <= start) return null;
  const previous = (await client.query<{snapshot:ReturnType<typeof variableLines>;variable_amount_minor:number;stripe_invoice_id:string|null;status:string}>(
    'SELECT * FROM billing_cycles WHERE subscription_id=$1 AND period_start=$2 AND period_end=$3',[sub.id,start,end])).rows[0];
  if (previous) return previous;
  if (!sub.agreement_snapshot) throw new Error('La contratación no tiene snapshot comercial.');
  const usage = (await client.query<{meter_code:string;quantity:string}>(`SELECT meter_code,SUM(quantity)::text AS quantity FROM billing_usage_events
    WHERE subscription_id=$1 AND occurred_at >= $2 AND occurred_at < $3 AND source <> 'demo' GROUP BY meter_code`,[sub.id,start,end])).rows;
  const lines = variableLines(sub.agreement_snapshot,usage);
  const amount = lines.reduce((total,line)=>total+line.amount_minor,0);
  await client.query(`INSERT INTO billing_cycles (subscription_id,period_start,period_end,variable_amount_minor,snapshot)
    VALUES ($1,$2,$3,$4,$5::jsonb)`,[sub.id,start,end,amount,JSON.stringify(lines)]);
  await recordAudit(client,null,'subscription.cycle_closed',sub.id,null,{ start,end,lines });
  return { snapshot:lines,variable_amount_minor:amount,stripe_invoice_id:null,status:'closed' };
}

async function attachVariables(client: PoolClient, sub: PaymentSubscription, invoice: Stripe.Invoice, start: Date, end: Date) {
  const cycle = await closeCycle(client,sub,start,end);
  if (!cycle) return;
  if (cycle.stripe_invoice_id && cycle.stripe_invoice_id !== invoice.id) throw new Error('El periodo ya tiene una factura de variables.');
  const stripe = stripeClient();
  const key = operationKey(sub.id,start,end);
  const existing = await stripe.invoiceItems.list({invoice:invoice.id,limit:100});
  for (const line of cycle.snapshot.filter(line=>line.amount_minor>0)) {
    const lineKey = `${key}:${line.code}`;
    const billed=existing.data.find(item=>item.metadata?.alchify_line_key===lineKey);
    if (billed) {
      if (billed.amount!==line.amount_minor) throw new Error('El consumo cambió durante una operación incompleta. Revisa la factura antes de cobrarla.');
      continue;
    }
    if (invoice.status !== 'draft') throw new Error('La factura se emitió antes de completar los variables. Requiere una corrección revisada.');
    await stripe.invoiceItems.create({ customer:sub.stripe_customer_id!,invoice:invoice.id,amount:line.amount_minor,
      currency:sub.agreement_snapshot!.currency.toLowerCase(),tax_behavior:'exclusive',
      description:`Excesos ${line.name} · ${stamp(start)} — ${stamp(end)}`,period:{start:Math.floor(start.valueOf()/1000),end:Math.floor(end.valueOf()/1000)},
      metadata:{alchify_line_key:lineKey,alchify_subscription_id:String(sub.id)} },{idempotencyKey:lineKey});
  }
  await client.query(`UPDATE billing_cycles SET stripe_invoice_id=$4,status='invoiced' WHERE subscription_id=$1 AND period_start=$2 AND period_end=$3`,[sub.id,start,end,invoice.id]);
}

async function enrichRenewal(client: PoolClient, sub: PaymentSubscription, invoice: Stripe.Invoice) {
  const stripe = stripeClient();
  const start = instant(invoice.period_start), end = instant(invoice.period_end);
  // Stripe's invoice period describes the cycle that just ended, not the new fixed-fee line.
  if (end <= start) return;
  if (invoice.status === 'draft') await stripe.invoices.update(invoice.id,{auto_advance:false});
  if(sub.cancellation_effective_at && new Date(sub.cancellation_effective_at)<=end) throw new Error('Hay una renovación posterior a la baja. La factura requiere revisión antes de cobrar otra cuota fija.');
  await attachVariables(client,sub,invoice,start,end);
  if (invoice.status === 'draft') await stripe.invoices.finalizeInvoice(invoice.id,{auto_advance:true},{idempotencyKey:`finalize:${invoice.id}`});
}

async function settleFinal(client: PoolClient, sub: PaymentSubscription, end: Date) {
  if (!sub.period_start || end <= new Date(sub.period_start)) return;
  const start = new Date(sub.period_start);
  const cycle = await closeCycle(client,sub,start,end);
  if (!cycle || Number(cycle.variable_amount_minor) === 0) return;
  const stripe = stripeClient(), key = operationKey(sub.id,start,end);
  let invoice: Stripe.Invoice | undefined;
  if (cycle.stripe_invoice_id) invoice = await stripe.invoices.retrieve(cycle.stripe_invoice_id);
  else {
    // Metadata also deduplicates recovery beyond Stripe's idempotency-key retention window.
    for await (const candidate of stripe.invoices.list({customer:sub.stripe_customer_id!,limit:100})) {
      if (candidate.metadata?.alchify_final_cycle===key) { invoice=candidate; break; }
    }
    const remote=await stripe.subscriptions.retrieve(sub.stripe_subscription_id!);
    invoice ??= await stripe.invoices.create({customer:sub.stripe_customer_id!,currency:sub.agreement_snapshot!.currency.toLowerCase(),
      default_payment_method:asId(remote.default_payment_method),default_source:asId(remote.default_source),
      collection_method:'charge_automatically',auto_advance:false,pending_invoice_items_behavior:'exclude',automatic_tax:{enabled:sub.stripe_tax_enabled},
      metadata:{alchify_subscription_id:String(sub.id),alchify_final_cycle:key},description:'Liquidación final de excesos, sin cuota fija'},
      {idempotencyKey:`final-invoice:${key}`});
  }
  await attachVariables(client,sub,invoice,start,end);
  if (invoice.status === 'draft') invoice=await stripe.invoices.finalizeInvoice(invoice.id,{auto_advance:true},{idempotencyKey:`finalize:${invoice.id}`});
  await syncInvoice(client,sub,invoice);
}

export async function reconcileSubscription(id: number) {
  const sub=(await query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE id=$1',[id]))[0];
  if (!sub?.stripe_subscription_id && !sub?.checkout_session_id) throw new Error('La contratación todavía no tiene enlace Stripe.');
  const objectId=sub.stripe_subscription_id ?? sub.checkout_session_id!;
  // Same code path as webhooks, fresh provider objects and an independent event identifier.
  await processStripeEvent({id:`reconcile_${randomUUID()}`,type:sub.stripe_subscription_id?'customer.subscription.updated':'checkout.session.completed',
    livemode:Boolean(process.env.STRIPE_SECRET_KEY?.includes('_live_')),data:{object:{id:objectId}}} as Stripe.Event);
  const mapped=(await query<PaymentSubscription>('SELECT * FROM billing_subscriptions WHERE id=$1',[id]))[0];
  if (mapped.stripe_subscription_id) for await (const invoice of stripeClient().invoices.list({subscription:mapped.stripe_subscription_id,limit:100})) {
    await processStripeEvent({id:`reconcile_${randomUUID()}`,type:'invoice.created',livemode:invoice.livemode,data:{object:{id:invoice.id}}} as Stripe.Event);
  }
}

export async function paymentDashboard() {
  const [subscriptions,invoices,operations,events,members]=await Promise.all([
    query<PaymentSubscription>('SELECT * FROM billing_subscriptions ORDER BY id DESC'),
    query<{stripe_invoice_id:string;subscription_id:number;status:string;currency:string;total_minor:number;paid_minor:number;hosted_url:string|null;pdf_url:string|null;created_at:Date}>('SELECT * FROM billing_invoices ORDER BY created_at DESC LIMIT 200'),
    query<Operation & {error:string|null}>("SELECT * FROM billing_payment_operations WHERE status <> 'done' ORDER BY created_at"),
    query<{id:string;event_type:string;error:string|null}>("SELECT * FROM billing_stripe_events WHERE status <> 'done' ORDER BY created_at"),
    query<{subscription_id:number;restaurant_id:string;name:string;cancellation_effective_at:Date|null}>(`SELECT m.subscription_id,m.restaurant_id,r.name,m.cancellation_effective_at
      FROM billing_subscription_restaurants m JOIN restaurantes r ON r.id=m.restaurant_id WHERE m.left_at IS NULL ORDER BY r.name`),
  ]);
  return {subscriptions:subscriptions.map(sub=>({...sub,id:Number(sub.id),updated_at:stamp(sub.updated_at),
    members:members.filter(member=>Number(member.subscription_id)===Number(sub.id)).map(member=>({...member,cancellation_effective_at:member.cancellation_effective_at?stamp(member.cancellation_effective_at):null})),
    period_start:sub.period_start?stamp(sub.period_start):null,period_end:sub.period_end?stamp(sub.period_end):null,
    checkout_expires_at:sub.checkout_expires_at?stamp(sub.checkout_expires_at):null,
    cancellation_effective_at:sub.cancellation_effective_at?stamp(sub.cancellation_effective_at):null})),
    invoices:invoices.map(invoice=>({...invoice,subscription_id:Number(invoice.subscription_id),total_minor:Number(invoice.total_minor),paid_minor:Number(invoice.paid_minor),created_at:stamp(invoice.created_at)})),operations,events};
}
