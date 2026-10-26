import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useState } from 'react';
import { Text, View } from 'react-native';
import { AppShell } from '@/components/app-shell';
import { PedidoAcciones } from '@/components/pedido-acciones';
import { ScreenState, SectionCard } from '@/components/ui';
import { api } from '@/lib/api';
import { colors } from '@/theme/tokens';
import type { Pedido } from '@/types/api';

const labels: Record<string, string> = { pendiente: 'Pendiente de aceptación', en_preparacion: 'En preparación', rechazado: 'Rechazado', enviado: 'Enviado', listo_para_recoger: 'Listo para recoger' };
type Step = { state: string; icon: keyof typeof MaterialCommunityIcons.glyphMap };

export default function PedidoScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [pedido, setPedido] = useState<Pedido | null>(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    try { setPedido(await api.pedido(Number(id))); setError(''); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo abrir el pedido.'); }
  }, [id]);
  useFocusEffect(useCallback(() => { void load(); const timer = setInterval(() => void load(), 30000); return () => clearInterval(timer); }, [load]));
  if (!pedido) return <AppShell title="Pedido"><ScreenState loading={!error} title={error || 'Cargando pedido'} message="Consulta del pedido." /></AppShell>;
  const steps: Step[] = [
    ...(pedido.revision_manual ? [{ state: 'pendiente', icon: 'clipboard-clock-outline' as const }] : []),
    { state: 'en_preparacion', icon: 'chef-hat' },
    { state: pedido.modalidad === 'recogida' ? 'listo_para_recoger' : 'enviado', icon: pedido.modalidad === 'recogida' ? 'shopping-outline' : 'truck-delivery-outline' },
  ];
  return <AppShell title={`Pedido ${pedido.referencia}`} subtitle={pedido.modalidad === 'recogida' ? 'Para recoger' : 'A domicilio'}>
    {error ? <Text accessibilityRole="alert">{error}</Text> : null}
    <SectionCard>
      <Text style={{ fontWeight: '700', fontSize: 18 }}>{labels[pedido.estado]}</Text>
      <View accessibilityLabel={`Recorrido del pedido: ${labels[pedido.estado]}`} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 16 }}>
        {steps.map(step => <View key={step.state} style={{ alignItems: 'center', gap: 4, padding: 12, opacity: pedido.estado === step.state ? 1 : .5 }}>
          <MaterialCommunityIcons name={step.icon} size={28} color={colors.primary} /><Text>{labels[step.state]}</Text>
          {pedido.estado === step.state ? <Text>Estado actual</Text> : null}
        </View>)}
        {pedido.revision_manual ? <View style={{ padding: 12 }}><MaterialCommunityIcons name="close-circle-outline" size={28} color={colors.danger} /><Text>Rechazado{pedido.estado === 'rechazado' ? ' · Estado actual' : ' · Desde pendiente'}</Text></View> : null}
      </View>
      <PedidoAcciones id={pedido.id} version={pedido.version} acciones={pedido.acciones} onChange={load} />
    </SectionCard>
    <SectionCard>
      <Text style={{ fontSize: 22, fontWeight: '800' }}>Comanda</Text>
      <Text selectable style={{ fontSize: 18, lineHeight: 30 }}>{pedido.lineas.map(line => `${line.cantidad} × ${line.nombre} · ${(line.precio_centimos / 100).toFixed(2)} €/ud · ${(line.importe_centimos / 100).toFixed(2)} €${line.notas ? `\n    ${line.notas}` : ''}`).join('\n\n')}</Text>
      <Text style={{ fontSize: 22, fontWeight: '800' }}>Total {(pedido.total_centimos / 100).toFixed(2)} €</Text>
    </SectionCard>
    <SectionCard>
      <Text style={{ fontWeight: '700' }}>{pedido.nombre}</Text><Text selectable>{pedido.telefono}</Text>
      <Text>{pedido.forma_pago === 'tarjeta' ? pedido.modalidad === 'domicilio' ? 'Tarjeta presencial · Llevar datáfono' : 'Tarjeta presencial' : 'Efectivo'}</Text>
      {pedido.direccion ? <Text selectable>{[pedido.direccion.via_numero, pedido.direccion.piso_puerta, `${pedido.direccion.codigo_postal} ${pedido.direccion.localidad}`, pedido.direccion.indicaciones].filter(Boolean).join('\n')}</Text> : null}
    </SectionCard>
  </AppShell>;
}
