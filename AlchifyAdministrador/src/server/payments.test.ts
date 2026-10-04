import { readFile } from 'node:fs/promises';
import { createHmac } from 'node:crypto';
import { PGlite } from '@electric-sql/pglite';
import { beforeEach,afterEach,it,expect,vi } from 'vitest';
import type Stripe from 'stripe';
import { fixedMinor,variableLines,type Agreement } from './payment-contract';

const mocks=vi.hoisted(()=>({transaction:vi.fn(),query:vi.fn(),stripe:vi.fn()}));
vi.mock('server-only',()=>({}));
vi.mock('./db',()=>({transaction:mocks.transaction,query:mocks.query}));
vi.mock('./stripe',async importOriginal=>({...await importOriginal<typeof import('./stripe')>(),stripeClient:mocks.stripe}));
import { processStripeEvent,enqueuePaymentOperation,processPaymentOperation } from './payments';
import { verifyBridge } from './stripe';
import {getConsumptionPreviews} from './data';

const agreement:Agreement={name:'Acuerdo de prueba',description:null,currency:'EUR',interval_months:1,components:[
  {code:'voice',name:'Voz',description:null,fixed_fee:'100.00',meter_code:'voice_minutes',included_units:'100.00',unit_label:'minutos',overage_unit_price:'0.1000',enabled:true,is_addon:false,sort_order:0},
]};
const start=Math.floor(Date.UTC(2026,8,1)/1000),end=Math.floor(Date.UTC(2026,9,1)/1000),next=Math.floor(Date.UTC(2026,10,1)/1000);
let db:PGlite;
let remote:Record<string,unknown>,invoice:Record<string,unknown>,items:Array<Record<string,unknown>>;
let stripe:{subscriptions:{retrieve:ReturnType<typeof vi.fn>;update:ReturnType<typeof vi.fn>;cancel:ReturnType<typeof vi.fn>};invoices:{retrieve:ReturnType<typeof vi.fn>;update:ReturnType<typeof vi.fn>;finalizeInvoice:ReturnType<typeof vi.fn>;create:ReturnType<typeof vi.fn>;list:ReturnType<typeof vi.fn>};invoiceItems:{list:ReturnType<typeof vi.fn>;create:ReturnType<typeof vi.fn>}};
function event(type:string,id:string,eventId='evt_test'):Stripe.Event {return {id:eventId,type,livemode:false,data:{object:{id}}} as Stripe.Event;}
beforeEach(async()=>{
  vi.resetAllMocks();vi.stubEnv('STRIPE_SECRET_KEY','sk_test_mock');
  db=await PGlite.create();await db.exec(await readFile(new URL('./fixtures/payments-test.sql',import.meta.url),'utf8'));
  mocks.query.mockImplementation(async(sql,params)=>(await db.query(sql,params)).rows);
  mocks.transaction.mockImplementation(work=>db.transaction(client=>work(client)));
  await db.query("INSERT INTO restaurantes VALUES ('alchi-burger','Alchi','Europe/Madrid'),('other','Otra sede','UTC')");
  await db.query("INSERT INTO billing_plans VALUES ('plan','Catálogo',NULL,'EUR',true,now())");
  await db.query(`INSERT INTO billing_subscriptions(id,plan_id,starts_on,billing_interval_months,active,payment_provider,payer_email,agreement_snapshot,pending_restaurant_ids,
    stripe_customer_id,stripe_subscription_id,payment_status,period_start,period_end) VALUES (1,'plan','2026-09-01',1,true,'stripe','client@example.test',$1::jsonb,'["alchi-burger"]','cus_test','sub_test','active',$2,$3)`,
    [JSON.stringify(agreement),new Date(start*1000),new Date(end*1000)]);
  await db.query('INSERT INTO billing_subscription_restaurants(subscription_id,restaurant_id,joined_at) VALUES (1,$1,$2)',['alchi-burger',new Date(start*1000)]);
  await db.query(`INSERT INTO billing_usage_events(subscription_id,restaurant_id,meter_code,quantity,occurred_at,source) VALUES (1,'alchi-burger','voice_minutes',250,$1,'twilio-voice'),(1,'alchi-burger','voice_minutes',9000,$1,'demo')`,[new Date((start+60)*1000)]);
  remote={id:'sub_test',customer:'cus_test',default_payment_method:'pm_test',status:'active',cancel_at_period_end:false,automatic_tax:{enabled:false},items:{data:[{current_period_start:end,current_period_end:next}]},latest_invoice:'in_renew'};
  invoice={id:'in_renew',customer:'cus_test',status:'draft',billing_reason:'subscription_cycle',parent:{subscription_details:{subscription:'sub_test'}},period_start:start,period_end:end,lines:{data:[{parent:{type:'subscription_item_details',subscription_item_details:{proration:false}},period:{start:end,end:next}}],has_more:false},currency:'eur',total:10000,amount_paid:0,created:end,metadata:{},livemode:false};items=[];
  stripe={subscriptions:{retrieve:vi.fn(async()=>remote),update:vi.fn(async()=>remote),cancel:vi.fn(async()=>({...remote,status:'canceled'}))},
    invoices:{retrieve:vi.fn(async()=>invoice),update:vi.fn(async()=>invoice),finalizeInvoice:vi.fn(async()=>{invoice.status='open';return invoice;}),create:vi.fn(async()=>({...invoice,id:'in_final',billing_reason:'manual'})),list:vi.fn(()=>({async *[Symbol.asyncIterator](){}}))},
    invoiceItems:{list:vi.fn(async()=>({data:items})),create:vi.fn(async params=>{const item={id:'ii_'+items.length,...params};items.push(item);invoice.total=Number(invoice.total)+params.amount;return item;})}};
  mocks.stripe.mockReturnValue(stripe);
},20_000);
afterEach(async()=>{await db.close();vi.unstubAllEnvs();});

