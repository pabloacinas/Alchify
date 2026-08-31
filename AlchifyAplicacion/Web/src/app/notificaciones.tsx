import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, PrimaryButton, ScreenState, SectionCard } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { formatPhone, timeAgo } from '@/lib/dates';
import { enablePush } from '@/lib/push';
import { colors, radius, shadows, spacing, typography } from '@/theme/tokens';
import type { NotificationItem } from '@/types/api';

export default function NotificationsScreen() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [pushMessage, setPushMessage] = useState('');
  const [enabling, setEnabling] = useState(false);
  const [pushEnabled, setPushEnabled] = useState(false);
  const router = useRouter();

  const load = useCallback(async () => {
    setError('');
    try {
      const [notifications, configuration] = await Promise.all([
        api.notifications(),
        api.pushConfiguration(),
      ]);
      setItems(notifications.items);
      setPushEnabled(configuration.enabled);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudieron cargar los avisos.');
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

  async function open(item: NotificationItem) {
    if (!item.leida) {
      await api.markRead(item.id);
      setItems((current) =>
        current.map((value) => (value.id === item.id ? { ...value, leida: true } : value))
      );
    }
    if (item.reserva_id) {
      router.push({ pathname: '/reserva', params: { id: String(item.reserva_id) } });
    }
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
      await api.updatePushConfiguration(false);
      setPushEnabled(false);
      setPushMessage('Avisos push pausados para este dispositivo.');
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
      subtitle="Historial de cambios en las reservas"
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
      {/* Push Notification Banner */}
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
              {pushEnabled ? 'Notificaciones activas' : 'Activar notificaciones'}
            </Text>
            <Text style={styles.pushSubtitle}>
              {pushEnabled
                ? 'Recibirás avisos inmediatos en este dispositivo con cada cambio gestionado por Alchify.'
                : 'Recibe avisos aunque la app esté cerrada cuando haya nuevas reservas o cancelaciones.'}
            </Text>
          </View>
          <PrimaryButton
            label={enabling ? 'Guardando…' : pushEnabled ? 'Pausar' : 'Activar'}
            size="sm"
            tone={pushEnabled ? 'quiet' : 'primary'}
            onPress={pushEnabled ? disablePush : activatePush}
            disabled={enabling}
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

      {/* Unread Counter Bar */}
      <View style={styles.listHeaderRow}>
        <View style={styles.unreadTag}>
          <Text style={styles.unreadTagText}>
            {unreadCount === 0 ? 'Sin avisos pendientes' : `${unreadCount} ${unreadCount === 1 ? 'aviso nuevo' : 'avisos nuevos'}`}
          </Text>
        </View>
      </View>

      {/* Main Notification Content */}
      {loading ? (
        <ScreenState
          loading
          title="Consultando avisos"
          message="Buscando la actividad más reciente del asistente..."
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
          message="Las altas, modificaciones y cancelaciones de reservas aparecerán aquí."
          icon="check-circle-outline"
        />
      ) : (
        <View style={styles.notificationsList}>
          {items.map((item, index) => (
            <NotificationItemRow
              key={item.id}
              item={item}
              isLast={index === items.length - 1}
              onPress={() => open(item)}
            />
          ))}
        </View>
      )}
    </AppShell>
  );
}

// ==========================================
// NOTIFICATION ITEM ROW
// ==========================================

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

  const config = {
    alta: {
      title: 'Nueva reserva',
      icon: 'calendar-plus' as const,
      color: colors.success,
      bg: colors.successBg,
    },
    modificacion: {
      title: 'Reserva modificada',
      icon: 'calendar-edit' as const,
      color: colors.primary,
      bg: colors.primarySubtle,
    },
    cancelacion: {
      title: 'Reserva cancelada',
      icon: 'calendar-remove' as const,
      color: colors.danger,
      bg: colors.dangerBg,
    },
    solicitud: {
      title: 'Nueva solicitud',
      icon: 'clipboard-clock-outline' as const,
      color: colors.warning,
      bg: colors.warningBg,
    },
    aceptacion: {
      title: 'Solicitud aceptada',
      icon: 'check-circle-outline' as const,
      color: colors.success,
      bg: colors.successBg,
    },
    rechazo: {
      title: 'Solicitud rechazada',
      icon: 'close-circle-outline' as const,
      color: colors.danger,
      bg: colors.dangerBg,
    },
  }[item.tipo] || {
    title: 'Actualización',
    icon: 'bell-outline' as const,
    color: colors.muted,
    bg: colors.surfaceSubtle,
  };

  const tablesDisplay = Array.isArray(data.mesa_ids) && data.mesa_ids.length > 0
    ? data.mesa_ids.map((id: number) => `M${id}`).join(' + ')
    : 'Asignación automática';
  const originLabel = item.origen === 'aplicacion' ? 'Aplicación' : 'Alchify';

  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [
        styles.notifRow,
        !item.leida && styles.notifRowUnread,
        isLast && styles.notifRowLast,
        pressed && styles.notifRowPressed,
      ]}
      accessibilityRole="button"
      accessibilityLabel={`${config.title} para ${data.nombre || 'cliente'}, ${timeAgo(item.creada_en)}`}
    >
      {/* Icon Badge */}
      <View style={[styles.notifIconCircle, { backgroundColor: config.bg }]}>
        <MaterialCommunityIcons name={config.icon} size={20} color={config.color} />
      </View>

      {/* Main Body */}
      <View style={styles.notifBody}>
        <View style={styles.notifHead}>
          <Text style={[styles.notifTitle, !item.leida && styles.notifTitleUnread]}>
            {config.title}
          </Text>
          <Text style={styles.notifTime}>{timeAgo(item.creada_en)}</Text>
        </View>

        <Text style={styles.notifGuestName} numberOfLines={1}>
          {String(data.nombre || 'Reserva')}
        </Text>

        <Text style={styles.notifOrigin}>{originLabel}</Text>

        <View style={styles.notifMetaRow}>
          <Text style={styles.notifMetaText}>
            {String(data.personas || '2')} pax · {String(data.fecha || '')} {String(data.hora || '')}
          </Text>
          <Text style={styles.notifMetaDot}>·</Text>
          <Text style={styles.notifMetaTables}>{tablesDisplay}</Text>
        </View>

        {data.telefono ? (
          <Text style={styles.notifPhone}>{formatPhone(String(data.telefono))}</Text>
        ) : null}
      </View>

      {/* Unread indicator dot */}
      {!item.leida ? (
        <View style={styles.unreadDot} accessibilityLabel="No leído" />
      ) : (
        <MaterialCommunityIcons name="chevron-right" size={20} color={colors.mutedLight} />
      )}
    </Pressable>
  );
}

