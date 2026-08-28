import type { ReservationInput } from '@/types/api';
import { isReservationTimeInPast } from './dates';
import { isScheduleClosedDay, isScheduleServiceTime } from './restaurant-schedule';
import type { RestaurantSchedule } from '@/types/api';

export function validateReservation(
  input: ReservationInput,
  scheduleOrNow: RestaurantSchedule | Date | null = null,
  providedNow = new Date(),
): string | null {
  const schedule = scheduleOrNow instanceof Date ? null : scheduleOrNow;
  const now = scheduleOrNow instanceof Date ? scheduleOrNow : providedNow;
  if (!input.nombre.trim() || !input.telefono.trim()) return 'Nombre y teléfono son obligatorios.';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(input.fecha)) return 'La fecha debe tener formato AAAA-MM-DD.';
  if (isScheduleClosedDay(schedule, input.fecha)) return 'El local está cerrado ese día.';
  if (!input.hora) return 'Selecciona una hora para la reserva.';
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(input.hora)) return 'La hora debe tener formato HH:MM.';
  if (!isScheduleServiceTime(schedule, input.fecha, input.hora)) {
    return 'La hora debe estar dentro del horario del restaurante.';
  }
  if (isReservationTimeInPast(input.fecha, input.hora, now)) {
    return 'No se puede guardar una reserva cuya fecha u hora ya ha pasado.';
  }
  if (input.personas < 1) return 'Debe haber al menos un comensal.';
  if (input.modo_asignacion === 'manual' && !input.mesa_ids.length) return 'Selecciona al menos una mesa.';
  return null;
}
