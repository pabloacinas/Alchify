import { useEffect, useState } from 'react';
import { Modal, Platform, ScrollView, Switch, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '@/auth/auth-context';
import { CalloutBanner, PrimaryButton } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, spacing, typography } from '@/theme/tokens';

export function ReservationConfirmationControl() {
  const { user } = useAuth();
  const [required, setRequired] = useState<boolean | null>(null);
  const [modal, setModal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  useEffect(() => {
    if (user?.service_mode !== 'complete') return;
    let active = true;
    api.confirmationPolicy().then((data) => { if (active) setRequired(data.required); }).catch(() => { if (active) setMessage('No se pudo consultar la política de reservas.'); });
    return () => { active = false; };
  }, [user?.service_mode]);
  if (user?.service_mode !== 'complete') return null;
  async function save() {
    if (required === null) return;
    setBusy(true); setMessage('');
    try {
      const result = await api.updateConfirmationPolicy(!required, required);
      setRequired(result.required); setModal(false); setMessage(result.required ? 'Solicitudes activadas.' : 'Solicitudes desactivadas.');
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : 'No se pudo guardar. Recarga para comprobar el estado.'); }
    finally { setBusy(false); }
  }
  return <View>
    <View style={styles.row}>
      <View style={styles.copy}>
        <Text style={styles.label}>Solicitudes de reservas</Text>
        <Text style={styles.status}>{required === null ? 'Consultando…' : required ? 'Activadas · revisión en Avisos' : 'Desactivadas · confirmación automática'}</Text>
      </View>
      {Platform.OS === 'web' ? <Switch accessibilityLabel="Solicitudes de reservas" value={required ?? false} disabled={required === null || busy} trackColor={{ true: colors.primary }} onValueChange={() => { setMessage(''); setModal(true); }} /> : <PrimaryButton size="sm" tone="quiet" style={{ alignSelf: 'flex-start' }} label={required ? 'Desactivar solicitudes' : 'Activar solicitudes'} disabled={required === null || busy} onPress={() => { setMessage(''); setModal(true); }} />}
    </View>
    {message ? <CalloutBanner title={message} tone="info" /> : null}
    <Modal visible={modal} transparent animationType="fade" onRequestClose={() => { if (!busy) setModal(false); }}>
      <View style={styles.backdrop}><ScrollView style={{ maxHeight: '90%', width: '100%', maxWidth: 520 }} contentContainerStyle={styles.dialog} accessibilityViewIsModal>
        <Text accessibilityRole="header" style={styles.title}>{required ? 'Desactivar solicitudes' : 'Activar solicitudes'}</Text>
        <Text style={styles.text}>{required ? 'El asistente confirmará las nuevas reservas y asignará las mesas automáticamente, si hay disponibilidad.' : 'Las nuevas reservas del asistente llegarán a Avisos para que las aceptéis o rechacéis. Las mesas se asignarán al aceptar.'}</Text>
        <Text style={styles.text}>Las solicitudes pendientes seguirán en Avisos. Las reservas que añadáis a mano no cambian.</Text>
        {message ? <CalloutBanner title={message} tone="danger" /> : null}
        <PrimaryButton label="Cancelar" tone="quiet" disabled={busy} onPress={() => setModal(false)} />
        <PrimaryButton label="Confirmar cambio" loading={busy} disabled={busy} onPress={save} />
      </ScrollView></View>
    </Modal>
  </View>;
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.md },
  copy: { flexGrow: 1, flexBasis: 180, gap: spacing.xs },
  label: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, fontWeight: '700' },
  status: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 13, lineHeight: 19 },
  text: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 23, marginBottom: spacing.md },
  title: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 20, fontWeight: '700' },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.55)', justifyContent: 'center', alignItems: 'center', padding: spacing.lg },
  dialog: { backgroundColor: colors.surface, padding: spacing.lg, borderRadius: 12, maxWidth: 520, width: '100%', gap: spacing.sm },
});
