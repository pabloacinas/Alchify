import { describe, expect, it } from 'vitest';
import { completeBackendEnvironment, variableMetadata } from './environment-catalog';
import { validateCloudRunEnvironment } from './cloud-env-validation';

it('keeps pedidos policies in their environment group and validates money and templates', () => {
  expect(variableMetadata('ORDERS_PICKUP_ENABLED')).toMatchObject({ group: 'Pedidos', defaultValue: 'false' });
  expect(variableMetadata('ORDERS_DELIVERY_REQUIRE_CONFIRMATION')).toMatchObject({ group: 'Pedidos', defaultValue: 'true' });
  for (const value of ['NaN', '-1', '1e2', '1.001', '2,50']) expect(validateCloudRunEnvironment([{ name: 'ORDERS_MIN_TOTAL_EUR', value }])).toContain('importe');
  expect(validateCloudRunEnvironment([{ name: 'ORDERS_MIN_TOTAL_EUR', value: '12.50' }])).toBeNull();
  const env = [
    { name: 'MESSAGE_CHANNEL', value: 'whatsapp' }, { name: 'WHATSAPP_ENABLED', value: 'true' },
    { name: 'TWILIO_WHATSAPP_FROM_NUMBER', value: '+34900111222' }, { name: 'ORDERS_PICKUP_ENABLED', value: 'true' },
  ];
  expect(validateCloudRunEnvironment(env)).toContain('PEDIDO_RECOGIDA_ACEPTADO');
  const complete = [...env, ...['ACEPTADO', 'RECHAZADO', 'LISTO'].map(event => ({ name: `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_RECOGIDA_${event}`, value: `HX${'a'.repeat(32)}` }))];
  expect(validateCloudRunEnvironment(complete)).toBeNull();
});

it('removes the retired receipt SID and preserves the chatbot template', () => {
  const old = 'TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE';
  const current = 'TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT';
  const env = [{ name: 'RESTAURANT_ID', value: 'test' }, { name: old, value: 'HXold' }, { name: current, value: 'HXcurrent' }];
  const completed = completeBackendEnvironment(env);
  expect(completed.some((item) => item.name === old)).toBe(false);
  expect(completed).toContainEqual({ name: current, value: 'HXcurrent' });
  expect(variableMetadata(old)).toBeUndefined();
  expect(completeBackendEnvironment(completed)).toEqual(completed);
  expect(completeBackendEnvironment(env.slice(0, 2))).toContainEqual({ name: current, value: '' });
});