it('charges 100 fixed plus 15 previous-cycle excess, excluding demo events, exactly once',async()=>{
  await processStripeEvent(event('invoice.created','in_renew'));
  expect(stripe.invoiceItems.create).toHaveBeenCalledTimes(1);expect(items[0].amount).toBe(1500);expect(invoice.total).toBe(11500);
  expect(stripe.invoices.update).toHaveBeenCalledWith('in_renew',{auto_advance:false});
  expect(stripe.invoices.finalizeInvoice).toHaveBeenCalledTimes(1);
  await processStripeEvent(event('invoice.created','in_renew'));
  await processStripeEvent(event('invoice.finalized','in_renew','evt_another'));
  expect(stripe.invoiceItems.create).toHaveBeenCalledTimes(1);
  expect((await db.query('SELECT * FROM billing_cycles')).rows).toHaveLength(1);
  expect((await db.query('SELECT * FROM billing_invoices')).rows).toHaveLength(1);
});
it('shows the frozen contract and exact UTC cycle in the administrative consumption query',async()=>{
  const previews=await getConsumptionPreviews();
  expect(previews).toHaveLength(1);
  expect(previews[0]).toMatchObject({plan_name:'Acuerdo de prueba',cycle_start:'2026-09-01T00:00:00.000Z',cycle_end:'2026-10-01T00:00:00.000Z',estimate:{fixedAmount:100,variableAmount:15}});
});
it('does not bill previous usage on the initial fixed-fee invoice',async()=>{
  invoice.billing_reason='subscription_create';invoice.status='paid';
  await processStripeEvent(event('invoice.paid','in_renew'));
  expect(stripe.invoiceItems.create).not.toHaveBeenCalled();
  expect((await db.query<Record<string,unknown>>('SELECT paid_through FROM billing_subscriptions')).rows[0].paid_through).toBeTruthy();
});
it('a paid renewal never resurrects a restaurant that left the pool',async()=>{
  await db.query('UPDATE billing_subscription_restaurants SET cancellation_effective_at=$1',[new Date(end*1000)]);
  invoice.status='paid';items=[{amount:1500,metadata:{alchify_line_key:'alchify:1:2026-09-01T00:00:00.000Z:2026-10-01T00:00:00.000Z:voice_minutes'}}];
  await processStripeEvent(event('invoice.paid','in_renew'));
  expect((await db.query<Record<string,unknown>>('SELECT cancellation_effective_at FROM billing_subscription_restaurants')).rows[0].cancellation_effective_at).toBeTruthy();
});
it('keeps invoice in draft and records an actionable failure if adding variables fails',async()=>{
  stripe.invoiceItems.create.mockRejectedValueOnce(new Error('Stripe unavailable'));
  await expect(processStripeEvent(event('invoice.created','in_renew'))).rejects.toThrow('Stripe unavailable');
  expect(stripe.invoices.finalizeInvoice).not.toHaveBeenCalled();
  expect((await db.query<Record<string,unknown>>('SELECT status FROM billing_stripe_events')).rows[0].status).toBe('failed');
  await processStripeEvent(event('invoice.created','in_renew'));
  expect(items).toHaveLength(1);
});
it('pauses an unexpected renewal created after the requested cancellation deadline',async()=>{
  await db.query('UPDATE billing_subscriptions SET cancellation_effective_at=$1',[new Date(end*1000)]);
  await expect(processStripeEvent(event('invoice.created','in_renew'))).rejects.toThrow('renovación posterior a la baja');
  expect(stripe.invoices.update).toHaveBeenCalledWith('in_renew',{auto_advance:false});
  expect(stripe.invoices.finalizeInvoice).not.toHaveBeenCalled();expect(stripe.invoiceItems.create).not.toHaveBeenCalled();
});
it('rejects finalization if a billed line changed during recovery',async()=>{
  items=[{amount:1000,metadata:{alchify_line_key:'alchify:1:2026-09-01T00:00:00.000Z:2026-10-01T00:00:00.000Z:voice_minutes'}}];
  await expect(processStripeEvent(event('invoice.created','in_renew'))).rejects.toThrow('consumo cambió');
  expect(stripe.invoices.finalizeInvoice).not.toHaveBeenCalled();
});
it('keeps the closed snapshot stable when late usage arrives after a provider failure',async()=>{
  stripe.invoiceItems.create.mockRejectedValueOnce(new Error('offline'));
  await expect(processStripeEvent(event('invoice.created','in_renew'))).rejects.toThrow('offline');
  await db.query("UPDATE billing_usage_events SET quantity=300 WHERE source='twilio-voice'");
  await processStripeEvent(event('invoice.created','in_renew'));
  expect(items[0].amount).toBe(1500);
});
it('an old paid invoice cannot extend entitlement to a newer unpaid period',async()=>{
  invoice.status='paid';invoice.billing_reason='subscription_create';
  invoice.lines={data:[{parent:{type:'subscription_item_details',subscription_item_details:{proration:false}},period:{start,end}}],has_more:false};
  await processStripeEvent(event('invoice.paid','in_renew'));
  const saved=(await db.query<{paid_through:Date}>('SELECT paid_through FROM billing_subscriptions')).rows[0];
  expect(saved.paid_through.toISOString()).toBe(new Date(end*1000).toISOString());
});
it('settles final excess using the saved card and without another fixed fee',async()=>{
  remote.status='canceled';remote.ended_at=end;
  stripe.invoices.create.mockImplementation(async params=>{invoice={...invoice,id:'in_final',status:'draft',billing_reason:'manual',total:0,...params};return invoice;});
  await processStripeEvent(event('customer.subscription.deleted','sub_test'));
  expect(stripe.invoices.create).toHaveBeenCalledWith(expect.objectContaining({default_payment_method:'pm_test',automatic_tax:{enabled:false}}),expect.anything());
  expect(invoice.total).toBe(1500);
  await processStripeEvent(event('customer.subscription.deleted','sub_test','evt_repeat'));
  expect(stripe.invoices.create).toHaveBeenCalledTimes(1);
});
it('queues cancellations durably, retries after provider failure, and never duplicates a successful operation',async()=>{
  const id=await enqueuePaymentOperation(1,'cancel',{mode:'period_end'},{id:1,username:'admin'});
  stripe.subscriptions.update.mockRejectedValueOnce(new Error('offline'));
  await expect(processPaymentOperation(id)).rejects.toThrow('offline');
  expect((await db.query<Record<string,unknown>>('SELECT status FROM billing_payment_operations')).rows[0].status).toBe('failed');
  await processPaymentOperation(id);await processPaymentOperation(id);
  expect(stripe.subscriptions.update).toHaveBeenCalledTimes(2);
  expect((await db.query<Record<string,unknown>>('SELECT cancellation_effective_at FROM billing_subscriptions')).rows[0].cancellation_effective_at).toBeTruthy();
  expect((await db.query('SELECT * FROM admin_audit_log')).rows.length).toBeGreaterThan(0);
});
it('keeps automatic tax disabled until explicitly activated',async()=>{
  const id=await enqueuePaymentOperation(1,'tax',{enabled:true},{id:1,username:'admin'});
  await processPaymentOperation(id);
  expect(stripe.subscriptions.update).toHaveBeenCalledWith('sub_test',{automatic_tax:{enabled:true}},expect.anything());
  expect((await db.query<Record<string,unknown>>('SELECT stripe_tax_enabled FROM billing_subscriptions')).rows[0].stripe_tax_enabled).toBe(true);
});
it('creates a manually shared Checkout with tax off and activates only after confirmed payment',async()=>{
  await db.query("UPDATE billing_subscriptions SET stripe_subscription_id=NULL,active=false,payment_status='pending_payment'");
  const checkout={id:'cs_test',status:'open',customer:'cus_test',subscription:'sub_test',url:'https://checkout.stripe.com/test',expires_at:next,metadata:{}};
  const create=vi.fn(async()=>checkout);
  Object.assign(stripe,{checkout:{sessions:{create,retrieve:vi.fn(async()=>checkout),list:vi.fn(()=>({async *[Symbol.asyncIterator](){}})),expire:vi.fn()}}});
  vi.stubEnv('BILLING_PUBLIC_URL','https://admin.example.test');
  const id=await enqueuePaymentOperation(1,'checkout',{regenerate:false},{id:1,username:'admin'});
  await processPaymentOperation(id);
  expect(create).toHaveBeenCalledWith(expect.objectContaining({mode:'subscription',automatic_tax:{enabled:false},line_items:[expect.objectContaining({price_data:expect.objectContaining({unit_amount:10000})})]}),expect.anything());
  expect((await db.query<{active:boolean}>('SELECT active FROM billing_subscriptions')).rows[0].active).toBe(false);
  checkout.status='complete';invoice.billing_reason='subscription_create';invoice.status='paid';
  await processStripeEvent(event('checkout.session.completed','cs_test'));
  expect((await db.query<{active:boolean}>('SELECT active FROM billing_subscriptions')).rows[0].active).toBe(true);
  expect((await db.query('SELECT * FROM billing_subscription_restaurants')).rows).toHaveLength(1);
});
it('rejects events from the live environment in test mode',async()=>{
  await expect(processStripeEvent({...event('invoice.paid','in_renew'),livemode:true})).rejects.toThrow('otro entorno');
});
it('computes decimal excesses and shared inclusions without floating point drift',()=>{
  expect(fixedMinor(agreement)).toBe(10000);
  expect(variableLines(agreement,[{meter_code:'voice_minutes',quantity:'100.05'}])[0].amount_minor).toBe(1);
  const pool={...agreement,components:[agreement.components[0],{...agreement.components[0],code:'addon',fixed_fee:'0.00'}]};
  expect(variableLines(pool,[{meter_code:'voice_minutes',quantity:'250.00'}])[0].amount_minor).toBe(500);
  expect(()=>variableLines({...pool,components:[pool.components[0],{...pool.components[1],overage_unit_price:'0.2000'}]},[])).toThrow('mismo precio');
});
it('checks signed internal requests, freshness and modified bodies',()=>{
  vi.stubEnv('BILLING_BRIDGE_SECRET','test-secret');
  const body='{"operation_id":"test"}',timestamp='1000';
  const signature=createHmac('sha256','test-secret').update(timestamp+'.'+body).digest('hex');
  expect(verifyBridge(body,timestamp,signature,1000*1000)).toBe(true);
  expect(verifyBridge(body+' ',timestamp,signature,1000*1000)).toBe(false);
  expect(verifyBridge(body,timestamp,signature,1400*1000)).toBe(false);
});
