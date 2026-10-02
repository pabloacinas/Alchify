import catalog from './environment-catalog.json';

type Variable = { name: string; value: string };

export function completeBackendEnvironment(env: Variable[]): Variable[] {
  const values = new Map(env.map((item) => [item.name, item.value]));
  if (!values.get('RESTAURANT_ID')) return env.map((item) => ({ ...item }));
  for (const item of catalog) {
    if (values.has(item.name)) continue;
    const byRestaurant = 'defaultByRestaurant' in item ? item.defaultByRestaurant as Record<string, string> : {};
    const fallback = 'fallbackVariable' in item ? values.get(item.fallbackVariable as string)?.trim() : '';
    values.set(item.name, fallback || byRestaurant[values.get('RESTAURANT_ID') || ''] || item.defaultValue);
  }
  return Array.from(values, ([name, value]) => ({ name, value })).sort((a, b) => a.name.localeCompare(b.name));
}

export function backendVariableNote(name: string): string {
  if (name === 'ASSISTANT_MAX_PARTY_SIZE') return 'El bot deriva al restaurante desde este número inclusive. 0 o vacío desactiva el bloqueo.';
  if (name === 'MAX_PARTY_SIZE') return 'Variable histórica sin efecto. El máximo general se configura en los datos del restaurante (PostgreSQL).';
  if (name === 'TWILIO_VOICE_ACCOUNT_SID') return 'Vacío hereda TWILIO_ACCOUNT_SID.';
  if (name === 'VAPID_SUBJECT') return 'Vacío usa mailto:RESTAURANT_CONTACT_EMAIL.';
  if (name === 'RESERVATION_DURATION_MINUTES') return 'Vacío usa RESERVATION_DURATION_HOURS y, si también está vacío, PostgreSQL.';
  if (name === 'DATABASE_URL') return 'Vacío construye la conexión desde DB_USER, DB_PASSWORD, DB_NAME e INSTANCE_CONNECTION_NAME.';
  return '';
}
