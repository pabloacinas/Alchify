// @vitest-environment jsdom
import { act } from 'react';
import { hydrateRoot } from 'react-dom/client';
import { renderToString } from 'react-dom/server';
import { afterEach, expect, it, vi } from 'vitest';
import { DeviceDateTime } from './device-date-time';

afterEach(() => { vi.unstubAllEnvs(); });

it('keeps SSR deterministic and displays the device zone after hydration', async () => {
  vi.stubEnv('TZ', 'UTC');
  const node = <DeviceDateTime value="2026-10-04T14:00:00Z" />;
  const container = document.createElement('div');
  container.innerHTML = renderToString(node);
  expect(container.textContent).toContain('14:00');
  vi.stubEnv('TZ', 'America/New_York');
  const error = vi.fn();
  let root: ReturnType<typeof hydrateRoot>;
  await act(async () => { root = hydrateRoot(container, node, { onRecoverableError: error }); });
  expect(container.textContent).toContain('10:00');
  expect(error).not.toHaveBeenCalled();
  await act(async () => { root.unmount(); });
});
