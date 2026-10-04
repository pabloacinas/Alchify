import {beforeEach,it,expect,vi} from 'vitest';
const mocks=vi.hoisted(()=>({auth:vi.fn(),enqueue:vi.fn(),operation:vi.fn(),reconcile:vi.fn(),event:vi.fn(),stripe:vi.fn()}));
vi.mock('server-only',()=>({}));
vi.mock('next/cache',()=>({revalidatePath:vi.fn()}));
vi.mock('./auth',()=>({auditContext:mocks.auth}));
vi.mock('./payments',()=>({enqueuePaymentOperation:mocks.enqueue,processPaymentOperation:mocks.operation,reconcileSubscription:mocks.reconcile,processStripeEvent:mocks.event}));
vi.mock('./stripe',()=>({stripeClient:mocks.stripe}));
import {checkoutAction,cancelSubscriptionAction,stripeTaxAction,retryPaymentAction,reconcilePaymentAction,retryStripeEventAction} from './payment-actions';
beforeEach(()=>vi.resetAllMocks());
it('requires an administrator session for every financial action',async()=>{
  mocks.auth.mockRejectedValue(new Error('login required'));
  for(const request of [()=>checkoutAction(1),()=>cancelSubscriptionAction(1,'immediate'),()=>stripeTaxAction(1,true),()=>retryPaymentAction('00000000-0000-4000-8000-000000000001'),()=>reconcilePaymentAction(1),()=>retryStripeEventAction('evt_test')]) {
    await expect(request()).rejects.toThrow('login required');
  }
  expect(mocks.enqueue).not.toHaveBeenCalled();expect(mocks.operation).not.toHaveBeenCalled();
  expect(mocks.reconcile).not.toHaveBeenCalled();expect(mocks.event).not.toHaveBeenCalled();expect(mocks.stripe).not.toHaveBeenCalled();
});
it('rejects malformed subscription identifiers before SQL or Stripe',async()=>{
  mocks.auth.mockResolvedValue({session:{id:1,username:'admin'}});
  expect(await checkoutAction(-1)).toMatchObject({error:expect.any(String)});
  expect(await stripeTaxAction(Number.NaN,true)).toMatchObject({error:expect.any(String)});
  expect(mocks.enqueue).not.toHaveBeenCalled();expect(mocks.operation).not.toHaveBeenCalled();
});
