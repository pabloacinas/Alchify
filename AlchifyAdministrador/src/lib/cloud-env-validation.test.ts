import { describe, expect, it } from 'vitest';
import { telephonyEnvironmentSnapshot, validateCloudRunEnvironment } from './cloud-env-validation';

describe('Cloud Run WhatsApp configuration', () => {
  it('rejects a WhatsApp channel without a sender before deployment', () => {
    expect(validateCloudRunEnvironment([
      { name: 'MESSAGE_CHANNEL', value: 'whatsapp' },
      { name: 'WHATSAPP_ENABLED', value: 'true' },
    ])).toContain('TWILIO_WHATSAPP_FROM_NUMBER');
  });

  it('rejects an enabled chatbot when WhatsApp is disabled', () => {
    expect(validateCloudRunEnvironment([
      { name: 'WHATSAPP_CHATBOT_ENABLED', value: 'true' },
      { name: 'WHATSAPP_ENABLED', value: 'false' },
      { name: 'TWILIO_WHATSAPP_FROM_NUMBER', value: '+34999999999' },
    ])).toContain('WHATSAPP_ENABLED=true');
  });

  it('accepts an active channel with a sender', () => {
    expect(validateCloudRunEnvironment([
      { name: 'MESSAGE_CHANNEL', value: 'whatsapp' },
      { name: 'WHATSAPP_ENABLED', value: 'true' },
      { name: 'TWILIO_WHATSAPP_FROM_NUMBER', value: '+34999999999' },
    ])).toBeNull();
  });
});

describe('Cloud Run transfer configuration', () => {
  it('rejects the demo mistake: caller ID filled instead of destination', () => {
    expect(validateCloudRunEnvironment([
      { name: 'CALL_TRANSFER_ENABLED', value: 'true' },
      { name: 'TRANSFER_CALLER_ID', value: '+34900111222' },
      { name: 'TWILIO_TRANSFER_PHONE_NUMBER', value: '' },
    ])).toContain('TRANSFER_CALLER_ID no es el destino');
  });

  it('rejects incomplete numbers even with transfer disabled', () => {
    expect(validateCloudRunEnvironment([
      { name: 'CALL_TRANSFER_ENABLED', value: 'false' },
      { name: 'TWILIO_TRANSFER_PHONE_NUMBER', value: '+34' },
    ])).toContain('completo');
  });

  it('accepts disabled transfer without a destination', () => {
    expect(validateCloudRunEnvironment([
      { name: 'CALL_TRANSFER_ENABLED', value: 'false' },
      { name: 'TWILIO_TRANSFER_PHONE_NUMBER', value: '' },
      { name: 'TRANSFER_CALLER_ID', value: '' },
    ])).toBeNull();
  });

  it('accepts enabled transfer with a destination and default caller ID', () => {
    expect(validateCloudRunEnvironment([
      { name: 'CALL_TRANSFER_ENABLED', value: 'true' },
      { name: 'TWILIO_TRANSFER_PHONE_NUMBER', value: '+34900111222' },
      { name: 'TRANSFER_CALLER_ID', value: '' },
    ])).toBeNull();
  });

  it('rejects transfer loops, malformed caller ID and ambiguous enable flags', () => {
    expect(validateCloudRunEnvironment([
      { name: 'TWILIO_TRANSFER_PHONE_NUMBER', value: '+34900111222' },
      { name: 'TWILIO_SMS_FROM_NUMBER', value: '+34900111222' },
    ])).toContain('entrada');
    expect(validateCloudRunEnvironment([{ name: 'TRANSFER_CALLER_ID', value: '900111222' }])).toContain('TRANSFER_CALLER_ID');
    expect(validateCloudRunEnvironment([{ name: 'CALL_TRANSFER_ENABLED', value: 'yes' }])).toContain('true o false');
  });
});


describe('Telephony audit snapshot', () => {
  it('records the relevant before/after values while excluding secrets and masking numbers', () => {
    const snapshot = telephonyEnvironmentSnapshot([
      { name: 'CALL_TRANSFER_ENABLED', value: 'true' },
      { name: 'TWILIO_TRANSFER_PHONE_NUMBER', value: '+34900111222' },
      { name: 'TRANSFER_CALLER_ID', value: '' },
      { name: 'TWILIO_AUTH_TOKEN', value: 'private-token' },
      { name: 'DB_PASSWORD', value: 'private-password' },
    ]);
    expect(snapshot.CALL_TRANSFER_ENABLED).toBe('true');
    expect(snapshot.TWILIO_TRANSFER_PHONE_NUMBER).toBe('***222');
    expect(snapshot.TRANSFER_CALLER_ID).toBe('');
    expect(snapshot.GEMINI_LIVE_MODEL).toBeNull();
    expect(JSON.stringify(snapshot)).not.toContain('private');
    expect(JSON.stringify(snapshot)).not.toContain('+34900111222');
  });
});
