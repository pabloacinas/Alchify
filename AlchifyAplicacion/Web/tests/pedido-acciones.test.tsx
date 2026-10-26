// @vitest-environment jsdom
import React from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ act: vi.fn() }));
vi.mock('../src/lib/api', () => ({ api: { actuarPedido: mocks.act } }));
vi.mock('react-native', () => ({ View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>, Text: ({ children }: { children: React.ReactNode }) => <p>{children}</p> }));
vi.mock('../src/components/ui', () => ({ PrimaryButton: ({ label, onPress, disabled }: { label: string; onPress: () => void; disabled?: boolean }) => <button disabled={disabled} onClick={onPress}>{label}</button> }));
import { PedidoAcciones } from '../src/components/pedido-acciones';
afterEach(() => { cleanup(); vi.resetAllMocks(); });
it('sends the current version and prevents a double click', async () => {
  let resolve: (value: unknown) => void = () => {};
  mocks.act.mockImplementation(() => new Promise(done => { resolve = done; }));
  const refresh = vi.fn();
  render(<PedidoAcciones id={7} version={3} acciones={['envio']} onChange={refresh} />);
  fireEvent.click(screen.getByText('Marcar enviado'));
  fireEvent.click(screen.getByText('Marcar enviado'));
  expect(mocks.act).toHaveBeenCalledExactlyOnceWith(7, 'envio', 3);
  resolve({});
  await waitFor(() => expect(refresh).toHaveBeenCalledOnce());
});
it('refreshes after a conflict instead of repeating the decision', async () => {
  mocks.act.mockRejectedValue(new Error('El pedido ha cambiado'));
  const refresh = vi.fn();
  render(<PedidoAcciones id={7} version={1} acciones={['aceptacion', 'rechazo']} onChange={refresh} />);
  fireEvent.click(screen.getByText('Aceptar'));
  await waitFor(() => expect(screen.getByText('El pedido ha cambiado')).toBeTruthy());
  expect(refresh).toHaveBeenCalledOnce();
});
