import { useEffect, useState } from 'react';
import { Modal, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useAuth } from '@/auth/auth-context';
import { CalloutBanner, PrimaryButton, SectionCard } from '@/components/ui';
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
      setRequired(result.required); setModal(false); setMessage('Cambio aplicado a las nuevas reservas de IA.');
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : 'No se pudo guardar. Recarga para comprobar el estado.'); }
    finally { setBusy(false); }
  }
  return <SectionCard title="Solicitudes de reservas de la IA">
    <Text style={styles.text}>{required === null ? 'Consultando configuración…' : required ? 'Activadas: debes aceptar o rechazar cada solicitud en Avisos.' : 'Desactivadas: confirmación automática si hay disponibilidad.'}</Text>
    <PrimaryButton label={required ? 'Desactivar solicitudes' : 'Activar solicitudes'} disabled={required === null || busy} onPress={() => { setMessage(''); setModal(true); }} />
    {message ? <CalloutBanner title={message} tone="info" /> : null}
    <Modal visible={modal} transparent animationType="fade" onRequestClose={() => { if (!busy) setModal(false); }}>
      <View style={styles.backdrop}><ScrollView style={{ maxHeight: '90%', width: '100%', maxWidth: 520 }} contentContainerStyle={styles.dialog} accessibilityViewIsModal>
        <Text accessibilityRole="header" style={styles.title}>{required ? 'Desactivar solicitudes' : 'Activar solicitudes'}</Text>
        <Text style={styles.text}>{required ? 'Las nuevas reservas de voz, WhatsApp y asistente textual se confirmarán automáticamente y asignarán mesas si hay disponibilidad.' : 'Las nuevas reservas de voz, WhatsApp y asistente textual quedarán pendientes en Avisos, sin asignar ni bloquear mesas y sin enviar un comprobante. Deberás aceptarlas o rechazarlas; al aceptar se comprobará la disponibilidad y se asignarán mesas.'}</Text>
        <Text style={styles.text}>Las solicitudes existentes seguirán pendientes. Las reservas ya confirmadas y las creadas por el personal conservarán su funcionamiento. El cambio se aplica al confirmar este aviso.</Text>
        {message ? <CalloutBanner title={message} tone="danger" /> : null}
        <PrimaryButton label="Cancelar" tone="quiet" disabled={busy} onPress={() => setModal(false)} />
        <PrimaryButton label="Confirmar cambio" loading={busy} disabled={busy} onPress={save} />
      </ScrollView></View>
    </Modal>
  </SectionCard>;
}

const styles = StyleSheet.create({
  text: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 23, marginBottom: spacing.md },
  title: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 20, fontWeight: '700' },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.55)', justifyContent: 'center', alignItems: 'center', padding: spacing.lg },
  dialog: { backgroundColor: colors.surface, padding: spacing.lg, borderRadius: 12, maxWidth: 520, width: '100%', gap: spacing.sm },
});
