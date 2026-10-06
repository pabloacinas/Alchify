import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { describe, expect, it } from 'vitest';

describe('web push service worker', () => {
  const source = readFileSync(new URL('../public/service-worker.js', import.meta.url), 'utf8');

  it('shows a notification and deep-links to the reservation', () => {
    expect(source).toContain("addEventListener('push'");
    expect(source).toContain('showNotification');
    const listeners: Record<string, (event: unknown) => void> = {};
    const shown: string[] = [];
    runInNewContext(source, { self: {
      addEventListener: (name: string, listener: (event: unknown) => void) => { listeners[name] = listener; },
      registration: { showNotification: (_title: string, options: { data: { url: string } }) => { shown.push(options.data.url); } },
    } });
    for (const data of [
      { reserva_id: 42, event_type: 'alta' },
      { reserva_id: 43, event_type: 'modificacion', pendiente: true },
      { reserva_id: 44, event_type: 'aceptacion' },
    ]) {
      listeners.push({ data: { json: () => ({ data }) }, waitUntil: () => {} });
    }
    expect(shown).toEqual(['/reserva?id=42&from=notificaciones', '/reserva?id=43&from=notificaciones', '/reserva?id=44&from=notificaciones']);
  });

  it('focuses an existing window before opening another', () => {
    expect(source).toContain("addEventListener('notificationclick'");
    expect(source).toContain('existing.focus()');
    expect(source).toContain('clients.openWindow');
  });
});
