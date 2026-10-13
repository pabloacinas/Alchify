import { useEffect, useState } from 'react';
import { Switch, Text, View } from 'react-native';
import { CalloutBanner, Field, PrimaryButton } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, spacing } from '@/theme/tokens';
type Policy = { max_people: number; notice_enabled: boolean; notice_minutes: number };
export function ReservationAutomationControl() {
  const [saved, setSaved] = useState<Policy | null>(null);
  const [maximum, setMaximum] = useState(''); const [minutes, setMinutes] = useState('');
  const [enabled, setEnabled] = useState(false); const [busy, setBusy] = useState(false); const [message, setMessage] = useState('');
  useEffect(() => { let active = true;
    api.automationPolicy().then((p) => { if (active) { setSaved(p); setMaximum(String(p.max_people)); setMinutes(String(p.notice_minutes)); setEnabled(p.notice_enabled); } }).catch(() => { if (active) setMessage('No se pudo cargar la configuración del asistente.'); });
    return () => { active = false; };
  }, []);
  async function save() {
    if (!saved) return;
    const values = { max_people: Number(maximum), notice_minutes: Number(minutes), notice_enabled: enabled };
    if (!maximum.trim() || !minutes.trim() || !Number.isInteger(values.max_people) || values.max_people < 0 || values.max_people > 1000 || !Number.isInteger(values.notice_minutes) || values.notice_minutes < 0 || values.notice_minutes > 525600 || (enabled && values.notice_minutes === 0)) { setMessage('Revisa las personas y los minutos. Con antelación activada, indica al menos un minuto.'); return; }
    setBusy(true); setMessage('');
    try { const result = await api.updateAutomationPolicy(values, saved); setSaved(result); setMessage('Configuración guardada.'); }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : 'No se pudo guardar.'); } finally { setBusy(false); }
  }
  return <View style={{ gap: spacing.md }}>
    <Field label="Máximo de personas por reserva del asistente" keyboardType="number-pad" value={maximum} editable={!!saved && !busy} onChangeText={setMaximum} />
    <Text style={{ color: colors.muted }}>Se aplica a llamadas y WhatsApp. Los grupos mayores deben contactar con el local. 0 desactiva este límite.</Text>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: spacing.sm }}><Switch accessibilityLabel="Antelación mínima de reserva automática" value={enabled} disabled={!saved || busy} onValueChange={setEnabled} /><Text style={{ flex: 1, color: colors.ink }}>Antelación mínima de reserva automática</Text></View>
    <Field label="Antelación (minutos)" keyboardType="number-pad" value={minutes} editable={!!saved && !busy} onChangeText={setMinutes} />
    <Text style={{ color: colors.muted }}>Desactivada, el asistente puede reservar sin este margen. Se conservan los minutos para volver a activarla.</Text>
    <PrimaryButton size="sm" tone="quiet" label="Guardar ajustes del asistente" disabled={!saved || busy} loading={busy} onPress={save} />
    {message ? <CalloutBanner title={message} tone="info" /> : null}
  </View>;
}
