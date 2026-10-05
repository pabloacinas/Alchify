import { describe, expect, it } from 'vitest';

import { reservationInputFromDetail } from '../src/lib/reservation-input';
import type { Reservation } from '../src/types/api';

const reservation: Reservation = {
  id: 42,
  tipo: 'reserva',
  inicio: '2099-08-20T12:00:00Z',
  fin: '2099-08-20T13:30:00Z',
  fecha_local: '2099-08-20',
  hora_local: '14:00',
  personas: 4,
  nombre: 'Ana',
  telefono: '+34600100100',
  estado: 'confirmada',
  modo_asignacion: 'automatica',
  modo_servicio: 'complete',
  origen: 'aplicacion',
  finalizada_en: null,
  codigo_confirmacion: 'ABC123',
  creado_en: '2099-08-01T12:00:00Z',
  actualizado_en: '2099-08-01T12:00:00Z',
  ubicacion: { id: '1', nombre: 'Sala' },
  mesas: [{ pk: 7, id: 7, capacidad: 4, activa: true }],
  capacidad_asignada: 4,
  saldo_capacidad: 0,
  aviso_capacidad: false,
};

describe('reservationInputFromDetail', () => {
  it('preserves observations and normalizes legacy external assignment', () => {
    expect(reservationInputFromDetail({ ...reservation, observaciones: 'Trona', modo_asignacion: 'externa' })).toMatchObject({ observaciones: 'Trona', modo_asignacion: 'automatica', mesa_pks: [] });
    expect(reservationInputFromDetail(reservation).observaciones).toBeNull();
  });
  it('does not resubmit backend-assigned tables for automatic reservations', () => {
    expect(reservationInputFromDetail(reservation)).toMatchObject({
      modo_asignacion: 'automatica',
      mesa_pks: [],
    });
  });

  it('preserves explicitly selected tables for manual reservations', () => {
    expect(reservationInputFromDetail({ ...reservation, modo_asignacion: 'manual' })).toMatchObject({
      modo_asignacion: 'manual',
      mesa_pks: [7],
    });
  });
});
