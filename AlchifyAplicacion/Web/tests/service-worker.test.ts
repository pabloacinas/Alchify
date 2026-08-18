import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

describe('web push service worker', () => {
  const source = readFileSync(new URL('../public/service-worker.js', import.meta.url), 'utf8');

  it('shows a notification and deep-links to the reservation', () => {
    expect(source).toContain("addEventListener('push'");
    expect(source).toContain('showNotification');
    expect(source).toContain('/reserva?id=');
  });

  it('focuses an existing window before opening another', () => {
    expect(source).toContain("addEventListener('notificationclick'");
    expect(source).toContain('existing.focus()');
    expect(source).toContain('clients.openWindow');
  });
});
