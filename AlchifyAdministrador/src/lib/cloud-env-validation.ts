export function validateCloudRunEnvironment(env: Array<{ name: string; value: string }>): string | null {
  const values = new Map(env.map(({ name, value }) => [name.trim(), value.trim()]));
  const mode = values.get('ALCHIFY_MODE')?.toLowerCase();
  if (mode !== undefined && !['complete', 'integrated'].includes(mode)) return 'ALCHIFY_MODE debe ser complete o integrated.';
  for (const [name, value] of values) {
    if (name.startsWith('ORDERS_') && name !== 'ORDERS_MIN_TOTAL_EUR' && !['true', 'false'].includes(value.toLowerCase())) return `${name} debe ser true o false.`;
    if (name.startsWith('TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_') && value && !/^HX[0-9a-fA-F]{32}$/.test(value)) return `${name} debe ser un Content SID HX válido.`;
  }
  const minimum = values.get('ORDERS_MIN_TOTAL_EUR');
  if (minimum && (!/^[0-9]+(?:\.[0-9]{1,2})?$/.test(minimum) || Number(minimum) > 21474836.47)) return 'ORDERS_MIN_TOTAL_EUR debe ser un importe no negativo con hasta dos decimales.';
  const channel = values.get('MESSAGE_CHANNEL')?.toLowerCase();
  const chatbot = values.get('WHATSAPP_CHATBOT_ENABLED')?.toLowerCase() === 'true';
  const whatsapp = values.get('WHATSAPP_ENABLED')?.toLowerCase() === 'true';
  const transferFlag = values.get('CALL_TRANSFER_ENABLED')?.toLowerCase();
  const destination = values.get('TWILIO_TRANSFER_PHONE_NUMBER');
  const callerId = values.get('TRANSFER_CALLER_ID');
  const phonePattern = /^\+[1-9][0-9]{6,14}$/;
  const partySize = values.get('ASSISTANT_MAX_PARTY_SIZE');
  if (partySize && !/^\d+$/.test(partySize)) return 'ASSISTANT_MAX_PARTY_SIZE debe ser un entero no negativo; 0 o vacío desactiva el límite.';
  const bookingNotice = values.get('MIN_BOOKING_NOTICE_MINUTES');
  if (bookingNotice && !/^[0-9]+$/.test(bookingNotice)) return 'MIN_BOOKING_NOTICE_MINUTES debe ser un entero no negativo; 0 o vacío desactiva la restricción.';
  const reservationConfirmation = values.get('RESERVATIONS_REQUIRE_CONFIRMATION')?.toLowerCase();
  if (reservationConfirmation !== undefined && !['true', 'false'].includes(reservationConfirmation)) return 'RESERVATIONS_REQUIRE_CONFIRMATION debe ser true o false.';

  if (transferFlag && !['true', 'false'].includes(transferFlag)) return 'CALL_TRANSFER_ENABLED debe ser true o false.';
  if (transferFlag === 'true' && !destination) {
    return 'Configura TWILIO_TRANSFER_PHONE_NUMBER antes de activar la transferencia. TRANSFER_CALLER_ID no es el destino.';
  }
  if (destination && !phonePattern.test(destination)) return 'TWILIO_TRANSFER_PHONE_NUMBER debe ser un teléfono internacional completo, por ejemplo +34900111222.';
  if (callerId && !phonePattern.test(callerId)) return 'TRANSFER_CALLER_ID debe estar vacío o contener un teléfono internacional completo.';
  if (destination && destination === values.get('TWILIO_SMS_FROM_NUMBER')) return 'El destino de transferencia no puede ser el número de entrada del asistente.';

  if (channel === 'whatsapp' && whatsapp) {
    for (const [mode, prefix, final] of [['PICKUP', 'RECOGIDA', 'LISTO'], ['DELIVERY', 'DOMICILIO', 'ENVIADO']]) {
      if (values.get(`ORDERS_${mode}_ENABLED`) !== 'true') continue;
      const events: string[] = [];
      if (values.get(`ORDERS_${mode}_DECISION_MESSAGE_ENABLED`) !== 'false') events.push('ACEPTADO', 'RECHAZADO');
      if (values.get(`ORDERS_${mode}_${mode === 'PICKUP' ? 'READY' : 'DISPATCHED'}_MESSAGE_ENABLED`) !== 'false') events.push(final);
      for (const event of events) {
        const name = `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_${prefix}_${event}`;
        if (!/^HX[0-9a-fA-F]{32}$/.test(values.get(name) || '')) return `${name} requiere una plantilla aprobada para activar estos avisos.`;
      }
    }
  }
  if (chatbot && !whatsapp) return 'WHATSAPP_CHATBOT_ENABLED=true requiere WHATSAPP_ENABLED=true.';
  if ((channel === 'whatsapp' || chatbot) && !values.get('TWILIO_WHATSAPP_FROM_NUMBER')) {
    return 'Configura TWILIO_WHATSAPP_FROM_NUMBER antes de activar el canal o chatbot de WhatsApp.';
  }
  return null;
}

export function telephonyEnvironmentSnapshot(env: Array<{ name: string; value: string }>): Record<string, string | null> {
  const values = new Map(env.map(({ name, value }) => [name, value]));
  const names = [
    'CALL_TRANSFER_ENABLED', 'TWILIO_TRANSFER_PHONE_NUMBER', 'TRANSFER_CALLER_ID',
    'GEMINI_LIVE_PROVIDER', 'GEMINI_LIVE_MODEL', 'GEMINI_LIVE_LOCATION', 'GEMINI_LIVE_VOICE',
    'SALUDO_GRABACION', 'LIVE_RESPONSE_TIMEOUT_SECONDS', 'LIVE_UNINTELLIGIBLE_TIMEOUT_SECONDS',
  ];
  return Object.fromEntries(names.map((name) => {
    const value = values.get(name) ?? null;
    return [name, value && ['TWILIO_TRANSFER_PHONE_NUMBER', 'TRANSFER_CALLER_ID'].includes(name) ? `***${value.slice(-3)}` : value];
  }));
}
