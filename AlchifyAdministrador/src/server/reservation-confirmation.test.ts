import { beforeEach, expect, it, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ auth: vi.fn(), session: vi.fn(), cloud: vi.fn(), query: vi.fn() }));
vi.mock('./auth', () => ({ auditContext: mocks.auth, requireSession: mocks.session }));
vi.mock('./cloud-run', () => ({ resolveRestaurantCloudRun: mocks.cloud }));
vi.mock('./db', () => ({ transaction: async (operation: (client: { query: typeof mocks.query }) => unknown) => operation({ query: mocks.query }) }));
import { getReservationConfirmation, saveReservationConfirmation } from './reservation-confirmation';
beforeEach(() => {
  vi.resetAllMocks();
  mocks.auth.mockResolvedValue({ session: { id: 1, username: 'admin' }, metadata: {} });
  mocks.cloud.mockResolvedValue({ env: [{ name: 'ALCHIFY_MODE', value: 'complete' }, { name: 'RESERVATIONS_REQUIRE_CONFIRMATION', value: 'true' }] });
  mocks.query.mockResolvedValue({ rows: [{ reservations_require_confirmation: null }] });
});
it('inherits the service policy and uses the saved restaurant override', async () => {
  expect(await getReservationConfirmation('test')).toEqual({ required: true, enabled: true });
  mocks.query.mockResolvedValue({ rows: [{ reservations_require_confirmation: false }] });
  expect(await getReservationConfirmation('test')).toEqual({ required: false, enabled: true });
  expect(mocks.query).toHaveBeenCalledWith(expect.stringContaining('WHERE id = $1'), ['test']);
});
it('updates a locked restaurant and records before and after in its audit', async () => {
  expect(await saveReservationConfirmation('test', false, true)).toEqual({ required: false, enabled: true });
  expect(mocks.query.mock.calls[0][0]).toContain('FOR UPDATE');
  expect(mocks.query.mock.calls[1][1]).toEqual([false, 'test']);
  expect(mocks.query.mock.calls[2][1]).toEqual([1, 'admin', 'test', '{"required":true}', '{"required":false}', '{}']);
});
it('rejects stale updates, invalid values, integrated restaurants and unauthenticated changes', async () => {
  expect(await saveReservationConfirmation('test', false, false)).toHaveProperty('error');
  expect(mocks.query).toHaveBeenCalledTimes(1);
  mocks.query.mockClear();
  expect(await saveReservationConfirmation('test', 'true' as unknown as boolean, true)).toHaveProperty('error');
  expect(mocks.query).not.toHaveBeenCalled();
  mocks.cloud.mockResolvedValue({ env: [{ name: 'ALCHIFY_MODE', value: 'integrated' }] });
  expect(await saveReservationConfirmation('test', false, true)).toHaveProperty('error');
  expect(mocks.query).not.toHaveBeenCalled();
  mocks.auth.mockRejectedValue(new Error('Unauthorized'));
  expect(await saveReservationConfirmation('test', false, true)).toEqual({ error: 'Unauthorized' });
  expect(mocks.query).not.toHaveBeenCalled();
});
