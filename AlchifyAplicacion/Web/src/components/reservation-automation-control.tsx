import { Switch, Text, View } from 'react-native';
import { Field } from '@/components/ui';
import { colors, spacing } from '@/theme/tokens';
export type AutomationForm = { maximum: string; minutes: string; enabled: boolean };
export type AutomationPolicy = { max_people: number; notice_enabled: boolean; notice_minutes: number };
export function ReservationAutomationControl({ form, onChange, disabled }: { form: AutomationForm; onChange: (form: AutomationForm) => void; disabled: boolean }) {
  const { maximum, minutes, enabled } = form;
  return <View style={{ gap: spacing.md }}>
    <Field label="Máximo de personas por reserva del asistente" keyboardType="number-pad" value={maximum} editable={!disabled} onChangeText={(maximum) => onChange({ ...form, maximum })} />
    <Text style={{ color: colors.muted }}>Se aplica a llamadas y WhatsApp. Los grupos mayores deben contactar con el local. 0 desactiva este límite.</Text>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: spacing.sm }}><Switch accessibilityLabel="Antelación mínima de reserva automática" value={enabled} disabled={disabled} trackColor={{ true: colors.primary }} onValueChange={(enabled) => onChange({ ...form, enabled })} /><Text style={{ flex: 1, color: colors.ink }}>Antelación mínima de reserva automática</Text></View>
    <Field label="Antelación (minutos)" keyboardType="number-pad" value={minutes} editable={!disabled} onChangeText={(minutes) => onChange({ ...form, minutes })} />
    <Text style={{ color: colors.muted }}>Desactivada, el asistente puede reservar sin este margen. Se conservan los minutos para volver a activarla.</Text>
  </View>;
}
