export const BILLING_COMPONENTS = [
  {
    code: 'voice',
    label: 'Voz',
    defaultName: 'Atención telefónica IA',
    unitLabel: 'minutos',
    isAddon: false,
    meters: [{ code: 'voice_minutes', label: 'Minutos de voz' }],
  },
  {
    code: 'sms',
    label: 'SMS',
    defaultName: 'Add-on SMS',
    unitLabel: 'SMS',
    isAddon: true,
    meters: [{ code: 'sms_messages', label: 'Mensajes SMS' }],
  },
  {
    code: 'whatsapp',
    label: 'WhatsApp',
    defaultName: 'Add-on WhatsApp',
    unitLabel: 'mensajes',
    isAddon: true,
    meters: [{ code: 'whatsapp_messages', label: 'Mensajes de WhatsApp' }],
  },
  {
    code: 'whatsapp-ai',
    label: 'Asistente WhatsApp IA',
    defaultName: 'Asistente WhatsApp IA',
    unitLabel: 'mensajes',
    isAddon: true,
    meters: [
      { code: 'whatsapp_messages', label: 'Mensajes de WhatsApp (pool compartido)' },
      { code: 'whatsapp_chatbot_messages', label: 'Interacciones del asistente IA' },
    ],
  },
] as const;

export const BILLING_COMPONENT_CODES = ['voice', 'sms', 'whatsapp', 'whatsapp-ai'] as const;
export const BILLING_METER_CODES = ['voice_minutes', 'sms_messages', 'whatsapp_messages', 'whatsapp_chatbot_messages'] as const;
export const BILLING_CURRENCIES = ['EUR', 'GBP', 'USD'] as const;

export const BILLING_USAGE_SOURCES = [
  { code: 'manual', label: 'Ajuste manual' },
  { code: 'demo', label: 'Datos de demostración' },
  { code: 'twilio-voice', label: 'Twilio · voz' },
  { code: 'twilio-sms', label: 'Twilio · SMS' },
  { code: 'twilio-whatsapp', label: 'Twilio · WhatsApp' },
  { code: 'twilio-whatsapp-chatbot', label: 'Twilio · chatbot de WhatsApp' },
] as const;

export function billingComponent(code: string) {
  return BILLING_COMPONENTS.find((component) => component.code === code);
}

export function meterIsValidForComponent(componentCode: string, meterCode: string) {
  return billingComponent(componentCode)?.meters.some((meter) => meter.code === meterCode) ?? false;
}
