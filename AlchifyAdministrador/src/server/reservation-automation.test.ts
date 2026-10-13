import { beforeEach, expect, it, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ auth: vi.fn(), session: vi.fn(), cloud: vi.fn(), query: vi.fn() }));
vi.mock('./auth', () => ({ auditContext: mocks.auth, requireSession: mocks.session }));
vi.mock('./cloud-run', () => ({ resolveRestaurantCloudRun: mocks.cloud }));
vi.mock('./db', () => ({ transaction: async (operation: (client: { query: typeof mocks.query }) => unknown) => operation({ query: mocks.query }) }));
import { getReservationAutomation, saveReservationAutomation } from './reservation-automation';
const initial = { max_people: 19, notice_enabled: false, notice_minutes: 0 };
beforeEach(() => {
  vi.resetAllMocks(); mocks.auth.mockResolvedValue({ session: { id: 1, username: 'admin' }, metadata: {} });
  mocks.cloud.mockResolvedValue({ env: [] }); mocks.query.mockResolvedValue({ rows: [{}] });
});
it('inherits the legacy threshold and reads the restaurant override', async () => {
  expect(await getReservationAutomation('test')).toEqual(initial);
  mocks.query.mockResolvedValue({ rows: [{ assistant_max_people: 20, booking_notice_enabled: false, booking_notice_minutes: 90 }] });
  expect(await getReservationAutomation('test')).toEqual({ max_people: 20, notice_enabled: false, notice_minutes: 90 });
});
it('locks and audits shared settings', async () => {
  const values = { max_people: 20, notice_enabled: true, notice_minutes: 90 };
  expect(await saveReservationAutomation('test', values, initial)).toEqual({ values });
  expect(mocks.query.mock.calls[0][0]).toContain('FOR UPDATE');
  expect(mocks.query.mock.calls[1][1]).toEqual([20, true, 90, 'test']);
  expect(mocks.query.mock.calls[2][1]).toEqual([1, 'admin', 'test', JSON.stringify(initial), JSON.stringify(values), '{}']);
});
it('rejects invalid, stale and unauthorized updates', async () => {
  expect(await saveReservationAutomation('test', { ...initial, notice_enabled: true }, initial)).toHaveProperty('error');
  expect(mocks.query).not.toHaveBeenCalled();
  expect(await saveReservationAutomation('test', initial, { ...initial, max_people: 10 })).toHaveProperty('error');
  expect(mocks.query).toHaveBeenCalledTimes(1);
  mocks.query.mockClear(); mocks.auth.mockRejectedValue(new Error('Unauthorized'));
  expect(await saveReservationAutomation('test', initial, initial)).toEqual({ error: 'Unauthorized' });
  expect(mocks.query).not.toHaveBeenCalled();
});
