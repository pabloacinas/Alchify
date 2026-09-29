export function validateMessagingEnvironment(env: Array<{ name: string; value: string }>): string | null {
  const values = new Map(env.map(({ name, value }) => [name.trim(), value.trim()]));
  const channel = values.get('MESSAGE_CHANNEL')?.toLowerCase();
  const chatbot = values.get('WHATSAPP_CHATBOT_ENABLED')?.toLowerCase() === 'true';
  const whatsapp = values.get('WHATSAPP_ENABLED')?.toLowerCase() === 'true';

  if (chatbot && !whatsapp) return 'WHATSAPP_CHATBOT_ENABLED=true requiere WHATSAPP_ENABLED=true.';
  if ((channel === 'whatsapp' || chatbot) && !values.get('TWILIO_WHATSAPP_FROM_NUMBER')) {
    return 'Configura TWILIO_WHATSAPP_FROM_NUMBER antes de activar el canal o chatbot de WhatsApp.';
  }
  return null;
}
