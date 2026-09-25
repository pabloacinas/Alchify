import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, Field, PrimaryButton, ScreenState, SectionCard } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, spacing, typography } from '@/theme/tokens';
import type { RestaurantSettings, SettingsInfo } from '@/types/api';

function Value({ label, value }: { label: string; value: string }) {
  return <View style={styles.row}><Text style={styles.label}>{label}</Text><Text style={styles.value}>{value}</Text></View>;
}

export default function SettingsInformationScreen() {
  const { section } = useLocalSearchParams<{ section?: string }>();
  const assistant = section === 'assistant';
  const [data, setData] = useState<SettingsInfo | null>(null);
  const [form, setForm] = useState({ name: '', timezone: '', contact_email: '', reservation_duration_minutes: '', max_party_size: '' });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  useEffect(() => {
    let active = true;
    api.settings().then((result) => {
      if (!active) return;
      setData(result);
      setForm({ ...result.restaurant, reservation_duration_minutes: String(result.restaurant.reservation_duration_minutes), max_party_size: String(result.restaurant.max_party_size) });
    }).catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'No se pudieron cargar los ajustes.'); });
    return () => { active = false; };
  }, []);

  async function save() {
    const duration = Number(form.reservation_duration_minutes);
    const partySize = Number(form.max_party_size);
    if (!form.name.trim() || !form.timezone.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.contact_email.trim()) ||
      !Number.isInteger(duration) || duration < 1 || duration > 1440 || !Number.isInteger(partySize) || partySize < 1 || partySize > 1000) {
      setError('Revisa el nombre, la zona horaria, el correo y los valores numéricos.'); return;
    }
    const values: RestaurantSettings = {
      name: form.name.trim(), timezone: form.timezone.trim(), contact_email: form.contact_email.trim(),
      reservation_duration_minutes: duration, max_party_size: partySize,
    };
    setSaving(true); setError(''); setSuccess('');
    try {
      const restaurant = await api.updateRestaurantSettings(values);
      setData((current) => current ? { ...current, restaurant } : current);
      setForm({ ...restaurant, reservation_duration_minutes: String(restaurant.reservation_duration_minutes), max_party_size: String(restaurant.max_party_size) });
      setSuccess('Configuración guardada. Los cambios se aplican a las nuevas operaciones.');
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudieron guardar los ajustes.'); }
    finally { setSaving(false); }
  }

  return <AppShell title={assistant ? 'Asistente' : 'Restaurante'} backAction={() => router.navigate('/ajustes' as any)}>
    {error ? <CalloutBanner tone="danger" title={error} /> : null}
    {success ? <CalloutBanner tone="success" title={success} /> : null}
    {!data && !error ? <ScreenState loading title="Cargando ajustes" message="Consultando la configuración actual." /> : null}
    {data && assistant ? <SectionCard title="Configuración actual del asistente"><View style={styles.list}>
      <Value label="Voz" value={data.assistant.voice} />
      <Value label="Saludo" value={data.assistant.greeting_mode === 'dynamic' ? 'Generado por voz' : 'Grabado'} />
      <Value label="Teléfono de transferencia" value={data.assistant.transfer_phone || 'Sin configurar'} />
      <Value label="Transferencia" value={data.assistant.transfer_enabled ? 'Activa' : 'Desactivada'} />
    </View><Text style={styles.note}>La voz y la transferencia se configuran en el servicio.</Text></SectionCard> : null}
    {data && !assistant ? <SectionCard title="Configuración general"><View style={styles.list}>
      <Field label="Nombre" value={form.name} onChangeText={(name) => setForm((value) => ({ ...value, name }))} />
      <Field label="Zona horaria" value={form.timezone} onChangeText={(timezone) => setForm((value) => ({ ...value, timezone }))} placeholder="Europe/Madrid" autoCapitalize="none" />
      <Field label="Correo de contacto" value={form.contact_email} onChangeText={(contact_email) => setForm((value) => ({ ...value, contact_email }))} keyboardType="email-address" autoCapitalize="none" />
      <Field label="Duración de reserva (minutos)" value={form.reservation_duration_minutes} onChangeText={(reservation_duration_minutes) => setForm((value) => ({ ...value, reservation_duration_minutes }))} keyboardType="number-pad" editable={!data.reservation_duration_locked} helperText={data.reservation_duration_locked ? 'Este valor está fijado por la configuración del servicio.' : undefined} />
      <Field label="Máximo de personas" value={form.max_party_size} onChangeText={(max_party_size) => setForm((value) => ({ ...value, max_party_size }))} keyboardType="number-pad" />
      <PrimaryButton label="Guardar cambios" icon="content-save-outline" onPress={save} loading={saving} disabled={saving} />
    </View></SectionCard> : null}
  </AppShell>;
}

const styles = StyleSheet.create({
  list: { gap: spacing.md }, row: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.sm },
  label: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 14 },
  value: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, fontWeight: '700' },
  note: { marginTop: spacing.md, color: colors.muted, fontFamily: typography.fontFamily, fontSize: 13 },
});
