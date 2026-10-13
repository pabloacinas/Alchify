// @vitest-environment jsdom
import React from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ settings: vi.fn(), policy: vi.fn(), general: vi.fn(), automation: vi.fn() }));
vi.mock('expo-router', () => ({ router: { navigate: vi.fn() } }));
vi.mock('../src/lib/api', () => ({ api: { settings: mocks.settings, automationPolicy: mocks.policy, updateRestaurantSettings: mocks.general, updateAutomationPolicy: mocks.automation } }));
vi.mock('../src/components/app-shell', () => ({ AppShell: ({ children }: { children: React.ReactNode }) => <div>{children}</div> }));
vi.mock('../src/components/reservation-confirmation-control', () => ({ ReservationConfirmationControl: () => null }));
vi.mock('react-native', () => ({ Modal: ({ visible, children }: { visible: boolean; children: React.ReactNode }) => visible ? <div role="dialog">{children}</div> : null, ScrollView: ({ children }: { children: React.ReactNode }) => <div>{children}</div>, StyleSheet: { create: (v: unknown) => v }, View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>, Text: ({ children }: { children: React.ReactNode }) => <p>{children}</p>, Switch: ({ value, onValueChange }: { value: boolean; onValueChange: (v: boolean) => void }) => <input type="checkbox" checked={value} onChange={(e) => onValueChange(e.target.checked)} /> }));
vi.mock('../src/components/ui', () => ({
  FieldLabel: ({ label }: { label: string }) => <p>{label}</p>,
  SectionCard: ({ children }: { children: React.ReactNode }) => <section>{children}</section>, ScreenState: () => null,
  CalloutBanner: ({ title }: { title: string }) => <p>{title}</p>,
  Field: ({ label, value, onChangeText, editable }: { label: string; value: string; onChangeText: (v: string) => void; editable?: boolean }) => <label>{label}<input disabled={editable === false} value={value} onChange={(e) => onChangeText(e.target.value)} /></label>,
  PrimaryButton: ({ label, onPress, disabled }: { label: string; onPress: () => void; disabled: boolean }) => <button disabled={disabled} onClick={onPress}>{label}</button>,
}));
import SettingsInformationScreen from '../src/app/ajustes-informacion';
const restaurant = { name: 'Test', timezone: 'Europe/Madrid', contact_email: 'test@example.com', reservation_duration_minutes: 60, max_party_size: 40 };
const policy = { max_people: 19, notice_enabled: true, notice_minutes: 90 };
beforeEach(() => { vi.resetAllMocks(); mocks.settings.mockResolvedValue({ restaurant }); mocks.policy.mockResolvedValue(policy); mocks.general.mockResolvedValue(restaurant); mocks.automation.mockResolvedValue(policy); });
afterEach(cleanup);
it('saves both sections from one button and validates before either write', async () => {
  render(<SettingsInformationScreen />); await screen.findByLabelText('Nombre');
  expect(screen.queryByRole('button', { name: 'Guardar ajustes del asistente' })).toBeNull();
  expect(screen.queryByLabelText('Máximo de personas')).toBeNull();
  fireEvent.change(screen.getByLabelText('Antelación (minutos)'), { target: { value: '0' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }));
  expect(mocks.general).not.toHaveBeenCalled(); expect(mocks.automation).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText('Antelación (minutos)'), { target: { value: '90' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }));
  await waitFor(() => expect(mocks.automation).toHaveBeenCalledWith(policy, policy));
  expect(mocks.general).toHaveBeenCalledWith(restaurant);
});
it('explains a partial save and retains the draft for retry', async () => {
  mocks.automation.mockRejectedValue(new Error('Conflicto')); render(<SettingsInformationScreen />); await screen.findByLabelText('Nombre');
  fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }));
  await screen.findByText('Los datos generales se han guardado, pero faltan los ajustes del asistente. Conflicto');
  expect((screen.getByLabelText('Antelación (minutos)') as HTMLInputElement).value).toBe('90');
});

it('requires modal confirmation before changing the notice draft', async () => {
  render(<SettingsInformationScreen />); await screen.findByLabelText('Nombre');
  const toggle = screen.getByRole('checkbox') as HTMLInputElement;
  expect((screen.getByLabelText('Antelación (minutos)') as HTMLInputElement).disabled).toBe(false);
  fireEvent.click(toggle); expect(toggle.checked).toBe(true);
  fireEvent.click(screen.getByRole('button', { name: 'Cancelar' })); expect(toggle.checked).toBe(true);
  fireEvent.click(toggle); fireEvent.click(screen.getByRole('button', { name: 'Confirmar cambio' })); expect(toggle.checked).toBe(false);
  expect(mocks.automation).not.toHaveBeenCalled();
  expect((screen.getByLabelText('Antelación (minutos)') as HTMLInputElement).value).toBe('90');
  expect((screen.getByLabelText('Antelación (minutos)') as HTMLInputElement).disabled).toBe(true);
  fireEvent.click(toggle); fireEvent.click(screen.getByRole('button', { name: 'Confirmar cambio' }));
  expect((screen.getByLabelText('Antelación (minutos)') as HTMLInputElement).disabled).toBe(false);
});
