import { ReservationAutomationControl, type AutomationForm, type AutomationPolicy } from '@/components/reservation-automation-control';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { ReservationConfirmationControl } from '@/components/reservation-confirmation-control';
import { CalloutBanner, Field, PrimaryButton, ScreenState, SectionCard } from '@/components/ui';
import { api } from '@/lib/api';
import { spacing } from '@/theme/tokens';
import type { RestaurantSettings, SettingsInfo } from '@/types/api';

export default function SettingsInformationScreen() {
  const [data, setData] = useState<SettingsInfo | null>(null);
  const [form, setForm] = useState({ name: '', timezone: '', contact_email: '', reservation_duration_minutes: '', max_party_size: '' });
  const [automation, setAutomation] = useState<AutomationForm>({ maximum: '', minutes: '', enabled: false });
  const [savedAutomation, setSavedAutomation] = useState<AutomationPolicy | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  useEffect(() => {
    let active = true;
    Promise.all([api.settings(), api.automationPolicy()]).then(([result, policy]) => {
      if (!active) return;
      setData(result);
      setSavedAutomation(policy);
      setAutomation({ maximum: String(policy.max_people), minutes: String(policy.notice_minutes), enabled: policy.notice_enabled });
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
    const policy = { max_people: Number(automation.maximum), notice_minutes: Number(automation.minutes), notice_enabled: automation.enabled };
    if (!savedAutomation || !automation.maximum.trim() || !automation.minutes.trim() || !Number.isInteger(policy.max_people) || policy.max_people < 0 || policy.max_people > 1000 || !Number.isInteger(policy.notice_minutes) || policy.notice_minutes < 0 || policy.notice_minutes > 525600 || (policy.notice_enabled && policy.notice_minutes === 0)) {
      setError('Revisa las personas y los minutos. Con antelación activada, indica al menos un minuto.'); return;
    }
    const values: RestaurantSettings = {
      name: form.name.trim(), timezone: form.timezone.trim(), contact_email: form.contact_email.trim(),
      reservation_duration_minutes: duration, max_party_size: partySize,
    };
    setSaving(true); setError(''); setSuccess('');
    let generalSaved = false;
    try {
      const restaurant = await api.updateRestaurantSettings(values);
      setData((current) => current ? { ...current, restaurant } : current);
      setForm({ ...restaurant, reservation_duration_minutes: String(restaurant.reservation_duration_minutes), max_party_size: String(restaurant.max_party_size) });
      generalSaved = true;
      const result = await api.updateAutomationPolicy(policy, savedAutomation);
      setSavedAutomation(result);
      setSuccess('Configuración guardada. Los cambios se aplican a las nuevas operaciones.');
    } catch (reason) { setError(`${generalSaved ? 'Los datos generales se han guardado, pero faltan los ajustes del asistente. ' : ''}${reason instanceof Error ? reason.message : 'No se pudieron guardar los ajustes.'}`); }
    finally { setSaving(false); }
  }

  return <AppShell title="Restaurante" backAction={() => router.navigate('/ajustes' as any)}>
    {error ? <CalloutBanner tone="danger" title={error} /> : null}
    {success ? <CalloutBanner tone="success" title={success} /> : null}
    {!data && !error ? <ScreenState loading title="Cargando ajustes" message="Consultando la configuración actual." /> : null}
    {data ? <SectionCard title="Configuración general"><View style={styles.list}>
      <Field editable={!saving} label="Nombre" value={form.name} onChangeText={(name) => setForm((value) => ({ ...value, name }))} />
      <Field editable={!saving} label="Zona horaria" value={form.timezone} onChangeText={(timezone) => setForm((value) => ({ ...value, timezone }))} placeholder="Europe/Madrid" autoCapitalize="none" />
      <Field editable={!saving} label="Correo de contacto" value={form.contact_email} onChangeText={(contact_email) => setForm((value) => ({ ...value, contact_email }))} keyboardType="email-address" autoCapitalize="none" />
      <Field label="Duración de reserva (minutos)" value={form.reservation_duration_minutes} onChangeText={(reservation_duration_minutes) => setForm((value) => ({ ...value, reservation_duration_minutes }))} keyboardType="number-pad" editable={!saving && !data.reservation_duration_locked} helperText={data.reservation_duration_locked ? 'Este valor está fijado por la configuración del servicio.' : undefined} />
      <Field editable={!saving} label="Máximo de personas" value={form.max_party_size} onChangeText={(max_party_size) => setForm((value) => ({ ...value, max_party_size }))} keyboardType="number-pad" />
      <ReservationConfirmationControl />
      <ReservationAutomationControl form={automation} onChange={setAutomation} disabled={saving} />
      <PrimaryButton label="Guardar cambios" icon="content-save-outline" onPress={save} loading={saving} disabled={saving} />
    </View></SectionCard> : null}
  </AppShell>;
}

const styles = StyleSheet.create({
  list: { gap: spacing.md },
});
