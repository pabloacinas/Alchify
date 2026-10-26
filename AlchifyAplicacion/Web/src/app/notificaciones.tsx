import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { PedidoAcciones } from '@/components/pedido-acciones';
import { SolicitudAcciones } from '@/components/solicitud-acciones';
import { AppShell } from '@/components/app-shell';
import { CalloutBanner, PrimaryButton, ScreenState, SectionCard } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { formatPhone, timeAgo, deviceDate, formatReservationTime } from '@/lib/dates';
import { disablePush as disablePushDevice, enablePush, getPushDeviceState } from '@/lib/push';
import { colors, radius, shadows, spacing, typography } from '@/theme/tokens';
import type { NotificationItem } from '@/types/api';

export default function NotificationsScreen() {
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [accionables, setAccionables] = useState(false);
  const [paging, setPaging] = useState(false);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [pushMessage, setPushMessage] = useState('');
  const [enabling, setEnabling] = useState(false);
  const [pushEnabled, setPushEnabled] = useState(false);
  const [pushAvailable, setPushAvailable] = useState(true);
  const router = useRouter();

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    setError('');
    setPushMessage('');

    const [notificationsResult, pushStateResult] = await Promise.allSettled([
      api.notifications(null, accionables),
      getPushDeviceState(),
    ]);

    if (notificationsResult.status === 'fulfilled') {
      const notifications = notificationsResult.value;
      setItems(notifications.items);
      setNextCursor(notifications.next_cursor);
    } else {
      const reason = notificationsResult.reason;
      setError(reason instanceof ApiError ? reason.message : 'No se pudieron cargar los avisos.');
    }
    setLoading(false);

    if (pushStateResult.status === 'fulfilled') {
      const pushState = pushStateResult.value;
      setPushAvailable(pushState.supported);
      setPushEnabled(pushState.enabled);
    } else {
      const reason = pushStateResult.reason;
      setPushAvailable(false);
      setPushEnabled(false);
      setPushMessage(
        reason instanceof Error
          ? reason.message
          : 'No se pudo consultar el estado de las notificaciones.'
      );
    }
  }, [accionables]);

  useFocusEffect(
    useCallback(() => {
      void load();
      const timer = setInterval(() => void load(true), 30000);
      return () => clearInterval(timer);
    }, [load])
  );

  async function open(item: NotificationItem) {
    if (!item.leida) {
      await api.markRead(item.id);
      setItems((current) =>
        current.map((value) => (value.id === item.id ? { ...value, leida: true } : value))
      );
    }
    if (item.pedido_id) { router.push({ pathname: "/pedido", params: { id: String(item.pedido_id) } }); return; }
    if (item.reserva_id) {
      router.push({ pathname: '/reserva', params: { id: String(item.reserva_id), from: 'notificaciones' } });
    }
  }

  async function more() {
    if (!nextCursor || paging) return;
    setPaging(true);
    try {
      const result = await api.notifications(nextCursor, accionables);
      setItems(current => [...current, ...result.items.filter(item => !current.some(x => x.id === item.id))]);
      setNextCursor(result.next_cursor);
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudieron cargar más avisos.'); }
    finally { setPaging(false); }
  }

  async function markAll() {
    await api.markAllRead();
    setItems((current) => current.map((item) => ({ ...item, leida: true })));
  }

  async function activatePush() {
    setEnabling(true);
    setPushMessage('');
    try {
      setPushMessage(await enablePush());
      setPushEnabled(true);
    } catch (reason) {
      setPushMessage(reason instanceof Error ? reason.message : 'No se pudieron activar las notificaciones.');
    } finally {
      setEnabling(false);
    }
  }

  async function disablePush() {
    setEnabling(true);
    setPushMessage('');
    try {
      setPushMessage(await disablePushDevice());
      setPushEnabled(false);
    } catch (reason) {
      setPushMessage(reason instanceof Error ? reason.message : 'No se pudieron pausar las notificaciones.');
    } finally {
      setEnabling(false);
    }
  }

  const unreadCount = items.filter((item) => !item.leida).length;

  return (
    <AppShell
      title="Avisos"
      unread={unreadCount}
      headerRight={
        unreadCount > 0 ? (
          <Pressable
            onPress={markAll}
            style={({ pressed }) => [styles.markAllBtn, pressed && styles.pressed]}
            accessibilityRole="button"
            accessibilityLabel="Marcar todos los avisos como leídos"
          >
            <MaterialCommunityIcons name="check-all" size={16} color={colors.primary} style={{ marginRight: 4 }} />
            <Text style={styles.markAllBtnText}>Marcar leídas</Text>
          </Pressable>
        ) : null
      }
    >
      <SectionCard style={styles.pushCard}>
        <View style={styles.pushCardInner}>
          <View style={styles.pushIconWrap}>
            <MaterialCommunityIcons
              name={pushEnabled ? 'bell-check' : 'bell-ring-outline'}
              size={22}
              color={colors.primary}
            />
          </View>
          <View style={styles.pushTextWrap}>
            <Text style={styles.pushTitle}>
              {!pushAvailable
                ? 'Notificaciones no disponibles'
                : pushEnabled
                  ? 'Notificaciones activas'
                  : 'Activar notificaciones'}
            </Text>
            <Text style={styles.pushSubtitle}>
              {!pushAvailable
                ? 'La bandeja de avisos seguirá funcionando con normalidad.'
                : pushEnabled
                ? 'Recibiendo avisos en este dispositivo.'
                : 'Recibe avisos de reservas y pedidos.'}
            </Text>
          </View>
          <PrimaryButton
            label={
              enabling
                ? 'Guardando…'
                : !pushAvailable
                  ? 'No disponible'
                  : pushEnabled
                    ? 'Pausar'
                    : 'Activar'
            }
            size="sm"
            tone={pushEnabled ? 'quiet' : 'primary'}
            onPress={pushEnabled ? disablePush : activatePush}
            disabled={enabling || !pushAvailable}
          />
        </View>
      </SectionCard>

      {pushMessage ? (
        <CalloutBanner
          title={pushMessage}
          tone={pushEnabled ? 'success' : 'info'}
          icon={pushEnabled ? 'check-circle' : 'information'}
        />
      ) : null}

      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 12 }}>
        <PrimaryButton label="Todos" tone={accionables ? 'quiet' : 'primary'} onPress={() => setAccionables(false)} />
        <PrimaryButton label="Por gestionar" tone={accionables ? 'primary' : 'quiet'} onPress={() => setAccionables(true)} />
      </View>
      <View style={styles.listHeaderRow}>
        <View style={styles.unreadTag}>
          <Text style={styles.unreadTagText}>
            {unreadCount === 0 ? 'Sin avisos pendientes' : `${unreadCount} ${unreadCount === 1 ? 'aviso nuevo' : 'avisos nuevos'}`}
          </Text>
        </View>
      </View>

      {loading ? (
        <ScreenState
          loading
          title="Consultando avisos"
          message="Cargando los avisos más recientes."
        />
      ) : error ? (
        <ScreenState
          title="Avisos no disponibles"
          message={error}
          actionLabel="Reintentar"
          onAction={load}
          icon="alert-circle-outline"
        />
      ) : items.length === 0 ? (
        <ScreenState
          title="Todo al día"
          message="Las gestiones de reservas y pedidos aparecerán aquí."
          icon="check-circle-outline"
        />
      ) : (
        <View style={styles.notificationsList}>
          {items.map((item, index) => (
            <View key={item.id}>
              {item.pedido_id ? <Pressable accessibilityRole="button" accessibilityLabel={`Ver pedido ${String(item.datos.referencia || '')}`} onPress={() => open(item)} style={styles.notifRow}>
                <MaterialCommunityIcons name={item.datos.modalidad === 'domicilio' ? 'truck-delivery-outline' : 'shopping-outline'} size={26} color={colors.primary} />
                <View style={{ flex: 1, gap: 4 }}>
                  <Text style={styles.notifTitle}>Pedido {String(item.datos.referencia || '')} · {item.datos.modalidad === 'domicilio' ? 'A domicilio' : 'Para recoger'}</Text>
                  <Text>{String(item.datos.nombre || '')} · {(Number(item.datos.total_centimos || 0) / 100).toFixed(2)} €</Text>
                  <Text>Estado actual: {item.entidad_actual?.estado.replaceAll('_', ' ') || 'Consultar detalle'}</Text>
                  <Text style={styles.notifTime}>Evento: {item.tipo} · {timeAgo(item.creada_en)}{item.leida ? '' : ' · No leído'}</Text>
                </View>
                <MaterialCommunityIcons name="chevron-right" size={20} color={colors.muted} />
              </Pressable> : <NotificationItemRow item={item} isLast={index === items.length - 1} onPress={() => open(item)} />}
              {item.entidad_actual?.acciones.length ? <View style={{ padding: 12 }}>
                {item.entidad_actual.tipo === 'pedido' ? <PedidoAcciones id={item.entidad_actual.id} version={Number(item.entidad_actual.version)} acciones={item.entidad_actual.acciones} onChange={() => load(true)} />
                  : <SolicitudAcciones id={item.entidad_actual.id} version={String(item.entidad_actual.version)} onChange={() => load(true)} />}
              </View> : null}
            </View>
          ))}
        </View>
      )}
      {nextCursor ? <PrimaryButton label={paging ? 'Cargando…' : 'Cargar más avisos'} tone="quiet" disabled={paging} onPress={more} /> : null}
    </AppShell>
  );
}

