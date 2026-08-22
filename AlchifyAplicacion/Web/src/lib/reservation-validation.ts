import type { ReservationInput } from '@/types/api';
import { isClosedDay, isReservationServiceTime, isReservationTimeInPast } from './dates';

export function validateReservation(input: ReservationInput, now = new Date()): string | null {
  if (!input.nombre.trim() || !input.telefono.trim()) return 'Nombre y teléfono son obligatorios.';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(input.fecha)) return 'La fecha debe tener formato AAAA-MM-DD.';
  if (isClosedDay(input.fecha)) return 'El local está cerrado ese día.';
  if (!input.hora) return 'Selecciona una hora para la reserva.';
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(input.hora)) return 'La hora debe tener formato HH:MM.';
  if (!isReservationServiceTime(input.hora)) {
    return 'La hora debe estar dentro del horario de comida (13:00–15:30) o cena (20:30–23:00).';
  }
  if (isReservationTimeInPast(input.fecha, input.hora, now)) {
    return 'No se puede guardar una reserva cuya fecha u hora ya ha pasado.';
  }
  if (input.personas < 1) return 'Debe haber al menos un comensal.';
  if (input.modo_asignacion === 'manual' && !input.mesa_ids.length) return 'Selecciona al menos una mesa.';
  return null;
}
