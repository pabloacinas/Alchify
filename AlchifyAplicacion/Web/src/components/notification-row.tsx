import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import type { ComponentProps, ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';

import { deviceDate, formatPhone, formatReservationTime, timeAgo } from '@/lib/dates';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { NotificationItem } from '@/types/api';

type Appearance = {
  title: string;
  icon: ComponentProps<typeof MaterialCommunityIcons>['name'];
  color: string;
  bg: string;
};

const reservationAppearances: Partial<Record<NotificationItem['tipo'], Appearance>> = {
  alta: { title: 'Nueva reserva', icon: 'calendar-plus', color: colors.success, bg: colors.successBg },
  modificacion: { title: 'Reserva modificada', icon: 'calendar-edit', color: colors.primary, bg: colors.primarySubtle },
  cancelacion: { title: 'Reserva cancelada', icon: 'calendar-remove', color: colors.danger, bg: colors.dangerBg },
  solicitud: { title: 'Nueva solicitud', icon: 'clipboard-clock-outline', color: colors.warning, bg: colors.warningBg },
  aceptacion: { title: 'Solicitud aceptada', icon: 'check-circle-outline', color: colors.success, bg: colors.successBg },
  rechazo: { title: 'Solicitud rechazada', icon: 'close-circle-outline', color: colors.danger, bg: colors.dangerBg },
};

const orderTitles: Record<string, string> = {
  pendiente: 'Pedido pendiente', en_preparacion: 'Pedido en preparación',
  listo_para_recoger: 'Pedido listo para recoger', enviado: 'Pedido enviado', rechazado: 'Pedido rechazado',
};
const originLabels: Record<string, string> = {
  voz: 'Llamada', whatsapp: 'WhatsApp', aplicacion: 'Manual', asistente_textual: 'Asistente textual',
};
const text = (value: unknown) => typeof value === 'string' ? value.trim() : '';
const euros = new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' });

export function NotificationRow({ item, isLast, onPress, actions }: {
  item: NotificationItem; isLast: boolean; onPress: () => void; actions?: ReactNode;
}) {
  const { width } = useWindowDimensions();
  const compact = width < 640;
  const data = item.datos;
  const isOrder = Boolean(item.pedido_id);
  const observations = isOrder ? '' : text(data.observaciones);
  const state = item.entidad_actual?.estado || text(data.estado);
  const modality = item.entidad_actual?.modalidad || text(data.modalidad);
  const completed = state === 'listo_para_recoger' || state === 'enviado';
  const config: Appearance = isOrder ? {
    title: orderTitles[state] || 'Pedido',
    icon: modality === 'domicilio' ? 'truck-delivery-outline' : 'shopping-outline',
    color: state === 'rechazado' ? colors.danger : completed ? colors.success : state === 'pendiente' ? colors.warning : colors.primary,
    bg: state === 'rechazado' ? colors.dangerBg : completed ? colors.successBg : state === 'pendiente' ? colors.warningBg : colors.primarySubtle,
  } : reservationAppearances[item.tipo] || {
    title: 'Actualización de reserva', icon: 'bell-outline', color: colors.muted, bg: colors.surfaceSubtle,
  };
  // El origen del evento puede ser Manual tras una decisión; el del pedido no cambia.
  const originKey = isOrder
    ? text(data.origen) || (item.origen === 'voz' || item.origen === 'whatsapp' ? item.origen : '')
    : text(data.origen_reserva) || item.origen;
  const origin = originLabels[originKey];
  const code = text(isOrder ? data.referencia : data.codigo_confirmacion);
  const location = text(data.ubicacion) || text(data.ubicacion_id);
  const tables = Array.isArray(data.mesas) && data.mesas.length
    ? data.mesas.map((mesa: { id: number }) => `M${mesa.id}`).join(' + ')
    : Array.isArray(data.mesa_ids) && data.mesa_ids.length
      ? data.mesa_ids.map(id => `M${id}`).join(' + ')
      : item.tipo === 'solicitud' || data.estado === 'pendiente' ? 'Pendiente de asignación' : '';
  const reservationDate = typeof data.inicio === 'string'
    ? `${deviceDate(data.inicio)} ${formatReservationTime(data.inicio)}`.trim()
    : [text(data.fecha), text(data.hora)].filter(Boolean).join(' ');
  const details = isOrder ? [
    modality === 'domicilio' ? 'A domicilio' : modality === 'recogida' ? 'Para recoger' : '',
    typeof data.total_centimos === 'number' && Number.isFinite(data.total_centimos) ? euros.format(data.total_centimos / 100) : '',
  ] : [
    [typeof data.personas === 'number' ? `${data.personas} comensales` : '', reservationDate].filter(Boolean).join(' · '),
    tables, location ? `Zona ${location}` : '',
  ];
  const metadata = [...details, code ? `Código ${code}` : !isOrder && item.tipo === 'solicitud' ? 'Código pendiente' : '', origin ? `Origen ${origin}` : ''].filter(Boolean);

  return (
    <View style={[
      styles.block, !item.leida && styles.unread, observations ? styles.observationsBackground : null,
      isLast && styles.last,
    ]}>
      <Pressable onPress={onPress} style={({ pressed }) => [styles.row, compact && styles.rowCompact, pressed && styles.pressed]}
        accessibilityRole="button" accessibilityLabel={`${config.title} para ${text(data.nombre) || 'cliente'}, ${timeAgo(item.creada_en)}`}>
        <View style={[styles.icon, { backgroundColor: config.bg }]}>
          <MaterialCommunityIcons name={config.icon} size={20} color={config.color} />
        </View>
        <View style={styles.body}>
          <View style={styles.head}>
            <Text style={[styles.title, !item.leida && styles.titleUnread]}>{config.title}</Text>
            <Text style={styles.time}>{timeAgo(item.creada_en)}</Text>
          </View>
          <View style={[styles.content, compact && styles.contentCompact]}>
            <View style={styles.details}>
              <Text style={styles.name}>{text(data.nombre) || 'Cliente'}</Text>
              {metadata.length ? <Text style={styles.metadata}>{metadata.join(' · ')}</Text> : null}
              {text(data.telefono) ? <Text style={styles.phone}>{formatPhone(text(data.telefono))}</Text> : null}
            </View>
            {observations ? <View style={[styles.observations, compact && styles.observationsCompact]}>
              <Text style={styles.observationsTitle}>⚠️ Observaciones</Text>
              <Text style={styles.observationsPreview} numberOfLines={compact ? 2 : 1}>{observations}</Text>
            </View> : null}
          </View>
        </View>
        {!item.leida ? <View style={styles.unreadDot} accessibilityLabel="Aviso nuevo" />
          : <MaterialCommunityIcons name="chevron-right" size={20} color={colors.mutedLight} />}
      </Pressable>
      {actions ? <View style={[styles.actions, compact && styles.actionsCompact]}>{actions}</View> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  block: { borderBottomWidth: 1, borderBottomColor: colors.lineSubtle, backgroundColor: colors.surface },
  unread: { backgroundColor: '#FCFAF5' },
  observationsBackground: { backgroundColor: colors.warningBg },
  last: { borderBottomWidth: 0 },
  row: { flexDirection: 'row', alignItems: 'center', paddingVertical: spacing.md, paddingHorizontal: spacing.lg, gap: spacing.md },
  rowCompact: { paddingHorizontal: spacing.md, gap: spacing.sm },
  pressed: { backgroundColor: colors.surfaceHighlight },
  icon: { width: 40, height: 40, flexShrink: 0, borderRadius: radius.sm, alignItems: 'center', justifyContent: 'center' },
  body: { flex: 1, minWidth: 0, gap: 2 },
  head: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between', gap: spacing.sm, flexWrap: 'wrap' },
  title: { fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '600', color: colors.inkSecondary, flexShrink: 1 },
  titleUnread: { fontWeight: '800', color: colors.ink },
  time: { fontFamily: typography.fontFamily, fontSize: 12, color: colors.muted, marginLeft: 'auto' },
  content: { flexDirection: 'row', alignItems: 'center', gap: spacing.lg },
  contentCompact: { flexDirection: 'column', alignItems: 'stretch', gap: spacing.sm },
  details: { flex: 1, minWidth: 0, gap: 2 },
  name: { fontFamily: typography.fontFamily, fontSize: 15, fontWeight: '700', color: colors.ink },
  metadata: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.inkSecondary, lineHeight: 19 },
  phone: { fontFamily: typography.fontFamily, fontSize: 12, color: colors.muted, fontVariant: ['tabular-nums'] },
  observations: { width: '32%', minWidth: 96, maxWidth: 360, gap: 2 },
  observationsCompact: { width: '100%', maxWidth: '100%' },
  observationsTitle: { ...typography.badge, color: colors.warning },
  observationsPreview: { ...typography.caption, color: colors.ink },
  unreadDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.primary, flexShrink: 0 },
  actions: { paddingLeft: spacing.lg + 40 + spacing.md, paddingRight: spacing.lg, paddingBottom: spacing.md },
  actionsCompact: { paddingLeft: spacing.md + 40 + spacing.sm, paddingRight: spacing.md },
});