function NotificationItemRow({
  item,
  isLast,
  onPress,
}: {
  item: NotificationItem;
  isLast: boolean;
  onPress: () => void;
}) {
  const data = (item.datos || {}) as Record<string, any>;
  const observations = typeof data.observaciones === 'string' ? data.observaciones.trim() : '';
  const originLabels = { voz: 'Llamada', whatsapp: 'WhatsApp', aplicacion: 'Manual', asistente_textual: 'Asistente textual' };
  const origin = originLabels[data.origen_reserva as NotificationItem['origen']]
    || originLabels[item.origen];
  const location = typeof data.ubicacion === 'string' && data.ubicacion.trim()
    ? data.ubicacion.trim()
    : typeof data.ubicacion_id === 'string'
      ? data.ubicacion_id
      : '';
  const code = typeof data.codigo_confirmacion === 'string' ? data.codigo_confirmacion : '';
  const codeLabel = code ? `Código ${code}` : item.tipo === 'solicitud' ? 'Código pendiente' : '';

  const config = {
    enviado: { title: 'Pedido enviado', icon: 'truck-delivery-outline' as const, color: colors.primary, bg: colors.primarySubtle },
    listo_para_recoger: { title: 'Pedido listo para recoger', icon: 'shopping-outline' as const, color: colors.success, bg: colors.successBg },
    alta: { title: 'Nueva reserva', icon: 'calendar-plus' as const, color: colors.success, bg: colors.successBg },
    modificacion: { title: 'Reserva modificada', icon: 'calendar-edit' as const, color: colors.primary, bg: colors.primarySubtle },
    cancelacion: { title: 'Reserva cancelada', icon: 'calendar-remove' as const, color: colors.danger, bg: colors.dangerBg },
    solicitud: { title: 'Nueva solicitud', icon: 'clipboard-clock-outline' as const, color: colors.warning, bg: colors.warningBg },
    aceptacion: { title: 'Solicitud aceptada', icon: 'check-circle-outline' as const, color: colors.success, bg: colors.successBg },
    rechazo: { title: 'Solicitud rechazada', icon: 'close-circle-outline' as const, color: colors.danger, bg: colors.dangerBg },
  }[item.tipo] || {
    title: 'Actualización',
    icon: 'bell-outline' as const,
    color: colors.muted,
    bg: colors.surfaceSubtle,
  };

  const tablesDisplay = Array.isArray(data.mesas) && data.mesas.length > 0
    ? data.mesas.map((mesa: { id: number }) => `M${mesa.id}`).join(' + ')
    : Array.isArray(data.mesa_ids) && data.mesa_ids.length > 0
    ? data.mesa_ids.map((id: number) => `M${id}`).join(' + ')
    : item.tipo === 'solicitud' || data.estado === 'pendiente'
      ? 'Pendiente de asignación'
      : 'Asignación automática';

  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [
        styles.notifRow,
        !item.leida && styles.notifRowUnread,
        observations ? { backgroundColor: colors.warningBg } : null,
        isLast && styles.notifRowLast,
        pressed && styles.notifRowPressed,
      ]}
      accessibilityRole="button"
      accessibilityLabel={`${config.title} para ${data.nombre || 'cliente'}, ${timeAgo(item.creada_en)}`}
    >
      <View style={[styles.notifIconCircle, { backgroundColor: config.bg }]}>
        <MaterialCommunityIcons name={config.icon} size={20} color={config.color} />
      </View>

      <View style={styles.notifBody}>
        <View style={styles.notifHead}>
          <Text style={[styles.notifTitle, !item.leida && styles.notifTitleUnread]}>
            {config.title}
          </Text>
          <Text style={styles.notifTime}>{timeAgo(item.creada_en)}</Text>
        </View>

        <View style={styles.notifContent}>
          <View style={styles.notifDetails}>
            <Text style={styles.notifGuestName} numberOfLines={1}>
              {String(data.nombre || 'Reserva')}
            </Text>

            <View style={styles.notifMetaRow}>
              <Text style={styles.notifMetaText}>
                {String(data.personas || '2')} comensales · {typeof data.inicio === 'string' ? deviceDate(data.inicio) : String(data.fecha || '')} {typeof data.inicio === 'string' ? formatReservationTime(data.inicio) : String(data.hora || '')}
              </Text>
              <Text style={styles.notifMetaDot}>·</Text>
              <Text style={styles.notifMetaTables}>{tablesDisplay}</Text>
              {location ? <Text style={styles.notifMetaText}>· Zona {location}</Text> : null}
              {codeLabel ? <Text style={styles.notifMetaText}>· {codeLabel}</Text> : null}
              {origin ? <Text style={styles.notifOrigin}>· Origen {origin}</Text> : null}
            </View>

            {data.telefono ? (
              <Text style={styles.notifPhone}>{formatPhone(String(data.telefono))}</Text>
            ) : null}
          </View>
          {observations ? (
            <View style={styles.notifObservations}>
              <Text style={styles.notifObservationsTitle} numberOfLines={1}>⚠️ Observaciones</Text>
              <Text style={styles.notifObservationsPreview} numberOfLines={1}>{observations}</Text>
            </View>
          ) : null}
        </View>
      </View>

      {!item.leida ? (
        <View style={styles.unreadDot} accessibilityLabel="No leído" />
      ) : (
        <MaterialCommunityIcons name="chevron-right" size={20} color={colors.mutedLight} />
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  pressed: { opacity: 0.75 },
  markAllBtn: { flexDirection: 'row', alignItems: 'center', backgroundColor: colors.surface, paddingHorizontal: spacing.md, paddingVertical: spacing.xs + 2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.line },
  markAllBtnText: { fontFamily: typography.fontFamily, fontSize: 12, fontWeight: '700', color: colors.primary },
  pushCard: { marginBottom: spacing.md },
  pushCardInner: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, flexWrap: 'wrap' },
  pushIconWrap: { width: 44, height: 44, borderRadius: radius.sm, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center' },
  pushTextWrap: { flex: 1, minWidth: 200, gap: 2 },
  pushTitle: { fontFamily: typography.fontFamily, fontSize: 15, fontWeight: '700', color: colors.ink },
  pushSubtitle: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.muted, lineHeight: 18 },
  listHeaderRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: spacing.xs, marginBottom: spacing.xs },
  unreadTag: { paddingHorizontal: spacing.xs },
  unreadTagText: { fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '700', color: colors.inkSecondary },
  notificationsList: { backgroundColor: colors.surface, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.line, overflow: 'hidden', ...shadows.sm },
  notifRow: { flexDirection: 'row', alignItems: 'center', paddingVertical: spacing.md, paddingHorizontal: spacing.lg, borderBottomWidth: 1, borderBottomColor: colors.lineSubtle, backgroundColor: colors.surface, gap: spacing.md },
  notifRowUnread: { backgroundColor: '#FCFAF5' },
  notifRowLast: { borderBottomWidth: 0 },
  notifRowPressed: { backgroundColor: colors.surfaceHighlight },
  notifIconCircle: { width: 40, height: 40, borderRadius: radius.sm, alignItems: 'center', justifyContent: 'center' },
  notifBody: { flex: 1, minWidth: 0, gap: 2 },
  notifContent: { flexDirection: 'row', alignItems: 'center', gap: spacing.lg },
  notifDetails: { flex: 1, minWidth: 0, gap: 2 },
  notifObservations: { width: '32%', minWidth: 96, maxWidth: 360, minHeight: 38, justifyContent: 'center', gap: 2 },
  notifObservationsTitle: { ...typography.badge, color: colors.warning },
  notifObservationsPreview: { ...typography.caption, color: colors.ink },
  notifHead: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  notifTitle: { fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '600', color: colors.inkSecondary },
  notifTitleUnread: { fontWeight: '800', color: colors.ink },
  notifTime: { fontFamily: typography.fontFamily, fontSize: 12, color: colors.muted },
  notifGuestName: { fontFamily: typography.fontFamily, fontSize: 15, fontWeight: '700', color: colors.ink },
  notifOrigin: { fontFamily: typography.fontFamily, fontSize: 11, fontWeight: '700', color: colors.muted },
  notifMetaRow: { flexDirection: 'row', alignItems: 'center', gap: 4, flexWrap: 'wrap' },
  notifMetaText: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.inkSecondary },
  notifMetaTables: { fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '600', color: colors.primary },
  notifMetaDot: { color: colors.mutedLight, fontSize: 11 },
  notifPhone: { fontFamily: typography.fontFamily, fontSize: 12, color: colors.muted, fontVariant: ['tabular-nums'] },
  unreadDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.primary },
});
