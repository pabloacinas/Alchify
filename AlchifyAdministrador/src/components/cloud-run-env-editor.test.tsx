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
    fireEvent.click(screen.getByText('Actualizar desde Google Cloud'));
    await waitFor(() => expect(actions.refreshCloudRunEnvironmentAction).toHaveBeenCalledWith(service.name));
    expect(confirm).not.toHaveBeenCalled();
    expect((screen.getByLabelText('Valor de ASSISTANT_MAX_PARTY_SIZE') as HTMLInputElement).value).toBe('20');
  });
});
