import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useState } from 'react';
import { Text, View } from 'react-native';
import { AppShell } from '@/components/app-shell';
import { PedidoAcciones } from '@/components/pedido-acciones';
import { ScreenState, SectionCard } from '@/components/ui';
import { api } from '@/lib/api';
import { formatCurrency } from '@/lib/billing-format';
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
      <PedidoAcciones id={pedido.id} version={pedido.version} acciones={pedido.acciones} onChange={load} />
    </SectionCard>
    <SectionCard>
      <Text style={{ fontSize: 22, fontWeight: '800' }}>Comanda</Text>
      <Text selectable style={{ fontSize: 18, lineHeight: 30 }}>{pedido.lineas.map(line => `${line.cantidad} × ${line.nombre} · ${formatCurrency(line.precio_centimos / 100)}/ud · ${formatCurrency(line.importe_centimos / 100)}${line.notas ? `\n    ${line.notas}` : ''}`).join('\n\n')}</Text>
      <Text style={{ fontSize: 22, fontWeight: '800' }}>Total {formatCurrency(pedido.total_centimos / 100)}</Text>
    </SectionCard>
    <SectionCard>
      <Text style={{ fontWeight: '700' }}>{pedido.nombre}</Text><Text selectable>{pedido.telefono}</Text>
      <Text>{pedido.forma_pago === 'tarjeta' ? pedido.modalidad === 'domicilio' ? 'Tarjeta presencial · Llevar datáfono' : 'Tarjeta presencial' : 'Efectivo'}</Text>
      {pedido.direccion ? <Text selectable>{[pedido.direccion.via_numero, pedido.direccion.piso_puerta, `${pedido.direccion.codigo_postal} ${pedido.direccion.localidad}`, pedido.direccion.indicaciones].filter(Boolean).join('\n')}</Text> : null}
    </SectionCard>
    <SectionCard>
      <Text style={{ fontWeight: '700', color: colors.ink }}>Recorrido del pedido</Text>
      <View accessibilityLabel={`Recorrido del pedido: ${labels[pedido.estado]}`} style={{ flexDirection: 'row', gap: 8 }}>
        {steps.map(step => <View key={step.state} style={{ flex: 1, alignItems: 'center', gap: 4, paddingVertical: 8, backgroundColor: pedido.estado === step.state ? colors.primarySubtle : colors.surface, borderRadius: 8 }}>
          <MaterialCommunityIcons name={step.icon} size={22} color={pedido.estado === step.state ? colors.primary : colors.inkSecondary} />
          <Text style={{ fontSize: 12, textAlign: 'center', color: colors.inkSecondary }}>{labels[step.state]}</Text>
          {pedido.estado === step.state ? <Text style={{ fontSize: 12, fontWeight: '700', color: colors.primary }}>Estado actual</Text> : null}
        </View>)}
      </View>
      {pedido.revision_manual ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><MaterialCommunityIcons name="close-circle-outline" size={18} color={pedido.estado === 'rechazado' ? colors.danger : colors.inkSecondary} /><Text style={{ color: colors.inkSecondary }}>Rechazado{pedido.estado === 'rechazado' ? ' · Estado actual' : ' · Desde pendiente'}</Text></View> : null}
    </SectionCard>
  </AppShell>;
}
