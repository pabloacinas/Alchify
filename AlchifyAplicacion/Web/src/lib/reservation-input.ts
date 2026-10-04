import type { Reservation, ReservationInput } from '@/types/api';

/**
 * Builds the editable request from a persisted reservation.
 *
 * Tables returned for automatic assignments are the backend's result, not a
 * manual selection. They must not be submitted alongside `automatica`.
 */
export function reservationInputFromDetail(detail: Reservation): ReservationInput {
  return {
    fecha: detail.fecha_local,
    hora: detail.hora_local,
    personas: detail.personas,
    nombre: detail.nombre,
    telefono: detail.telefono,
    ubicacion_id: detail.ubicacion.id,
    modo_asignacion: detail.modo_asignacion,
    mesa_pks: detail.modo_asignacion === 'manual' ? detail.mesas.map((table) => table.pk) : [],
    // Al guardar una modificación, se reenvía el comprobante actualizado
    // mediante la misma plantilla de WhatsApp que la reserva inicial.
    notificar: true,
  };
}
