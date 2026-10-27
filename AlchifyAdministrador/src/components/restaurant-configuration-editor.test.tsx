// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import type { ConfigurationEditorData } from '../lib/restaurant-configuration';
import { RestaurantConfigurationEditor } from './restaurant-configuration-editor';

vi.mock('next/link', () => ({ default: (props: React.AnchorHTMLAttributes<HTMLAnchorElement>) => <a {...props} /> }));
vi.mock('@/server/reservation-confirmation', () => ({ getReservationConfirmation: vi.fn().mockResolvedValue({ required: false, enabled: true }), saveReservationConfirmation: vi.fn() }));
vi.mock('@/server/reservation-automation', () => ({ getReservationAutomation: vi.fn().mockResolvedValue({ max_people: 19, notice_enabled: false, notice_minutes: 0 }), saveReservationAutomation: vi.fn() }));
const fetchMock = vi.fn();
function initialData(): ConfigurationEditorData {
  return { version: 'a'.repeat(64), environment: { serviceName: 'alchify-test', etag: 'etag-1', mode: 'complete', voice: 'Umbriel', dynamicGreeting: true, durationOverride: null, transferEnabled: false, requestTimeoutSeconds: 300 },
    configuration: {
      information: { name: 'Test', assistant_name: 'Ana', timezone: 'Europe/Madrid', language: 'es-ES', contact_email: 'test@example.com', reservation_duration_minutes: 60, max_party_size: 40, numeracion_por_zona: false, active: true, initial_greeting: 'Hola', reservation_farewell: 'Adiós', phone_reservation_farewell: 'Confirmada', sms_reservation_template: '{nombre}', sms_cancellation_message: '{nombre}', whatsapp_reservation_template: '{nombre}' },
      schedule: [{ id: '1', weekday: 0, period_type: 'kitchen', start_time: '13:00', end_time: '16:00' }], exceptions: [],
      locations: [{ id: 'interior', nombre: 'Interior', mesas: [{ pk: '1', id: '1', capacidad: 4, activa: true }] }],
      resources: [{ id: '1', resource_type: 'system_prompt', object_path: 'prompts/system.md', content_type: 'text/markdown', required: true, enabled: true, sort_order: 0, sha256: null }],
    } };
}

