import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { NotificationRow } from '@/components/notification-row';
import { PedidoAcciones } from '@/components/pedido-acciones';
import { SolicitudAcciones } from '@/components/solicitud-acciones';
import { AppShell } from '@/components/app-shell';
import { CalloutBanner, PrimaryButton, ScreenState, SectionCard } from '@/components/ui';
import { notificationKey } from '@/lib/notifications';
import { useNotifications } from '@/lib/use-notifications';
import { disablePush as disablePushDevice, enablePush, getPushDeviceState } from '@/lib/push';
import { colors, radius, shadows, spacing, typography } from '@/theme/tokens';
import type { NotificationItem } from '@/types/api';

export default function NotificationsScreen() {
  const { kind, selectKind, items, nextCursor, unread: unreadCount, totalUnread, loading, paging, error, load, more, markRead, markAll } = useNotifications();
  const [openError, setOpenError] = useState('');
  const [pushMessage, setPushMessage] = useState('');
  const [enabling, setEnabling] = useState(false);
  const [pushEnabled, setPushEnabled] = useState(false);
  const [pushAvailable, setPushAvailable] = useState(true);
  const router = useRouter();

  const loadPush = useCallback(async () => {
    const [pushStateResult] = await Promise.allSettled([getPushDeviceState()]);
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
  }, []);

  useFocusEffect(
    useCallback(() => {
      void loadPush();
    }, [loadPush])
  );

  async function open(item: NotificationItem) {
    setOpenError('');
    try { await markRead(item); }
    catch (reason) {
      setOpenError(reason instanceof Error ? reason.message : 'No se pudo abrir el aviso.');
      return;
    }
    if (item.pedido_id) { router.push({ pathname: "/pedido", params: { id: String(item.pedido_id) } }); return; }
    if (item.reserva_id) {
      router.push({ pathname: '/reserva', params: { id: String(item.reserva_id), from: 'notificaciones' } });
    }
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

  return (
    <AppShell
      title="Avisos"
      unread={totalUnread}
      headerRight={
        totalUnread > 0 ? (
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

      <View style={styles.filters}>
        {([{ label: 'Todos', value: undefined }, { label: 'Reservas', value: 'reserva' }, { label: 'Pedidos', value: 'pedido' }] as const).map(filter => (
          <Pressable key={filter.label} onPress={() => { setOpenError(''); selectKind(filter.value); }}
            accessibilityRole="tab" accessibilityState={{ selected: kind === filter.value }}
            style={[styles.filter, kind === filter.value && styles.filterActive]}>
            <Text style={[styles.filterText, kind === filter.value && styles.filterTextActive]}>{filter.label}</Text>
          </Pressable>
        ))}
      </View>
      <View style={styles.listHeaderRow}>
        <View style={styles.unreadTag}>
          <Text style={styles.unreadTagText}>
            {unreadCount === 0 ? 'Sin avisos nuevos' : `${unreadCount} ${unreadCount === 1 ? 'aviso nuevo' : 'avisos nuevos'}`}
          </Text>
        </View>
      </View>

      {openError || (error && items.length > 0) ? <CalloutBanner title={openError || error} tone="info" icon="information" /> : null}

      {loading ? (
        <ScreenState
          loading
          title="Consultando avisos"
          message="Cargando los avisos más recientes."
        />
      ) : error && items.length === 0 ? (
        <ScreenState
          title="Avisos no disponibles"
          message={error}
          actionLabel="Reintentar"
          onAction={() => void load()}
          icon="alert-circle-outline"
        />
      ) : items.length === 0 ? (
        <ScreenState
          title="Todo al día"
          message={kind === 'pedido' ? 'Los pedidos aparecerán aquí.' : kind === 'reserva' ? 'Los avisos de reservas aparecerán aquí.' : 'Las gestiones de reservas y pedidos aparecerán aquí.'}
          icon="check-circle-outline"
        />
      ) : (
        <View style={styles.notificationsList}>
          {items.map((item, index) => (
            <NotificationRow key={notificationKey(item)} item={item} isLast={index === items.length - 1}
              onPress={() => void open(item)} actions={item.entidad_actual?.acciones.length ? (
                item.entidad_actual.tipo === 'pedido'
                  ? <PedidoAcciones id={item.entidad_actual.id} version={Number(item.entidad_actual.version)} acciones={item.entidad_actual.acciones} onChange={() => load(true)} />
                  : <SolicitudAcciones id={item.entidad_actual.id} version={String(item.entidad_actual.version)} onChange={() => load(true)} />
              ) : null} />
          ))}
        </View>
      )}
      {nextCursor ? <PrimaryButton label={paging ? 'Cargando…' : 'Cargar más avisos'} tone="quiet" disabled={paging} onPress={more} /> : null}
    </AppShell>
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
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, marginBottom: spacing.md },
  filter: { paddingHorizontal: spacing.md, paddingVertical: spacing.sm + 2, borderWidth: 1, borderColor: colors.line, borderRadius: radius.sm, backgroundColor: colors.surface },
  filterActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  filterText: { ...typography.badge, color: colors.ink },
  filterTextActive: { color: '#fff' },
});
