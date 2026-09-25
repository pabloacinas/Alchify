import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, Field, PrimaryButton, ScreenState, SectionCard, SegmentedControl } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, spacing, typography } from '@/theme/tokens';
import type { AssistantSettings, RestaurantSettings, SettingsInfo } from '@/types/api';

export default function SettingsInformationScreen() {
  const { section } = useLocalSearchParams<{ section?: string }>();
  const assistant = section === 'assistant';
  const [data, setData] = useState<SettingsInfo | null>(null);
  const [form, setForm] = useState({ name: '', timezone: '', contact_email: '', reservation_duration_minutes: '', max_party_size: '' });
  const [assistantForm, setAssistantForm] = useState<AssistantSettings>({ voice: '', greeting_mode: 'prerecorded', transfer_phone: null, transfer_enabled: false });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  useEffect(() => {
    let active = true;
    api.settings().then((result) => {
      if (!active) return;
      setData(result);
      setAssistantForm(result.assistant);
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

  async function saveAssistant() {
    const values: AssistantSettings = { ...assistantForm, voice: assistantForm.voice.trim(), transfer_phone: assistantForm.transfer_phone?.trim() || null };
    if (!values.voice || (values.transfer_phone && !/^\+[1-9][0-9]{6,14}$/.test(values.transfer_phone)) || (values.transfer_enabled && !values.transfer_phone)) {
      setError('Indica una voz y, si activas la transferencia, un teléfono internacional como +34900111222.'); return;
    }
    setSaving(true); setError(''); setSuccess('');
    try {
      const assistantSettings = await api.updateAssistantSettings(values);
      setData((current) => current ? { ...current, assistant: assistantSettings } : current);
      setAssistantForm(assistantSettings);
      setSuccess('Asistente actualizado. Los cambios se aplicarán a las nuevas llamadas.');
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudieron guardar los ajustes del asistente.'); }
    finally { setSaving(false); }
  }

  return <AppShell title={assistant ? 'Asistente' : 'Restaurante'} backAction={() => router.navigate('/ajustes' as any)}>
    {error ? <CalloutBanner tone="danger" title={error} /> : null}
    {success ? <CalloutBanner tone="success" title={success} /> : null}
    {!data && !error ? <ScreenState loading title="Cargando ajustes" message="Consultando la configuración actual." /> : null}
    {data && assistant ? <SectionCard title="Configuración del asistente"><View style={styles.list}>
      <Field label="Voz de Gemini" value={assistantForm.voice} onChangeText={(voice) => setAssistantForm((value) => ({ ...value, voice }))} helperText="Por ejemplo: Umbriel, Kore, Aoede o Puck." autoCapitalize="words" />
      <Text style={styles.label}>Saludo inicial</Text>
      <SegmentedControl options={[{ value: 'dynamic', label: 'Generado por voz' }, { value: 'prerecorded', label: 'Grabado' }]} selected={assistantForm.greeting_mode} onSelect={(greeting_mode) => setAssistantForm((value) => ({ ...value, greeting_mode }))} />
      <Text style={styles.note}>El saludo grabado requiere archivos WAV disponibles. Para cambiar la voz en ese modo, deben existir los tres saludos de la nueva voz.</Text>
      <Field label="Teléfono de transferencia" value={assistantForm.transfer_phone || ''} onChangeText={(transfer_phone) => setAssistantForm((value) => ({ ...value, transfer_phone }))} placeholder="+34900111222" keyboardType="phone-pad" />
      <Text style={styles.label}>Transferencia a una persona</Text>
      <SegmentedControl options={[{ value: 'enabled', label: 'Activa' }, { value: 'disabled', label: 'Desactivada' }]} selected={assistantForm.transfer_enabled ? 'enabled' : 'disabled'} onSelect={(selected) => setAssistantForm((value) => ({ ...value, transfer_enabled: selected === 'enabled' }))} />
      <PrimaryButton label="Guardar cambios" icon="content-save-outline" onPress={saveAssistant} loading={saving} disabled={saving} />
    </View></SectionCard> : null}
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
  list: { gap: spacing.md },
  label: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 14 },
  note: { marginTop: spacing.md, color: colors.muted, fontFamily: typography.fontFamily, fontSize: 13 },
});