beforeEach(() => {
  fetchMock.mockReset(); vi.stubGlobal('fetch', fetchMock); vi.spyOn(window, 'confirm').mockReturnValue(true);
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe('restaurant editor interactions', () => {
  it('edits the Cloud Run timeout in the same save and shows the effective value', async () => {
    const data = initialData();
    const applied = { ...data, requestTimeoutSeconds: 3600, environment: { ...data.environment!, requestTimeoutSeconds: 3600 } };
    fetchMock.mockImplementation(async (url: string, options?: RequestInit) => {
      if (url.endsWith('/deployment')) return Response.json({ status: 'ready', revision: 'rev-2' });
      if (options?.method === 'POST') return Response.json({ ...data, requestTimeoutSeconds: 3600, batchId: 'batch', inactive: false });
      return Response.json(applied);
    });
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={data} />);
    expect((screen.getByLabelText('Límite de conexión de voz (segundos)') as HTMLInputElement).value).toBe('300');
    fireEvent.change(screen.getByLabelText('Límite de conexión de voz (segundos)'), { target: { value: '3600' } });
    fireEvent.click(screen.getByText('Guardar y desplegar'));
    await waitFor(() => expect(screen.getByText(/Configuración aplicada/)).toBeTruthy());
    const post = fetchMock.mock.calls.find(([, options]) => options?.body instanceof FormData);
    expect(JSON.parse(post![1].body.get('payload')).requestTimeoutSeconds).toBe(3600);
    expect(screen.getByText(/Actual en Cloud Run: 3600 segundos/)).toBeTruthy();
  });
  it.each(['', '0', '3601', '2.5'])('blocks invalid timeout %s without sending a save', (value) => {
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={initialData()} />);
    fireEvent.change(screen.getByLabelText('Límite de conexión de voz (segundos)'), { target: { value } });
    fireEvent.submit(screen.getByText('Guardar y desplegar').closest('form')!);
    expect(screen.getByText('Revisa el límite de conexión antes de guardar.')).toBeTruthy();
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it('restores a pending timeout after reload while showing the actual Cloud Run value', () => {
    const data = initialData(); data.requestTimeoutSeconds = 3600; data.pendingBatch = 'saved-batch';
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={data} />);
    expect((screen.getByLabelText('Límite de conexión de voz (segundos)') as HTMLInputElement).value).toBe('3600');
    expect(screen.getByText(/Actual en Cloud Run: 300 segundos/)).toBeTruthy();
  });
  it('shows empty sections, hidden messaging templates and precise environment links', () => {
    const data = initialData(); data.configuration.schedule = []; data.configuration.locations = []; data.configuration.resources = [];
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={data} />);
    expect(screen.getByText('No hay tramos configurados. Añade el primero.')).toBeTruthy();
    expect(screen.getByLabelText('Confirmación por SMS')).toBeTruthy(); expect(screen.getByLabelText('Confirmación por WhatsApp')).toBeTruthy();
    expect(screen.getByText('Voz: Umbriel').getAttribute('href')).toBe('/configuracion?restaurant=test&variable=GEMINI_LIVE_VOICE');
  });
  it('collects information and schedule changes in one save, then initiates one deployment', async () => {
    const data = initialData();
    fetchMock.mockImplementation(async (url: string, options?: RequestInit) => {
      if (url.endsWith('/deployment')) return Response.json({ status: 'ready', revision: 'rev-2' });
      if (options?.method === 'POST') return Response.json({ ...data, batchId: 'batch', inactive: false });
      return Response.json(data);
    });
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={data} />);
    fireEvent.change(screen.getByLabelText('Nombre del restaurante'), { target: { value: 'Nuevo nombre' } });
    fireEvent.change(screen.getByLabelText('Inicio'), { target: { value: '12:00' } });
    fireEvent.click(screen.getByText('Guardar y desplegar'));
    await waitFor(() => expect(screen.getByText(/Configuración aplicada. Revisión: rev-2/)).toBeTruthy());
    const post = fetchMock.mock.calls.find(([, options]) => options?.method === 'POST' && options.body instanceof FormData);
    const payload = JSON.parse(post![1].body.get('payload'));
    expect(payload.configuration.information.name).toBe('Nuevo nombre'); expect(payload.configuration.schedule[0].start_time).toBe('12:00');
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith('/deployment'))).toHaveLength(1);
  });
  it('keeps the unsaved draft and renders server errors without deploying', async () => {
    fetchMock.mockResolvedValue(Response.json({ error: 'Revisa los campos indicados.', errors: { 'information.name': 'Nombre no válido' } }, { status: 400 }));
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={initialData()} />);
    fireEvent.change(screen.getByLabelText('Nombre del restaurante'), { target: { value: 'Borrador' } }); fireEvent.click(screen.getByText('Guardar y desplegar'));
    await waitFor(() => expect(screen.getByText('Nombre no válido')).toBeTruthy());
    expect((screen.getByLabelText('Nombre del restaurante') as HTMLInputElement).value).toBe('Borrador'); expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it('allows querying or retrying a saved deployment after reload without repeating the save', async () => {
    const data = initialData(); data.pendingBatch = 'saved-batch';
    fetchMock.mockImplementation(async (url: string) => url.endsWith('/deployment') ? Response.json({ status: 'ready', revision: 'rev-2' }) : Response.json({ ...data, pendingBatch: null }));
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={data} />);
    fireEvent.click(screen.getByText('Consultar / reintentar despliegue'));
    await waitFor(() => expect(screen.getByText(/Configuración aplicada/)).toBeTruthy());
    expect(fetchMock.mock.calls.some(([url, options]) => url.endsWith('/configuration') && options?.method === 'POST')).toBe(false);
  });
  it('edits PostgreSQL duration and saves inactive data without deploying', async () => {
    const data = initialData(); data.environment!.durationOverride = 90;
    fetchMock.mockResolvedValue(Response.json({ ...data, batchId: 'saved', inactive: true }));
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={data} />);
    expect((screen.getByLabelText('Duración de reserva (minutos)') as HTMLInputElement).disabled).toBe(false);
    expect(screen.getByText('Guardada en PostgreSQL; se aplica a las nuevas reservas.')).toBeTruthy();
    fireEvent.click(screen.getByLabelText('Restaurante activo')); fireEvent.click(screen.getByText('Guardar como inactivo'));
    await waitFor(() => expect(screen.getByText(/Configuración guardada. Restaurante inactivo:/)).toBeTruthy());
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it('preserves input focus while changing a resource path', () => {
    render(<RestaurantConfigurationEditor restaurantId="test" initialData={initialData()} />);
    const input = screen.getByLabelText('Ruta en el bucket') as HTMLInputElement; input.focus();
    fireEvent.change(input, { target: { value: 'prompts/new.md' } });
    expect(screen.getByLabelText('Ruta en el bucket')).toBe(input); expect(document.activeElement).toBe(input);
  });
});
