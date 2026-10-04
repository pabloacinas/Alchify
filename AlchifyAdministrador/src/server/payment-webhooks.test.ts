import {createHmac} from 'node:crypto';
import {beforeEach,afterEach,it,expect,vi} from 'vitest';
const mocks=vi.hoisted(()=>({operation:vi.fn(),event:vi.fn(),construct:vi.fn()}));
vi.mock('server-only',()=>({}));
vi.mock('./payments',()=>({processPaymentOperation:mocks.operation,processStripeEvent:mocks.event}));
vi.mock('./stripe',async original=>({...await original<typeof import('./stripe')>(),stripeClient:()=>({webhooks:{constructEvent:mocks.construct}})}));
import {POST as bridge} from '../app/api/stripe/operations/route';
import {POST as webhook} from '../app/api/stripe/webhook/route';
beforeEach(()=>{vi.resetAllMocks();vi.stubEnv('STRIPE_SECRET_KEY','sk_test_mock');vi.stubEnv('STRIPE_WEBHOOK_SECRET','whsec_test');vi.stubEnv('BILLING_BRIDGE_SECRET','test-secret');});
afterEach(()=>vi.unstubAllEnvs());
it('does not process Stripe bodies with invalid signatures',async()=>{
  mocks.construct.mockImplementation(()=>{throw new Error('signature mismatch');});
  expect((await webhook(new Request('https://admin.example/api/stripe/webhook',{method:'POST',body:'{"tampered":true}'}))).status).toBe(400);
  expect(mocks.event).not.toHaveBeenCalled();
});
it('returns a retriable status after a verified event fails',async()=>{
  mocks.construct.mockReturnValue({id:'evt_test'});mocks.event.mockRejectedValue(new Error('SQL unavailable'));
  const body='{"id":"evt_test"}';
  expect((await webhook(new Request('https://admin.example/api/stripe/webhook',{method:'POST',headers:{'stripe-signature':'signed'},body}))).status).toBe(503);
  expect(mocks.construct).toHaveBeenCalledWith(body,'signed','whsec_test');
});
it('only delivers a pre-existing operation identifier through the signed bridge',async()=>{
  const url='https://admin.example/api/stripe/operations';
  expect((await bridge(new Request(url,{method:'POST',body:'{}'}))).status).toBe(401);
  expect(mocks.operation).not.toHaveBeenCalled();
  const id='00000000-0000-4000-8000-000000000001',body=JSON.stringify({operation_id:id}),timestamp=String(Math.floor(Date.now()/1000));
  const headers={'x-billing-timestamp':timestamp,'x-billing-signature':createHmac('sha256','test-secret').update(timestamp+'.'+body).digest('hex')};
  expect((await bridge(new Request(url,{method:'POST',headers,body}))).status).toBe(200);
  expect(mocks.operation).toHaveBeenCalledWith(id);
  expect((await bridge(new Request(url,{method:'POST',headers,body:body+' '}))).status).toBe(401);
  expect(mocks.operation).toHaveBeenCalledTimes(1);
});
