// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { CloudRunEnvEditor } from './cloud-run-env-editor';

const actions = vi.hoisted(() => ({ refreshCloudRunEnvironmentAction: vi.fn(), saveCloudRunEnvironmentAction: vi.fn() }));
vi.mock('@/server/actions', () => actions);
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe('Cloud Run catalog in the editor', () => {
  it('displays missing settings and retains the full catalog after a real refresh', async () => {
    const service = { name: 'alchify-alchi-burger', location: 'europe-southwest1', uri: null, latestReadyRevision: 'revision', etag: 'etag',
      env: [{ name: 'APP_ENV', value: 'production' }, { name: 'RESTAURANT_ID', value: 'alchi-burger' }] };
    actions.refreshCloudRunEnvironmentAction.mockResolvedValue({ service });
    const confirm = vi.spyOn(window, 'confirm');
    render(<CloudRunEnvEditor services={[service]} />);
    expect((screen.getByLabelText('Valor de ASSISTANT_MAX_PARTY_SIZE') as HTMLInputElement).value).toBe('20');
    expect(screen.getAllByText('Pendiente de declarar en Cloud Run').length).toBeGreaterThan(0);
    expect(screen.getByText('Restaurante y reservas')).toBeTruthy();
    expect(screen.getByText('Límite de comensales del asistente')).toBeTruthy();
    expect(screen.getByText('Desde este número inclusive, el bot deriva al restaurante. 0 o vacío desactiva el bloqueo.')).toBeTruthy();
    fireEvent.click(screen.getByText('Actualizar desde Google Cloud'));
    await waitFor(() => expect(actions.refreshCloudRunEnvironmentAction).toHaveBeenCalledWith(service.name));
    expect(confirm).not.toHaveBeenCalled();
    expect((screen.getByLabelText('Valor de ASSISTANT_MAX_PARTY_SIZE') as HTMLInputElement).value).toBe('20');
  });
  it('searches labels and descriptions, preserves drafts and offers optional credentials without adding local settings', () => {
    const service = { name: 'alchify-alchi-burger', location: 'europe-southwest1', uri: null, latestReadyRevision: 'revision', etag: 'etag', env: [{ name: 'RESTAURANT_ID', value: 'alchi-burger' }, { name: 'UNKNOWN', value: 'keep' }] };
    render(<CloudRunEnvEditor services={[service]} />);
    expect(screen.queryByLabelText('Valor de DATABASE_URL')).toBeNull();
    expect(screen.queryByLabelText('Valor de EXPO_ACCESS_TOKEN')).toBeNull();
    fireEvent.change(screen.getByLabelText('Valor de ASSISTANT_MAX_PARTY_SIZE'), { target: { value: '25' } });
    fireEvent.change(screen.getByLabelText('Buscar variable'), { target: { value: 'comensales' } });
    expect(screen.queryByLabelText('Valor de UNKNOWN')).toBeNull();
    expect((screen.getByLabelText('Valor de ASSISTANT_MAX_PARTY_SIZE') as HTMLInputElement).value).toBe('25');
    fireEvent.change(screen.getByLabelText('Buscar variable'), { target: { value: '' } });
    expect((screen.getByLabelText('Valor de UNKNOWN') as HTMLInputElement).value).toBe('keep');
    fireEvent.change(screen.getByLabelText('Opciones avanzadas'), { target: { value: 'EXPO_ACCESS_TOKEN' } });
    fireEvent.click(screen.getByText('Añadir opción avanzada'));
    expect(screen.getByLabelText('Valor de EXPO_ACCESS_TOKEN')).toBeTruthy();
    expect(screen.queryByLabelText('Valor de MESSAGE_MODEL')).toBeNull();
  });

});