// ==========================================
// STYLES
// ==========================================

const styles = StyleSheet.create({
  pressed: {
    opacity: 0.75,
  },

  // Mark all button
  markAllBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.xs + 2,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.line,
  },
  markAllBtnText: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '700',
    color: colors.primary,
  },

  // Push Card
  pushCard: {
    marginBottom: spacing.md,
  },
  pushCardInner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    flexWrap: 'wrap',
  },
  pushIconWrap: {
    width: 44,
    height: 44,
    borderRadius: radius.sm,
    backgroundColor: colors.primarySubtle,
    alignItems: 'center',
    justifyContent: 'center',
  },
  pushTextWrap: {
    flex: 1,
    minWidth: 200,
    gap: 2,
  },
  pushTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '700',
    color: colors.ink,
  },
  pushSubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.muted,
    lineHeight: 18,
  },

  // Unread Header Tag
  listHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: spacing.xs,
    marginBottom: spacing.xs,
  },
  unreadTag: {
    paddingHorizontal: spacing.xs,
  },
  unreadTagText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '700',
    color: colors.inkSecondary,
  },

  // Notifications List & Rows
  notificationsList: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.line,
    overflow: 'hidden',
    ...shadows.sm,
  },
  notifRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.lg,
    borderBottomWidth: 1,
    borderBottomColor: colors.lineSubtle,
    backgroundColor: colors.surface,
    gap: spacing.md,
  },
  notifRowUnread: {
    backgroundColor: '#FCFAF5',
  },
  notifRowLast: {
    borderBottomWidth: 0,
  },
  notifRowPressed: {
    backgroundColor: colors.surfaceHighlight,
  },
  notifIconCircle: {
    width: 40,
    height: 40,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  notifBody: {
    flex: 1,
    gap: 2,
  },
  notifHead: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  notifTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.inkSecondary,
  },
  notifTitleUnread: {
    fontWeight: '800',
    color: colors.ink,
  },
  notifTime: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
  },
  notifGuestName: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '700',
    color: colors.ink,
  },
  notifOrigin: {
    fontFamily: typography.fontFamily,
    fontSize: 11,
    fontWeight: '700',
    color: colors.muted,
  },
  notifMetaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    flexWrap: 'wrap',
  },
  notifMetaText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.inkSecondary,
  },
  notifMetaTables: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.primary,
  },
  notifMetaDot: {
    color: colors.mutedLight,
    fontSize: 11,
  },
  notifPhone: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
    fontVariant: ['tabular-nums'],
  },
  unreadDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: colors.primary,
  },
});
