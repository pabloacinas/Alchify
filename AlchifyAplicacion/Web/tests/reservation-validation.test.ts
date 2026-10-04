import { describe, expect, it } from 'vitest';

import { validateReservation } from '../src/lib/reservation-validation';
import type { ReservationInput, RestaurantSchedule } from '../src/types/api';

const schedule: RestaurantSchedule = {
  timezone: 'Europe/Madrid',
  reservation_duration_minutes: 90,
  periods: Array.from({ length: 7 }, (_, weekday) => [
    { weekday, period_type: 'kitchen' as const, start_time: '13:00', end_time: '15:30' },
    { weekday, period_type: 'kitchen' as const, start_time: '20:30', end_time: '23:00' },
  ]).flat(),
  exceptions: [{ service_date: '2026-08-27', period_type: 'kitchen', closed: true, start_time: null, end_time: null }],
};

const valid: ReservationInput = {
  fecha: '2099-08-20', hora: '14:00', personas: 4, nombre: 'Ana', telefono: '600100100',
  ubicacion_id: '1', modo_asignacion: 'automatica', mesa_pks: [], notificar: false,
};

describe('reservation validation', () => {
  it('requires tables only for manual assignment', () => {
    expect(validateReservation(valid, schedule)).toBeNull();
    expect(validateReservation({ ...valid, modo_asignacion: 'manual' }, schedule)).toContain('mesa');
    expect(validateReservation({ ...valid, modo_asignacion: 'manual', mesa_pks: [2] }, schedule)).toBeNull();
  });

  it('rejects malformed time before calling the API', () => {
    expect(validateReservation({ ...valid, hora: '25:90' }, schedule)).toContain('HH:MM');
  });

  it('accepts custom minutes only inside the meal and dinner service windows', () => {
    expect(validateReservation({ ...valid, hora: '14:17' }, schedule)).toBeNull();
    expect(validateReservation({ ...valid, hora: '20:42' }, schedule)).toBeNull();
    expect(validateReservation({ ...valid, hora: '18:00' }, schedule)).toContain('horario del restaurante');
    expect(validateReservation({ ...valid, hora: '23:01' }, schedule)).toContain('horario del restaurante');
  });

  it('rejects reservations whose local Madrid slot has already passed', () => {
    const now = new Date('2026-08-19T20:12:00Z');
    expect(validateReservation({ ...valid, fecha: '2026-08-19', hora: '22:00' }, schedule, now)).toContain(
      'ya ha pasado'
    );
    expect(validateReservation({ ...valid, fecha: '2026-08-19', hora: '22:30' }, schedule, now)).toBeNull();
  });

  it('requires an explicit time because there is no default slot', () => {
    expect(validateReservation({ ...valid, hora: '' }, schedule)).toContain('Selecciona una hora');
  });

  it('rejects dates when the restaurant is closed', () => {
    // La excepción prevalece sobre el horario semanal.
    expect(validateReservation({ ...valid, fecha: '2026-08-27' }, schedule)).toContain('cerrado');
  });
});