describe('backend environment catalog', () => {
  it('offers disabled minimum booking notice and validates configured minutes', () => {
    expect(variableMetadata('MIN_BOOKING_NOTICE_MINUTES')).toMatchObject({
      defaultValue: '0', group: 'Restaurante y reservas', label: 'Antelación mínima de reserva automática',
    });
    const restaurant = [{ name: 'RESTAURANT_ID', value: 'alchi-burger' }];
    expect(completeBackendEnvironment(restaurant)).toContainEqual({ name: 'MIN_BOOKING_NOTICE_MINUTES', value: '0' });
    for (const value of ['', '0', '60', '90']) {
      const env = [...restaurant, { name: 'MIN_BOOKING_NOTICE_MINUTES', value }];
      expect(validateCloudRunEnvironment(env)).toBeNull();
      expect(completeBackendEnvironment(env)).toContainEqual({ name: 'MIN_BOOKING_NOTICE_MINUTES', value });
    }
    for (const value of ['-1', '1.5', 'una hora', '+60', '60.0', '1e2', 'NaN', 'Infinity', '60,0', '６０']) {
      expect(validateCloudRunEnvironment([{ name: 'MIN_BOOKING_NOTICE_MINUTES', value }])).toContain('entero no negativo');
    }
    for (const value of [' ', ' 60 ', '00060']) {
      expect(validateCloudRunEnvironment([{ name: 'MIN_BOOKING_NOTICE_MINUTES', value }])).toBeNull();
    }
  });
  it('shows the assistant limit and preserves disabled settings, secrets, unknown variables and legacy fallbacks', () => {
    const existing = [{ name: 'RESTAURANT_ID', value: 'alchi-burger' }, { name: 'APP_ENV', value: 'production' },
      { name: 'MESSAGE_MODEL', value: 'sms' }, { name: 'TWILIO_VOICE_API_KEY_SECRET', value: 'private' },
      { name: 'UNKNOWN_SETTING', value: 'keep' }];
    const completed = completeBackendEnvironment(existing);
    const values = Object.fromEntries(completed.map((row) => [row.name, row.value]));
    expect(values).toMatchObject({ ASSISTANT_MAX_PARTY_SIZE: '20', MESSAGE_CHANNEL: 'sms', ALCHIFY_CLOUD_RUN_MEMORY_GIB: '0.5', TWILIO_VOICE_API_KEY_SECRET: 'private', UNKNOWN_SETTING: 'keep' });
    expect(completeBackendEnvironment(completed)).toEqual(completed);
    for (const value of ['', '0']) {
      expect(completeBackendEnvironment([...existing, { name: 'ASSISTANT_MAX_PARTY_SIZE', value }])).toContainEqual({ name: 'ASSISTANT_MAX_PARTY_SIZE', value });
    }
  });
  it('does not add restaurant settings to unrelated services and rejects invalid group limits', () => {
    expect(completeBackendEnvironment([{ name: 'OTHER', value: '1' }])).toEqual([{ name: 'OTHER', value: '1' }]);
    for (const value of ['-1', '1.5', 'invalid']) expect(validateCloudRunEnvironment([{ name: 'ASSISTANT_MAX_PARTY_SIZE', value }])).toContain('entero');
    for (const value of ['', '0', '20']) expect(validateCloudRunEnvironment([{ name: 'ASSISTANT_MAX_PARTY_SIZE', value }])).toBeNull();
  });
});


it('preserves supported modes and their explicit confirmation policies', () => {
  for (const mode of ['complete', 'integrated']) {
    for (const confirmation of ['true', 'false']) {
      const env = [{ name: 'RESTAURANT_ID', value: 'test' }, { name: 'ALCHIFY_MODE', value: mode }, { name: 'RESERVATIONS_REQUIRE_CONFIRMATION', value: confirmation }];
      const completed = completeBackendEnvironment(env);
      expect(completed).toContainEqual({ name: 'ALCHIFY_MODE', value: mode });
      expect(completed).toContainEqual({ name: 'RESERVATIONS_REQUIRE_CONFIRMATION', value: confirmation });
      expect(completeBackendEnvironment(completed)).toEqual(completed);
      expect(validateCloudRunEnvironment(completed)).toBeNull();
    }
  }
});

it('rejects unsupported modes without silently changing the confirmation policy', () => {
  for (const mode of ['basic', ' BASIC ', 'unknown', '']) {
    const completed = completeBackendEnvironment([{ name: 'RESTAURANT_ID', value: 'test' }, { name: 'ALCHIFY_MODE', value: mode }]);
    expect(completed).toContainEqual({ name: 'ALCHIFY_MODE', value: mode });
    expect(completed).toContainEqual({ name: 'RESERVATIONS_REQUIRE_CONFIRMATION', value: 'false' });
    expect(validateCloudRunEnvironment(completed)).toContain('ALCHIFY_MODE debe ser complete o integrated');
  }
});

it('groups the English confirmation setting and removes its retired spelling', () => {
  expect(variableMetadata('RESERVATIONS_REQUIRE_CONFIRMATION')).toMatchObject({ group: 'Restaurante y reservas', defaultValue: 'false' });
  const converted = completeBackendEnvironment([{ name: 'RESTAURANT_ID', value: 'test' }, { name: 'RESERVAS_REQUIEREN_CONFIRMACION', value: 'true' }]);
  expect(converted).toContainEqual({ name: 'RESERVATIONS_REQUIRE_CONFIRMATION', value: 'true' });
  expect(converted.some((item) => item.name === 'RESERVAS_REQUIEREN_CONFIRMACION')).toBe(false);
  expect(validateCloudRunEnvironment([{ name: 'RESERVATIONS_REQUIRE_CONFIRMATION', value: 'yes' }])).toContain('true o false');
});
