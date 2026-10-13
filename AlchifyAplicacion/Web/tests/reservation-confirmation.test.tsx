// @vitest-environment jsdom
import React from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ get: vi.fn(), save: vi.fn(), mode: 'complete' }));
vi.mock('../src/auth/auth-context', () => ({ useAuth: () => ({ user: { service_mode: mocks.mode } }) }));
vi.mock('../src/lib/api', () => ({ api: { confirmationPolicy: mocks.get, updateConfirmationPolicy: mocks.save } }));
vi.mock('react-native', () => ({
  Platform: { OS: 'web' },
  Switch: ({ value, onValueChange, disabled, accessibilityLabel }: { value: boolean; onValueChange: () => void; disabled: boolean; accessibilityLabel: string }) => <input type="checkbox" role="switch" aria-label={accessibilityLabel} checked={value} disabled={disabled} onChange={onValueChange} />,
  StyleSheet: { create: (value: unknown) => value },
  View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  ScrollView: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Text: ({ children }: { children: React.ReactNode }) => <p>{children}</p>,
  Modal: ({ visible, children }: { visible: boolean; children: React.ReactNode }) => visible ? <div role="dialog">{children}</div> : null,
}));
vi.mock('../src/components/ui', () => ({
  FieldLabel: ({ label }: { label: string }) => <p>{label}</p>,
  SectionCard: ({ children }: { children: React.ReactNode }) => <section>{children}</section>,
  CalloutBanner: ({ title }: { title: string }) => <p>{title}</p>,
  PrimaryButton: ({ label, onPress, disabled }: { label: string; onPress: () => void; disabled?: boolean }) => <button disabled={disabled} onClick={onPress}>{label}</button>,
}));
import { ReservationConfirmationControl } from '../src/components/reservation-confirmation-control';
beforeEach(() => { mocks.mode = 'complete'; mocks.get.mockResolvedValue({ required: false }); mocks.save.mockReset(); });
afterEach(cleanup);
it('explains the impact and cancellation leaves the policy unchanged', async () => {
  mocks.save.mockResolvedValue({ required: true });
  render(<ReservationConfirmationControl />);
  await waitFor(() => expect(screen.getByRole('switch', { name: 'Solicitudes de reservas' }).hasAttribute('disabled')).toBe(false));
  fireEvent.click(screen.getByRole('switch', { name: 'Solicitudes de reservas' }));
  expect(screen.getByRole('dialog').textContent).toContain('Las solicitudes pendientes seguirán en Avisos');
  fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
  expect(mocks.save).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('switch', { name: 'Solicitudes de reservas' }));
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar cambio' }));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledWith(true, false));
  await waitFor(() => expect((screen.getByRole('switch', { name: 'Solicitudes de reservas' }) as HTMLInputElement).checked).toBe(true));
});
it('does not offer a local policy in integrated mode', () => {
  mocks.mode = 'integrated';
  const view = render(<ReservationConfirmationControl />);
  expect(view.container.textContent).toBe('');
});
