export type ReservationStatus = 'confirmada' | 'cancelada' | 'finalizada';
export type AssignmentMode = 'automatica' | 'manual';

export type Table = { id: number; capacidad: number; activa: boolean; ubicacion_id?: string };
export type Location = { id: string; nombre: string; mesas: Table[] };
export type TableInput = { id: number; capacidad: number; ubicacion_id: string };

export type Reservation = {
  id: number;
  inicio: string;
  fin: string;
  fecha_local: string;
  hora_local: string;
  personas: number;
  nombre: string;
  telefono: string;
  estado: ReservationStatus;
  modo_asignacion: AssignmentMode;
  origen: 'aplicacion' | 'voz' | 'asistente_textual' | 'whatsapp';
  finalizada_en: string | null;
  codigo_confirmacion: string;
  ubicacion: { id: string; nombre: string };
  mesas: Table[];
  capacidad_asignada: number;
  saldo_capacidad: number;
  aviso_capacidad: boolean;
  aviso_cliente?: { solicitado: boolean; aceptado: boolean; canal: string | null; error: string | null } | null;
};

export type ReservationInput = {
  fecha: string;
  hora: string;
  personas: number;
  nombre: string;
  telefono: string;
  ubicacion_id: string;
  modo_asignacion: AssignmentMode;
  mesa_ids: number[];
  notificar: boolean;
};

export type TableAvailability = Table & {
  disponible: boolean;
  ocupada_en_hora_consultada: boolean;
  conflicto: null | {
    reserva_id: number;
    nombre: string;
    telefono: string;
    inicio: string;
    fin: string;
    personas: number;
    codigo_confirmacion: string;
  };
};

export type NotificationItem = {
  id: number;
  reserva_id: number | null;
  tipo: 'alta' | 'modificacion' | 'cancelacion';
  origen: 'aplicacion' | 'voz' | 'asistente_textual' | 'whatsapp';
  datos: Record<string, unknown>;
  creada_en: string;
  leida: boolean;
  leida_en: string | null;
};

export type ApiErrorBody = { code: string; message: string; details?: unknown };

export type RestaurantSchedule = {
  timezone: string;
  periods: { weekday: number; period_type: 'opening' | 'kitchen'; start_time: string; end_time: string }[];
  exceptions: { service_date: string; period_type: 'opening' | 'kitchen'; closed: boolean; start_time: string | null; end_time: string | null }[];
};

