// @vitest-environment jsdom
import {fireEvent,render,screen,waitFor,cleanup} from '@testing-library/react';
import {afterEach,beforeEach,it,expect,vi} from 'vitest';
const mocks=vi.hoisted(()=>({cancel:vi.fn(),refresh:vi.fn()}));
vi.mock('next/navigation',()=>({useRouter:()=>({refresh:mocks.refresh})}));
vi.mock('@/server/payment-actions',()=>({checkoutAction:vi.fn(),cancelSubscriptionAction:mocks.cancel,stripeTaxAction:vi.fn(),retryPaymentAction:vi.fn(),reconcilePaymentAction:vi.fn(),retryStripeEventAction:vi.fn()}));
import {CancellationButtons} from './payment-controls';
beforeEach(()=>{vi.resetAllMocks();mocks.cancel.mockResolvedValue({ok:true});});
afterEach(()=>{cleanup();vi.restoreAllMocks();});
it('allows dismissing cancellation without sending a financial action',()=>{
  const confirm=vi.spyOn(window,'confirm').mockReturnValue(false);
  render(<CancellationButtons id={7}/>);
  fireEvent.click(screen.getByText('Cancelar inmediatamente'));
  expect(confirm).toHaveBeenCalledWith(expect.stringContaining('sin devolución automática'));
  expect(mocks.cancel).not.toHaveBeenCalled();
});
it('makes the whole-pool scope explicit before scheduling the cancellation',async()=>{
  const confirm=vi.spyOn(window,'confirm').mockReturnValue(true);
  render(<CancellationButtons id={7}/>);
  fireEvent.click(screen.getByText('Cancelar al vencimiento'));
  expect(confirm).toHaveBeenCalledWith(expect.stringContaining('todos sus restaurantes'));
  await waitFor(()=>expect(mocks.cancel).toHaveBeenCalledWith(7,'period_end'));
  await waitFor(()=>expect(mocks.refresh).toHaveBeenCalled());
});
