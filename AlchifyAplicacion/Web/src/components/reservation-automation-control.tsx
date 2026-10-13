import { useState } from 'react';
import { Modal, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { Field, FieldLabel, PrimaryButton } from '@/components/ui';
import { colors, spacing, typography } from '@/theme/tokens';
export type AutomationForm = { maximum: string; minutes: string; enabled: boolean };
export type AutomationPolicy = { max_people: number; notice_enabled: boolean; notice_minutes: number };
export function ReservationAutomationControl({ form, onChange, disabled }: { form: AutomationForm; onChange: (form: AutomationForm) => void; disabled: boolean }) {
  const { maximum, minutes, enabled } = form;
  const [pending, setPending] = useState<boolean | null>(null);
  return <View style={{ gap: spacing.md }}>
    <Field label="Máximo de personas por reserva del asistente" keyboardType="number-pad" value={maximum} editable={!disabled} onChangeText={(maximum) => onChange({ ...form, maximum })} />
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: spacing.md }}>
      <View style={{ flex: 1 }}><FieldLabel label="Antelación mínima de reserva automática" /></View>
      <Switch accessibilityLabel="Antelación mínima de reserva automática" value={enabled} disabled={disabled} trackColor={{ true: colors.primary }} thumbColor={colors.white} onValueChange={setPending} />
    </View>
    <Field label="Antelación (minutos)" keyboardType="number-pad" value={minutes} editable={!disabled} onChangeText={(minutes) => onChange({ ...form, minutes })} />
    <Modal visible={pending !== null} transparent animationType="fade" onRequestClose={() => setPending(null)}>
      <View style={styles.backdrop}><ScrollView style={{ maxHeight: '90%', width: '100%', maxWidth: 520 }} contentContainerStyle={styles.dialog} accessibilityViewIsModal>
        <Text accessibilityRole="header" style={styles.title}>{pending ? 'Activar antelación mínima' : 'Desactivar antelación mínima'}</Text>
        <Text style={styles.text}>{pending ? 'El asistente solo confirmará reservas con la antelación que indiques en minutos. Las reservas que añadáis a mano y las solicitudes pendientes de aceptar no cambian.' : 'El asistente podrá confirmar reservas sin un margen mínimo de antelación, si hay disponibilidad. Los minutos se conservarán para volver a activarlo.'}</Text>
        <Text style={styles.text}>El cambio se aplicará al pulsar Guardar cambios.</Text>
        <PrimaryButton label="Cancelar" tone="quiet" onPress={() => setPending(null)} />
        <PrimaryButton label="Confirmar cambio" disabled={disabled} onPress={() => { if (pending !== null) onChange({ ...form, enabled: pending }); setPending(null); }} />
      </ScrollView></View>
    </Modal>
  </View>;
}

const styles = StyleSheet.create({
  text: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 23, marginBottom: spacing.md },
  title: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 20, fontWeight: '700' },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.55)', justifyContent: 'center', alignItems: 'center', padding: spacing.lg },
  dialog: { backgroundColor: colors.surface, padding: spacing.lg, borderRadius: 12, width: '100%', gap: spacing.sm },
});
