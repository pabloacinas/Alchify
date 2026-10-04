import { expect, it } from 'vitest';
import { parseConversation } from './log-parser';

it('preserves UTC offsets and identifies timestamped conversation roles', () => {
  expect(parseConversation('[2026-10-04T14:00:00.123Z] Usuario: Hola\n[2026-10-04T14:00:01.000Z] Asistente: Buenas')).toEqual([
    { role: 'client', text: 'Hola', timestamp: '2026-10-04T14:00:00.123Z' },
    { role: 'assistant', text: 'Buenas', timestamp: '2026-10-04T14:00:01.000Z' },
  ]);
});

it('keeps legacy wall-clock timestamps without inventing a date or offset', () => {
  expect(parseConversation('[16:00:00] Usuario: Hola')[0]).toEqual({ role: 'client', text: 'Hola', timestamp: '16:00:00' });
});
