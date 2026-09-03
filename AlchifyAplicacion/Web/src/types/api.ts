export type ServiceMode = 'basic' | 'complete' | 'integrated';
export type ReservationStatus = 'pendiente' | 'confirmada' | 'cancelada' | 'finalizada';
export type AssignmentMode = 'automatica' | 'manual' | 'externa';

export type AppUser = {
  id: number;
  username: string;
  active: boolean;
  avatar_base64?: string | null;
  service_mode: ServiceMode;
  capabilities: {
    requests: boolean;
    reservations: boolean;
    tables: boolean;
    availability: boolean;
  };
};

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
  modo_servicio: ServiceMode;
  origen: 'aplicacion' | 'voz' | 'asistente_textual' | 'whatsapp';
  finalizada_en: string | null;
  codigo_confirmacion: string | null;
  observaciones?: string | null;
  decidida_en?: string | null;
  decidida_por_usuario_id?: number | null;
  motivo_decision?: string | null;
  creado_en: string;
  actualizado_en: string;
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

export type RequestUpdate = Partial<Pick<
  Reservation,
  'personas' | 'nombre' | 'telefono' | 'observaciones'
>> & {
  fecha?: string;
  hora?: string;
  ubicacion_id?: string;
};

export type NotificationItem = {
  id: number;
  reserva_id: number | null;
  tipo: 'alta' | 'modificacion' | 'cancelacion' | 'solicitud' | 'aceptacion' | 'rechazo';
  origen: 'aplicacion' | 'voz' | 'asistente_textual' | 'whatsapp';
  datos: Record<string, unknown>;
  creada_en: string;
  leida: boolean;
  leida_en: string | null;
};

export type ApiErrorBody = { code: string; message: string; details?: unknown };

export type RestaurantSchedule = {
  timezone: string;
  reservation_duration_minutes: number;
  periods: { weekday: number; period_type: 'opening' | 'kitchen'; start_time: string; end_time: string }[];
  exceptions: { service_date: string; period_type: 'opening' | 'kitchen'; closed: boolean; start_time: string | null; end_time: string | null }[];
};

export type BillingMember = {
  restaurant_id: string;
  name: string;
};

export type BillingPlanComponent = {
  code: string;
  name: string;
  description: string | null;
  fixed_fee: number;
  meter_code: string | null;
  included_units: number;
  unit_label: string | null;
  overage_unit_price: number;
  is_addon: boolean;
};

export type BillingPlan = {
  informational_only: boolean;
  subscription: {
    id: number;
    display_name: string;
    starts_on: string;
    billing_interval_months: number;
    cycle_start: string;
    cycle_end: string;
    next_charge_on: string;
    shared_pool: boolean;
    members: BillingMember[];
  };
  plan: {
    id: string;
    name: string;
    description: string | null;
    currency: string;
    monthly_fixed_amount: number;
    cycle_fixed_amount: number;
    components: BillingPlanComponent[];
  };
};

export type BillingMeter = {
  code: string;
  name: string;
  unit_label: string;
  used: number;
  included: number;
  remaining: number;
  overage: number;
  overage_unit_price: number;
  overage_amount: number;
  percentage: number;
};

export type BillingConsumption = {
  informational_only: boolean;
  display_name: string;
  currency: string;
  cycle_start: string;
  cycle_end: string;
  next_charge_on: string;
  billing_interval_months: number;
  shared_pool: boolean;
  fixed_amount: number;
  variable_amount: number;
  current_total: number;
  meters: BillingMeter[];
  members: {
    restaurant_id: string;
    name: string;
    usage: Record<string, number>;
  }[];
};
