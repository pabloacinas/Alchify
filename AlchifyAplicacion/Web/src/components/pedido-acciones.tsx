import { useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { PrimaryButton } from '@/components/ui';
import { api } from '@/lib/api';

export const pedidoAccionLabels: Record<string, string> = {
  aceptacion: 'Aceptar', rechazo: 'Rechazar', envio: 'Marcar enviado', listo: 'Marcar listo para recoger',
};

export function PedidoAcciones({ id, version, acciones, onChange }: {
  id: number; version: number; acciones: string[]; onChange: () => void | Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const lock = useRef(false);
  async function act(accion: string) {
    if (lock.current) return;
    lock.current = true; setBusy(true); setError('');
    try { await api.actuarPedido(id, accion, version); await onChange(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo gestionar.'); await onChange(); }
    finally { lock.current = false; setBusy(false); }
  }
  return <View style={{ gap: 8 }}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      {acciones.map(accion => <PrimaryButton key={accion} label={pedidoAccionLabels[accion] || accion} tone={accion === 'rechazo' ? 'danger' : 'primary'} disabled={busy} onPress={() => act(accion)} />)}
    </View>
    {error ? <Text accessibilityRole="alert">{error}</Text> : null}
  </View>;
}
