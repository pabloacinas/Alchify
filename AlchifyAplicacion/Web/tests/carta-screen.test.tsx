// @vitest-environment jsdom
import React from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ list: vi.fn(), save: vi.fn() }));
vi.mock('expo-router', async () => {
  const { useEffect } = await import('react');
  return { useFocusEffect: (callback: () => void) => useEffect(callback, [callback]) };
});
vi.mock('react-native', () => ({
  View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Text: ({ children }: { children: React.ReactNode }) => <p>{children}</p>,
  Switch: ({ value, onValueChange, accessibilityLabel, disabled }: { value: boolean; onValueChange: (value: boolean) => void; accessibilityLabel: string; disabled: boolean }) =>
    <input type="checkbox" role="switch" aria-label={accessibilityLabel} checked={value} disabled={disabled} onChange={event => onValueChange(event.target.checked)} />,
}));
vi.mock('../src/lib/api', () => ({ api: { cartaPedidos: mocks.list, guardarProductoPedido: mocks.save } }));
vi.mock('../src/components/app-shell', () => ({ AppShell: ({ children, title }: { children: React.ReactNode; title: string }) => <main><h1>{title}</h1>{children}</main> }));
vi.mock('../src/components/ui', () => ({
  SectionCard: ({ children }: { children: React.ReactNode }) => <section>{children}</section>,
  ScreenState: ({ title }: { title: string }) => <p>{title}</p>,
  Field: ({ label, value, onChangeText }: { label: string; value: string; onChangeText: (value: string) => void }) =>
    <input aria-label={label} value={value} onChange={event => onChangeText(event.target.value)} />,
  PrimaryButton: ({ label, onPress, disabled }: { label: string; onPress: () => void; disabled: boolean }) =>
    <button disabled={disabled} onClick={onPress}>{label}</button>,
}));
import CartaScreen from '../src/app/ajustes-carta';

const product = { id: 1, nombre: 'Fabada', descripcion: '', aliases: [], precio_centimos: 1650, activo: true, disponible_para_pedidos: true, version: 3 };
beforeEach(() => { vi.resetAllMocks(); mocks.list.mockResolvedValue({ items: [] }); mocks.save.mockResolvedValue(product); });
afterEach(cleanup);

it('creates active products with orders disabled unless explicitly selected', async () => {
  render(<CartaScreen />);
  expect(screen.getByRole('heading', { name: 'Carta' })).toBeTruthy();
  expect((screen.getByRole('switch', { name: 'Producto activo' }) as HTMLInputElement).checked).toBe(true);
  expect((screen.getByRole('switch', { name: 'Disponible para pedidos' }) as HTMLInputElement).checked).toBe(false);
  fireEvent.change(screen.getByLabelText('Nombre'), { target: { value: 'Fabada' } });
  fireEvent.change(screen.getByLabelText('Precio final (€)'), { target: { value: '16,50' } });
  fireEvent.click(screen.getByText('Guardar producto'));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({ activo: true, disponible_para_pedidos: false, precio_centimos: 1650 }), undefined));
});

it('keeps active and order availability independent when editing and resets after saving', async () => {
  mocks.list.mockResolvedValue({ items: [product] });
  render(<CartaScreen />);
  fireEvent.click(await screen.findByText('Editar Fabada'));
  expect((screen.getByRole('switch', { name: 'Disponible para pedidos' }) as HTMLInputElement).checked).toBe(true);
  fireEvent.click(screen.getByRole('switch', { name: 'Disponible para pedidos' }));
  fireEvent.click(screen.getByText('Guardar producto'));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({ activo: true, disponible_para_pedidos: false, version: 3 }), 1));
  await waitFor(() => expect((screen.getByRole('switch', { name: 'Disponible para pedidos' }) as HTMLInputElement).checked).toBe(false));
});

it('distinguishes products for orders, only on the menu and inactive products', async () => {
  mocks.list.mockResolvedValue({ items: [product, { ...product, id: 2, nombre: 'Caña', disponible_para_pedidos: false }, { ...product, id: 3, nombre: 'Pote', activo: false }] });
  render(<CartaScreen />);
  await screen.findByText('Editar Caña');
  expect(screen.getByText('Solo carta')).toBeTruthy();
  expect(screen.getByText('Desactivado')).toBeTruthy();
  expect(screen.getAllByText('Disponible para pedidos')).toHaveLength(2);
});
