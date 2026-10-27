export type ServiceMode = 'complete' | 'integrated';
export type SettingsInfo = {
  restaurant: RestaurantSettings;
  reservation_duration_locked: boolean;
  assistant: AssistantSettings;
};
export type AssistantSettings = { voice: string; greeting_mode: 'dynamic' | 'prerecorded'; transfer_phone: string | null; transfer_enabled: boolean };
export type RestaurantSettings = { name: string; timezone: string; contact_email: string; reservation_duration_minutes: number; max_party_size: number };
export type ContextDocument = {
  id: number;
  name: string;
  object_path: string;
  content_type: string;
  enabled: boolean;
  required: boolean;
  editable: boolean;
};
export type ContextDocumentDetail = ContextDocument & { content: string; version: string };
export type MenuTranscription = { content: string; warnings: string[] };
export type ReservationStatus = 'pendiente' | 'confirmada' | 'cancelada' | 'finalizada';
export type AssignmentMode = 'automatica' | 'manual' | 'externa';

export type AppUser = {
  id: number;
  username: string;
  active: boolean;
  avatar_base64?: string | null;
  service_mode: ServiceMode;
  reservas_requieren_confirmacion?: boolean;
  capabilities: {
    pedidos?: boolean;
    requests: boolean;
    reservations: boolean;
    tables: boolean;
    availability: boolean;
    analytics: boolean;
  };
};

export type Table = { pk: number; id: number; capacidad: number; activa: boolean; ubicacion_id?: string };
export type Location = { id: string; nombre: string; mesas: Table[] };

export type FloorChair = { id: number; x: number; y: number };
export type FloorPosition = { pk: number; x: number; y: number; rotacion?: number; sillas?: FloorChair[] | null };
export type FloorPlan = {
  ubicacion_id: string;
  version: number;
  ancho: number;
  alto: number;
  posiciones: FloorPosition[];
  tiene_fondo: boolean;
  fondo_ancho?: number | null;
  fondo_alto?: number | null;
  fondo_x?: number;
  fondo_y?: number;
};
export type FloorPlanInput = Pick<FloorPlan, 'version' | 'ancho' | 'alto' | 'posiciones' | 'fondo_ancho' | 'fondo_alto' | 'fondo_x' | 'fondo_y'> & { quitar_fondo: boolean };
export type TableInput = { id: number; capacidad: number; ubicacion_id: string };

export type Reservation = {
  id: number;
  tipo: 'reserva' | 'ocupacion_manual';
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
  confirmacion_manual?: boolean;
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
  mesa_pks: number[];
  observaciones?: string | null;
  notificar: boolean;
};

export type TableAvailability = Table & {
  sillas_ocupadas?: number;
  disponible: boolean;
  ocupada_en_hora_consultada: boolean;
  conflicto: null | {
    reserva_id: number;
    tipo: 'reserva' | 'ocupacion_manual';
    nombre: string;
    telefono: string;
    inicio: string;
    fin: string;
    personas: number;
    codigo_confirmacion: string;
  };
};

export type NotificationKind = 'reserva' | 'pedido';

export type NotificationItem = {
  id: number;
  reserva_id: number | null;
  tipo: 'alta' | 'modificacion' | 'cancelacion' | 'solicitud' | 'aceptacion' | 'rechazo' | 'enviado' | 'listo_para_recoger';
  pedido_id?: number | null;
  tipo_gestion?: NotificationKind;
  entidad_actual?: { tipo: 'reserva' | 'pedido'; id: number; estado: string; modalidad?: 'recogida' | 'domicilio' | null; version: number | string; acciones: string[] } | null;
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
    next_charge_on: string | null;
    status: 'active' | 'cancellation_scheduled' | 'cancelled' | 'inactive';
    payment_provider: string;
    payment_status: string | null;
    cancellation_effective_at: string | null;
    period_start: string | null;
    period_end: string | null;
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
  next_charge_on: string | null;
  status: string;
  cancellation_effective_at: string | null;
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

export type AnalyticsPeriod = 'hoy' | 'semana' | 'mes';

export type AnalyticsResponse = {
  periodo: AnalyticsPeriod;
  offset: number;
  timezone: string;
  desde: string;
  hasta: string;
  etiqueta: string;
  actividad: {
    reservas_recibidas: number;
    personas_recibidas: number;
    cancelaciones: number;
    modificaciones: number;
    reservas_alchify: number;
    canales: { origen: string; reservas: number; personas: number }[];
  };
  comparacion: {
    reservas_recibidas: number | null;
    personas_recibidas: number | null;
    cancelaciones: number | null;
    llamadas: number | null;
    reservas_alchify: number | null;
  };
  servicio: {
    reservas_programadas: number;
    personas_programadas: number;
    tamano_medio_grupo: number;
    clientes_distintos: number;
    clientes_recurrentes: number;
    dia_punta: { fecha: string; reservas: number; personas: number } | null;
    hora_punta: { hora: string; reservas: number; personas: number } | null;
    evolucion: { clave: string; etiqueta: string; reservas: number; personas: number }[];
    zonas: { ubicacion_id: string; nombre: string; reservas: number; personas: number }[];
  };
  llamadas: {
    total: number;
    total_anterior: number;
    minutos_atendidos: number;
    duracion_media_segundos: number;
    reservas_creadas: number;
    modificaciones: number;
    cancelaciones: number;
    transferidas: number;
    fuera_de_horario: number;
    conversion_reserva: number;
    estados: { estado: string; total: number }[];
  };
  insights: string[];
};

export type ProductoPedido = { id: number; nombre: string; descripcion: string; aliases: string[]; precio_centimos: number; activo: boolean; disponible_para_pedidos: boolean; version: number };

export type Pedido = {
  id: number; referencia: string; modalidad: 'recogida' | 'domicilio'; nombre: string; telefono: string;
  direccion: { via_numero: string; localidad: string; codigo_postal: string; piso_puerta: string; indicaciones: string } | null;
  forma_pago: 'efectivo' | 'tarjeta'; total_centimos: number; estado: string; revision_manual: boolean;
  version: number; origen: string; creado_en: string; acciones: string[];
  lineas: { producto_id: number; nombre: string; cantidad: number; precio_centimos: number; importe_centimos: number; notas: string }[];
};
