import { useRef, useState } from 'react';
import { Modal, Text, View } from 'react-native';
import { Field, PrimaryButton, SectionCard } from '@/components/ui';
import { api } from '@/lib/api';

export function SolicitudAcciones({ id, version, onChange }: { id: number; version: string; onChange: () => void | Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [motivo, setMotivo] = useState('');
  const [error, setError] = useState('');
  const lock = useRef(false);
  async function decide(aceptar: boolean) {
    if (lock.current || (!aceptar && !motivo.trim())) return;
    lock.current = true; setBusy(true); setError('');
    try {
      if (aceptar) await api.acceptRequest(id, undefined, version);
      else await api.rejectRequest(id, motivo.trim(), version);
      setRejecting(false); await onChange();
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo gestionar la solicitud.'); await onChange(); }
    finally { lock.current = false; setBusy(false); }
  }
  return <View style={{ gap: 8 }}>
    <View style={{ flexDirection: 'row', gap: 8 }}>
      <PrimaryButton label="Aceptar" onPress={() => decide(true)} disabled={busy} />
      <PrimaryButton label="Rechazar" tone="danger" onPress={() => { setError(''); setRejecting(true); }} disabled={busy} />
    </View>
    {error ? <Text accessibilityRole="alert">{error}</Text> : null}
    <Modal visible={rejecting} transparent onRequestClose={() => { if (!busy) setRejecting(false); }}>
      <View style={{ flex: 1, justifyContent: 'center', padding: 24, backgroundColor: '#0008' }}>
        <SectionCard>
          <Text>Rechazar solicitud</Text>
          <Field label="Motivo del rechazo" value={motivo} onChangeText={setMotivo} multiline maxLength={500} />
          {error ? <Text accessibilityRole="alert">{error}</Text> : null}
          <PrimaryButton label="Confirmar rechazo" tone="danger" disabled={busy || !motivo.trim()} onPress={() => decide(false)} />
          <PrimaryButton label="Cancelar" tone="quiet" disabled={busy} onPress={() => setRejecting(false)} />
        </SectionCard>
      </View>
    </Modal>
  </View>;
}
