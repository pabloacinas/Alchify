export const CALL_STATUS: Record<string, string> = {
  en_curso: 'En curso',
  completada: 'Completada',
  error: 'Error',
  abandonada: 'Abandonada',
  transferida: 'Transferida',
};

export const CALL_STATUS_OPTIONS = Object.entries(CALL_STATUS).map(([value, label]) => ({ value, label }));

export const CALL_ECONOMICS_STATUS: Record<string, string> = {
  pending: 'Pendiente',
  partial: 'Parcial',
  provisional: 'Provisional',
  final: 'Final',
  error: 'Error',
};

export const COST_BASIS: Record<string, string> = {
  gross: 'Bruto',
  net: 'Neto',
};

export const ACCURACY: Record<string, string> = {
  provider_actual: 'Real (proveedor)',
  usage_calculated: 'Calculado por uso',
  allocated_estimate: 'Estimación asignada',
  billing_reconciled: 'Facturación conciliada',
  unknown: 'Desconocido',
};

export const PERIOD_TYPE: Record<string, string> = {
  opening: 'Apertura',
  kitchen: 'Cocina',
};

export const WEEKDAY_NAMES = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];

export const RESOURCE_TYPE: Record<string, string> = {
  system_prompt: 'Prompt del sistema',
  restaurant_instructions: 'Instrucciones del restaurante',
  context_document: 'Documento de contexto',
  greeting_audio: 'Audio de saludo',
};

export const DELIVERY_CHANNEL: Record<string, string> = {
  sms: 'SMS',
  whatsapp: 'WhatsApp',
};

export const DELIVERY_STATUS: Record<string, string> = {
  pending: 'Pendiente',
  retry: 'Reintento',
  sent: 'Enviado',
  dead: 'Fallido',
};

export const RESERVA_ESTADO: Record<string, string> = {
  pendiente: 'Pendiente',
  confirmada: 'Confirmada',
  cancelada: 'Cancelada',
  finalizada: 'Finalizada',
};

export const INCIDENT_SEVERITY: Record<string, 'error' | 'warning'> = {
  call_error: 'error',
  call_stuck: 'warning',
  economics_error: 'error',
  message_dead: 'error',
  message_retry: 'warning',
  push_dead: 'error',
};

export const INCIDENT_LABEL: Record<string, string> = {
  call_error: 'Llamada con error',
  call_stuck: 'Llamada atascada',
  economics_error: 'Error de costes',
  message_dead: 'Mensaje fallido',
  message_retry: 'Mensaje en reintento',
  push_dead: 'Push fallido',
};
