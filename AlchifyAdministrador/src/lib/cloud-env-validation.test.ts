import { describe, expect, it } from 'vitest';
import { validateMessagingEnvironment } from './cloud-env-validation';

describe('Cloud Run WhatsApp configuration', () => {
  it('rejects a WhatsApp channel without a sender before deployment', () => {
    expect(validateMessagingEnvironment([
      { name: 'MESSAGE_CHANNEL', value: 'whatsapp' },
      { name: 'WHATSAPP_ENABLED', value: 'true' },
    ])).toContain('TWILIO_WHATSAPP_FROM_NUMBER');
  });

  it('rejects an enabled chatbot when WhatsApp is disabled', () => {
    expect(validateMessagingEnvironment([
      { name: 'WHATSAPP_CHATBOT_ENABLED', value: 'true' },
      { name: 'WHATSAPP_ENABLED', value: 'false' },
      { name: 'TWILIO_WHATSAPP_FROM_NUMBER', value: '+34999999999' },
    ])).toContain('WHATSAPP_ENABLED=true');
  });

  it('accepts an active channel with a sender', () => {
    expect(validateMessagingEnvironment([
      { name: 'MESSAGE_CHANNEL', value: 'whatsapp' },
      { name: 'WHATSAPP_ENABLED', value: 'true' },
      { name: 'TWILIO_WHATSAPP_FROM_NUMBER', value: '+34999999999' },
    ])).toBeNull();
  });
});
