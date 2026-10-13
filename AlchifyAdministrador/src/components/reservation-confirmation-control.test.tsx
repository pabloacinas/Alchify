// @vitest-environment jsdom
import { beforeEach, afterEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { ReservationConfirmationControl } from './reservation-confirmation-control';
const actions = vi.hoisted(() => ({ getReservationConfirmation: vi.fn(), saveReservationConfirmation: vi.fn() }));
vi.mock('@/server/reservation-confirmation', () => actions);
beforeEach(() => {
  actions.getReservationConfirmation.mockResolvedValue({ required: false, enabled: true });
  actions.saveReservationConfirmation.mockReset();
  HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
  HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); };
});
afterEach(cleanup);
it('does not save when cancelled and saves only after showing the impact', async () => {
  actions.saveReservationConfirmation.mockResolvedValue({ required: true, enabled: true });
  render(<ReservationConfirmationControl restaurantId="test" />);
  await waitFor(() => expect(screen.getByRole('button', { name: 'Activar solicitudes' }).hasAttribute('disabled')).toBe(false));
  fireEvent.click(screen.getByRole('button', { name: 'Activar solicitudes' }));
  expect(screen.getByRole('dialog').textContent).toContain('Las mesas se asignarán al aceptar');
  fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
  expect(actions.saveReservationConfirmation).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Activar solicitudes' }));
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar cambio' }));
  await waitFor(() => expect(actions.saveReservationConfirmation).toHaveBeenCalledWith('test', true, false));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Desactivar solicitudes' })).toBeTruthy());
});
it('disables the control for integrated restaurants', async () => {
  actions.getReservationConfirmation.mockResolvedValue({ required: false, enabled: false });
  render(<ReservationConfirmationControl restaurantId="test" />);
  await screen.findByText(/proveedor externo gestiona/);
  expect(screen.getByRole('button', { name: 'Activar solicitudes' }).hasAttribute('disabled')).toBe(true);
});
