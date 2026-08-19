import { describe, expect, it } from 'vitest';

import { validateReservation } from '../src/lib/reservation-validation';
import type { ReservationInput } from '../src/types/api';

const valid: ReservationInput = {
  fecha: '2026-08-20', hora: '14:00', personas: 4, nombre: 'Ana', telefono: '600100100',
  ubicacion_id: '1', modo_asignacion: 'automatica', mesa_ids: [], notificar: false,
};

describe('reservation validation', () => {
  it('requires tables only for manual assignment', () => {
    expect(validateReservation(valid)).toBeNull();
    expect(validateReservation({ ...valid, modo_asignacion: 'manual' })).toContain('mesa');
    expect(validateReservation({ ...valid, modo_asignacion: 'manual', mesa_ids: [2] })).toBeNull();
  });

  it('rejects malformed time before calling the API', () => {
    expect(validateReservation({ ...valid, hora: '25:90' })).toContain('HH:MM');
  });

  it('rejects reservations whose local Madrid slot has already passed', () => {
    const now = new Date('2026-08-19T20:12:00Z');
    expect(validateReservation({ ...valid, fecha: '2026-08-19', hora: '22:00' }, now)).toContain(
      'ya ha pasado'
    );
    expect(validateReservation({ ...valid, fecha: '2026-08-19', hora: '22:30' }, now)).toBeNull();
  });
});
