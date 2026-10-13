// @vitest-environment jsdom
import React from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  locations: vi.fn(), reservation: vi.fn(), availability: vi.fn(), plan: vi.fn(), background: vi.fn(), update: vi.fn(), create: vi.fn(),
  params: { id: '42', mode: 'edit' } as Record<string, string>,
  width: 1280,
}));
vi.mock('expo-router', async () => {
  const { useEffect } = await import('react');
  return {
    useLocalSearchParams: () => mocks.params,
    useRouter: () => ({ navigate: vi.fn(), replace: vi.fn() }),
    useNavigation: () => ({ addListener: () => () => {} }),
    useFocusEffect: (callback: () => void) => useEffect(callback, [callback]),
  };
});
vi.mock('expo-router/react-navigation', () => ({ usePreventRemove: vi.fn() }));
vi.mock('react-native', () => ({
  Platform: { OS: 'web' }, Alert: { alert: vi.fn() },
  AppState: { addEventListener: () => ({ remove: () => {} }) },
  useWindowDimensions: () => ({ width: mocks.width }),
  StyleSheet: { create: (value: unknown) => value, absoluteFill: {} },
  View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  ScrollView: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Text: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
  TextInput: () => null,
  Switch: () => <input type="checkbox" />,
  Modal: ({ visible, children }: { visible: boolean; children: React.ReactNode }) => visible ? <div>{children}</div> : null,
  Image: Object.assign(({ source, style }: { source: { uri: string }; style: React.CSSProperties }) =>
    <img src={source.uri} style={style} alt="Fondo del plano" />,
  { getSize: (_uri: string, success: (width: number, height: number) => void) => success(1600, 1000) }),
  Pressable: ({ children, onPress, disabled, accessibilityRole }: { children: React.ReactNode; onPress: () => void; disabled?: boolean; accessibilityRole?: string }) =>
    <button role={accessibilityRole} onClick={onPress} disabled={disabled}>{children}</button>,
}));
vi.mock('expo-image-picker', () => ({ launchImageLibraryAsync: vi.fn() }));
vi.mock('@expo/vector-icons/MaterialCommunityIcons', () => ({ default: () => null }));
vi.mock('@/lib/api', () => ({
  ApiError: class extends Error {},
  api: { locations: mocks.locations, reservation: mocks.reservation, tableAvailability: mocks.availability,
    floorPlan: mocks.plan, floorBackground: mocks.background, updateReservation: mocks.update, createReservation: mocks.create },
}));
vi.mock('@/lib/use-restaurant-schedule', () => ({ useRestaurantSchedule: () => ({ schedule: null }) }));
vi.mock('@/components/app-shell', () => ({ AppShell: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
vi.mock('@/components/ui', () => ({
  SectionCard: ({ title, children }: { title?: string; children: React.ReactNode }) => <section aria-label={title}>{title && <h2>{title}</h2>}{children}</section>,
  CalloutBanner: ({ title }: { title: string }) => <div role="alert">{title}</div>,
  ScreenState: ({ title }: { title: string }) => <div>{title}</div>,
  PrimaryButton: ({ label, onPress, disabled }: { label: string; onPress: () => void; disabled?: boolean }) => <button onClick={onPress} disabled={disabled}>{label}</button>,
  Field: ({ label, value, onChangeText }: { label: string; value: string; onChangeText: (value: string) => void }) =>
    <input aria-label={label} value={value} onChange={(event) => onChangeText(event.target.value)} />,
  NumberStepper: () => null, StatusBadge: () => null,
  SegmentedControl: ({ options, onSelect }: { options: { value: string; label: string }[]; onSelect: (value: string) => void }) =>
    <div>{options.map((option) => <button key={option.value} onClick={() => onSelect(option.value)}>{option.label}</button>)}</div>,
}));
vi.mock('@/components/table-tile', () => ({
  TableTile: ({ id, status, disabled, onPress, reservation }: { id: number; status: string; disabled: boolean; onPress: () => void; reservation?: { name: string; time: string } }) =>
    <button disabled={disabled} onClick={onPress} aria-label={`Mesa ${id}`} aria-pressed={status === 'selected'}>{status}
      {reservation ? <><span>{reservation.name}</span><span>{reservation.time}</span></> : null}</button>,
}));
vi.mock('@/components/floor-plan-table', () => ({
  default: ({ position, scale, editing, children }: { position: { pk: number; x: number; y: number }; scale: number; editing: boolean; children: React.ReactNode }) =>
    <div data-testid={`position-${position.pk}`} data-x={position.x} data-y={position.y} data-scale={scale} data-editing={String(editing)}>{children}</div>,
}));

// Exercise the actual shared canvas, including its API loading and zoom.
import ReservationScreen from '../src/app/reserva';
import { FloorPlanCanvas } from '../src/components/floor-plan-canvas';

const tables = [
  { pk: 11, id: 1, capacidad: 4, activa: true, disponible: true, ocupada_en_hora_consultada: false, conflicto: null },
  { pk: 12, id: 2, capacidad: 4, activa: true, disponible: false, ocupada_en_hora_consultada: true, conflicto: null },
];
const detail = {
  id: 42, fecha_local: '2099-10-18', hora_local: '13:30', personas: 2, nombre: 'Cliente', telefono: '684633443',
  estado: 'confirmada', modo_asignacion: 'manual', mesas: [tables[0]], ubicacion: { id: 'interior', nombre: 'Interior' },
};
const plan = { ubicacion_id: 'interior', version: 7, ancho: 1200, alto: 900, tiene_fondo: true,
  posiciones: [{ pk: 11, x: 340, y: 210 }, { pk: 12, x: 720, y: 480 }] };

describe('shared reservation floor plan', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mocks.width = 1280;
    mocks.params = { id: '42', mode: 'edit' };
    vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
    URL.createObjectURL = vi.fn(() => 'blob:floor-background');
    URL.revokeObjectURL = vi.fn();
    mocks.locations.mockResolvedValue([{ id: 'interior', nombre: 'Interior' }, { id: 'terraza', nombre: 'Terraza' }]);
    mocks.reservation.mockResolvedValue(detail);
    mocks.availability.mockResolvedValue({ mesas: tables });
    mocks.plan.mockResolvedValue(plan);
    mocks.background.mockResolvedValue(new Blob(['image']));
    mocks.update.mockResolvedValue(detail);
    mocks.create.mockResolvedValue(detail);
  });
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

  it('shows the guest and complete interval for occupied tables in the edit reservation plan', async () => {
    mocks.availability.mockResolvedValue({ mesas: [tables[0], { ...tables[1], conflicto: {
      nombre: 'Pablo Acinas García López', inicio: '2099-10-18T12:00:00Z', fin: '2099-10-18T14:00:00Z', codigo_confirmacion: 'SECRET_CODE',
    } }] });
    render(<ReservationScreen />);
    expect(await screen.findByText('Pablo Acinas García López')).toBeTruthy();
    expect(screen.getByText(/14:00.*16:00/)).toBeTruthy();
    expect(screen.queryByText('SECRET_CODE')).toBeNull();
  });

  it('puts assignment after all other panels and renders the saved background and coordinates', async () => {
    render(<ReservationScreen />);
    const table = await screen.findByRole('button', { name: 'Mesa 1' });
    expect(mocks.availability).toHaveBeenCalledWith('2099-10-18', '13:30', 'interior', 42);
    expect(mocks.plan).toHaveBeenCalledWith('interior');
    expect(mocks.background).toHaveBeenCalledWith('interior', 7);
    expect(screen.getByAltText('Fondo del plano').getAttribute('src')).toBe('blob:floor-background');
    expect(screen.getByTestId('position-11').getAttribute('data-x')).toBe('340');
    expect(screen.getByTestId('position-11').getAttribute('data-y')).toBe('210');
    expect(screen.getByTestId('position-11').getAttribute('data-editing')).toBe('false');
    expect(screen.queryByRole('button', { name: 'Editar plano' })).toBeNull();
    const sections = document.querySelectorAll('section');
    expect(sections[sections.length - 1].getAttribute('aria-label')).toBe('Asignación de Mesa');
    expect(table.getAttribute('aria-pressed')).toBe('true');
    expect((screen.getByRole('button', { name: 'Mesa 2' }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Ampliar' }));
    expect(screen.getByTestId('position-11').getAttribute('data-scale')).toBe('1.25');
    fireEvent.click(screen.getByRole('button', { name: 'Ajustar' }));
    expect(screen.getByTestId('position-11').getAttribute('data-scale')).toBe('1');
    fireEvent.click(table);
    expect(table.getAttribute('aria-pressed')).toBe('false');
    fireEvent.click(table);
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }));
    await waitFor(() => expect(mocks.update).toHaveBeenCalledWith(42, expect.objectContaining({ modo_asignacion: 'manual', mesa_pks: [11] })));
  });

  it('collapses automatic assignment and reloads the correct plan when the zone changes', async () => {
    render(<ReservationScreen />);
    await screen.findByRole('button', { name: 'Mesa 1' });
    fireEvent.click(screen.getByRole('radio', { name: /Asignación automática/ }));
    expect(screen.queryByAltText('Fondo del plano')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Terraza' }));
    mocks.plan.mockResolvedValue({ ...plan, ubicacion_id: 'terraza', version: 9, posiciones: [{ pk: 13, x: 60, y: 80 }] });
    mocks.availability.mockResolvedValue({ mesas: [{ ...tables[0], pk: 13, id: 3 }] });
    fireEvent.click(screen.getByRole('radio', { name: /Elegir manualmente/ }));
    await screen.findByRole('button', { name: 'Mesa 3' });
    expect(mocks.plan).toHaveBeenLastCalledWith('terraza');
    expect(mocks.background).toHaveBeenLastCalledWith('terraza', 9);
    expect(screen.queryByRole('button', { name: 'Mesa 1' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Mesa 3' }).getAttribute('aria-pressed')).toBe('false');
  });

  it('hides stale tables while a new time is being checked', async () => {
    render(<ReservationScreen />);
    await screen.findByRole('button', { name: 'Mesa 1' });
    mocks.availability.mockReturnValue(new Promise(() => {}));
    fireEvent.change(screen.getByLabelText('Hora personalizada de llegada'), { target: { value: '14:00' } });
    expect(screen.queryByRole('button', { name: 'Mesa 1' })).toBeNull();
    await waitFor(() => expect(mocks.availability).toHaveBeenLastCalledWith('2099-10-18', '14:00', 'interior', 42));
  });

  it('keeps the same canvas editable by default in Mesas', async () => {
    render(<FloorPlanCanvas locationId="interior" tables={tables} renderTable={() => <span>Table</span>} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    await screen.findByRole('button', { name: 'Cancelar' });
    expect(screen.getByTestId('position-11').getAttribute('data-editing')).toBe('true');
  });

  it('uses the shared plan for a new reservation on mobile and saves the chosen table', async () => {
    mocks.width = 390;
    mocks.params = { date: '2099-10-18', time: '13:30', location: 'interior' };
    render(<ReservationScreen />);
    fireEvent.click(await screen.findByRole('radio', { name: /Elegir manualmente/ }));
    const table = await screen.findByRole('button', { name: 'Mesa 1' });
    expect(mocks.availability).toHaveBeenCalledWith('2099-10-18', '13:30', 'interior', undefined);
    expect(screen.getByTestId('position-11').getAttribute('data-scale')).toBe('1');
    expect(screen.queryByRole('button', { name: 'Editar plano' })).toBeNull();
    fireEvent.click(table);
    fireEvent.change(screen.getByLabelText('Nombre del cliente'), { target: { value: 'Nuevo cliente' } });
    fireEvent.change(screen.getByLabelText('Teléfono de contacto'), { target: { value: '684633443' } });
    fireEvent.click(screen.getByRole('button', { name: 'Guardar reserva' }));
    await waitFor(() => expect(mocks.create).toHaveBeenCalledWith(expect.objectContaining({ modo_asignacion: 'manual', mesa_pks: [11] })));
  });
});
