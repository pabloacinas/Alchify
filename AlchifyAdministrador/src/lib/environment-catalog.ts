import catalog from './environment-catalog.json';

type Variable = { name: string; value: string };
export const GROUPS = ['Restaurante y reservas', 'Aplicación y acceso', 'Modelos de inteligencia artificial', 'Voz y conversación', 'Transferencias', 'Twilio: cuenta y región', 'SMS y WhatsApp', 'Notificaciones', 'Integraciones de reservas', 'Base de datos', 'Google Cloud y recursos', 'Diagnóstico', 'Variables adicionales'];
export const RETIRED = ['MESSAGE_MODEL', 'MAX_MENSAJES_HISTORIAL', 'MAX_PARTY_SIZE', 'RESERVATION_DURATION_MINUTES', 'RESERVATION_DURATION_HOURS', 'RESERVAS_REQUIEREN_CONFIRMACION'];
export const variableMetadata = (name: string) => catalog.find((item) => item.name === name);

export function completeBackendEnvironment(env: Variable[]): Variable[] {
  const original = new Map(env.map((item) => [item.name, item.value]));
  if (!original.get('RESTAURANT_ID')) return env.map((item) => ({ ...item }));
  const values = new Map(env.filter((item) => !RETIRED.includes(item.name)).map((item) => [item.name, item.value]));
  if (!values.has('RESERVATIONS_REQUIRE_CONFIRMATION') && original.has('RESERVAS_REQUIEREN_CONFIRMACION')) values.set('RESERVATIONS_REQUIRE_CONFIRMATION', original.get('RESERVAS_REQUIEREN_CONFIRMACION')!);
  if (!values.get('MESSAGE_CHANNEL')?.trim() && original.get('MESSAGE_MODEL')?.trim()) values.set('MESSAGE_CHANNEL', original.get('MESSAGE_MODEL')!);
  if (values.get('ALCHIFY_MODE')?.trim().toLowerCase() === 'basic') {
    values.set('ALCHIFY_MODE', 'complete');
    if (!values.has('RESERVATIONS_REQUIRE_CONFIRMATION')) values.set('RESERVATIONS_REQUIRE_CONFIRMATION', 'true');
  }
  for (const item of catalog) {
    if (item.scope !== 'production') {
      if (item.name === 'TELEFONIA_PORT' || !values.get(item.name)?.trim()) values.delete(item.name);
      continue;
    }
    if (values.has(item.name)) continue;
    const byRestaurant = 'defaultByRestaurant' in item ? item.defaultByRestaurant as Record<string, string> : {};
    const fallback = 'fallbackVariable' in item ? values.get(item.fallbackVariable as string)?.trim() : '';
    values.set(item.name, fallback || byRestaurant[values.get('RESTAURANT_ID') || ''] || item.defaultValue);
  }
  return Array.from(values, ([name, value]) => ({ name, value })).sort((a, b) => a.name.localeCompare(b.name));
}

export function backendVariableNote(name: string): string {
  return variableMetadata(name)?.description || 'Variable adicional sin descripción en el catálogo. Su valor se conserva al guardar.';
}
