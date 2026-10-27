// @vitest-environment jsdom
import React from 'react';
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { notice } from './notification-fixtures';

vi.mock('@expo/vector-icons/MaterialCommunityIcons', () => ({ default: () => <span /> }));
vi.mock('react-native', () => ({
  StyleSheet: { create: (styles: unknown) => styles },
  useWindowDimensions: () => ({ width: 375, height: 812 }),
  View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Text: ({ children }: { children: React.ReactNode }) => <p>{children}</p>,
  Pressable: ({ children, onPress, accessibilityLabel }: { children: React.ReactNode; onPress: () => void; accessibilityLabel: string }) => <button aria-label={accessibilityLabel} onClick={onPress}>{children}</button>,
}));
import { NotificationRow } from '../src/components/notification-row';
afterEach(cleanup);

it('shows original order origin, formatted phone, code and Spanish amount without event jargon', () => {
  const item = notice({ origen: 'aplicacion', tipo: 'aceptacion',
    entidad_actual: { tipo: 'pedido', id: 7, estado: 'en_preparacion', version: 2, acciones: ['listo'] } });
  render(<NotificationRow item={item} isLast onPress={() => {}} actions={<button>Marcar listo para recoger</button>} />);
  expect(screen.getByText('Pedido en preparación')).toBeTruthy();
  expect(screen.getByText('Pablo')).toBeTruthy();
  expect(screen.getByText('684 633 443')).toBeTruthy();
  expect(screen.getByText(/Para recoger · 51,50\s€ · Código P-166556 · Origen Llamada/)).toBeTruthy();
  expect(screen.queryByText(/Evento:|No leído|Estado actual:|Manual/)).toBeNull();
  expect(screen.getByRole('button', { name: 'Marcar listo para recoger' })).toBeTruthy();
});

it('preserves reservation information and observations', () => {
  render(<NotificationRow item={notice({ pedido_id: null, reserva_id: 2, tipo: 'modificacion',
    datos: { nombre: 'Agustín', personas: 6, fecha: '2026-10-28', hora: '22:00', codigo_confirmacion: '408852', origen_reserva: 'voz', telefono: '684633443', mesas: [{ id: 7 }], ubicacion: 'Planta Baja', observaciones: 'Necesita trona' } })} isLast onPress={() => {}} />);
  expect(screen.getByText('Reserva modificada')).toBeTruthy();
  expect(screen.getByText(/6 comensales · 2026-10-28 22:00 · M7 · Zona Planta Baja · Código 408852 · Origen Llamada/)).toBeTruthy();
  expect(screen.getByText('Necesita trona')).toBeTruthy();
});

it('does not invent missing historical amounts, codes, phone numbers or origins', () => {
  render(<NotificationRow item={notice({ datos: { nombre: 'Histórico' }, origen: 'aplicacion' })} isLast onPress={() => {}} />);
  expect(screen.getByText('Histórico')).toBeTruthy();
  expect(screen.queryByText(/Código|Origen|€|684/)).toBeNull();
});
