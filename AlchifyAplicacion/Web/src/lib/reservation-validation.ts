import type { ReservationInput } from '@/types/api';

export function validateReservation(input: ReservationInput): string | null {
  if (!input.nombre.trim() || !input.telefono.trim()) return 'Nombre y teléfono son obligatorios.';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(input.fecha)) return 'La fecha debe tener formato AAAA-MM-DD.';
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(input.hora)) return 'La hora debe tener formato HH:MM.';
  if (input.personas < 1) return 'Debe haber al menos un comensal.';
  if (input.modo_asignacion === 'manual' && !input.mesa_ids.length) return 'Selecciona al menos una mesa.';
  return null;
}

