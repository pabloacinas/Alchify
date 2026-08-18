import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { PrimaryButton, ScreenState } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { timeAgo } from '@/lib/dates';
import { enablePush } from '@/lib/push';
import { colors, radius, spacing, touchTarget } from '@/theme/tokens';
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
      const [notifications, configuration] = await Promise.all([api.notifications(), api.pushConfiguration()]);
      setItems(notifications.items);
      setPushEnabled(configuration.enabled);
    }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : 'No se pudieron cargar los avisos.'); }
    finally { setLoading(false); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  async function open(item: NotificationItem) {
    if (!item.leida) {
      await api.markRead(item.id);
      setItems((current) => current.map((value) => value.id === item.id ? { ...value, leida: true } : value));
    }
    if (item.reserva_id) router.push({ pathname: '/reserva', params: { id: String(item.reserva_id) } });
  }

  async function markAll() {
    await api.markAllRead();
    setItems((current) => current.map((item) => ({ ...item, leida: true })));
  }

  async function activatePush() {
    setEnabling(true); setPushMessage('');
    try { setPushMessage(await enablePush()); setPushEnabled(true); }
    catch (reason) { setPushMessage(reason instanceof Error ? reason.message : 'No se pudo activar el push.'); }
    finally { setEnabling(false); }
  }

  async function disablePush() {
    setEnabling(true); setPushMessage('');
    try { await api.updatePushConfiguration(false); setPushEnabled(false); setPushMessage('Avisos push pausados para la cuenta.'); }
    catch (reason) { setPushMessage(reason instanceof Error ? reason.message : 'No se pudo pausar el push.'); }
    finally { setEnabling(false); }
  }

  const unread = items.filter((item) => !item.leida).length;
  return (
    <AppShell title="Centro de avisos" subtitle="Cambios realizados por Alchify" unread={unread}>
      <View style={styles.controls}>
        <View style={styles.pushCopy}><Text style={styles.pushTitle}>Avisos aunque la app esté cerrada</Text><Text style={styles.muted}>El permiso sólo se solicita al pulsar el botón.</Text></View>
        <PrimaryButton label={enabling ? 'Actualizando…' : pushEnabled ? 'Pausar push' : 'Activar push'} onPress={pushEnabled ? disablePush : activatePush} disabled={enabling} tone="quiet" />
      </View>
      {pushMessage ? <Text accessibilityLiveRegion="polite" style={styles.pushMessage}>{pushMessage}</Text> : null}
      <View style={styles.listHeading}><Text style={styles.count}>{unread} sin leer</Text>{unread ? <Pressable onPress={markAll} style={styles.markAll}><Text style={styles.markAllText}>Marcar todas</Text></Pressable> : null}</View>
      {loading ? <ScreenState loading title="Consultando avisos" message="Buscando cambios recientes del asistente." /> : error ? (
        <ScreenState title="Avisos no disponibles" message={error} actionLabel="Reintentar" onAction={load} />
      ) : items.length === 0 ? (
        <ScreenState title="Sin avisos todavía" message="Las nuevas reservas y cambios hechos por Alchify aparecerán aquí." />
      ) : <View style={styles.list}>{items.map((item) => <NotificationRow key={item.id} item={item} onPress={() => open(item)} />)}</View>}
    </AppShell>
  );
}

function NotificationRow({ item, onPress }: { item: NotificationItem; onPress: () => void }) {
  const data = item.datos;
  const title = item.tipo === 'alta' ? 'Nueva reserva' : item.tipo === 'modificacion' ? 'Reserva modificada' : 'Reserva cancelada';
  const tables = Array.isArray(data.mesa_ids) ? data.mesa_ids.map((id) => `M${id}`).join(' · ') : 'Sin mesas';
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [styles.row, !item.leida && styles.unread, pressed && styles.pressed]} accessibilityRole="link">
      <View style={styles.iconWrap}><MaterialCommunityIcons name={item.tipo === 'alta' ? 'calendar-plus' : item.tipo === 'modificacion' ? 'calendar-edit' : 'calendar-remove'} size={23} color={item.leida ? colors.muted : colors.copper} /></View>
      <View style={styles.body}>
        <View style={styles.rowHead}><Text style={styles.title}>{title}</Text><Text style={styles.when}>{timeAgo(item.creada_en)}</Text></View>
        <Text style={styles.name}>{String(data.nombre || 'Reserva')}</Text>
        <Text style={styles.detail}>{String(data.telefono || '')} · {String(data.fecha || '')} {String(data.hora || '')} · {String(data.personas || '')} pax</Text>
        <Text style={styles.detail}>Zona {String(data.ubicacion_id || '')} · {tables}</Text>
      </View>
      {!item.leida ? <View style={styles.dot} accessibilityLabel="Sin leer" /> : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  controls: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.lg, flexWrap: 'wrap', borderTopWidth: 2, borderTopColor: colors.charcoal, borderBottomWidth: 1, borderBottomColor: colors.line, paddingVertical: spacing.lg },
  pushCopy: { flex: 1, minWidth: 220 }, pushTitle: { color: colors.ink, fontWeight: '900', fontSize: 16 }, muted: { color: colors.muted, fontSize: 13, marginTop: spacing.xs }, pushMessage: { color: colors.copperDark, marginTop: spacing.md, fontWeight: '700' },
  listHeading: { minHeight: 58, flexDirection: 'row', alignItems: 'center', borderBottomWidth: 1, borderBottomColor: colors.line }, count: { color: colors.ink, fontWeight: '900' }, markAll: { marginLeft: 'auto', minHeight: touchTarget, justifyContent: 'center', paddingHorizontal: spacing.md }, markAllText: { color: colors.copperDark, fontWeight: '900' },
  list: { borderTopWidth: 1, borderTopColor: colors.line }, row: { minHeight: 118, flexDirection: 'row', alignItems: 'flex-start', gap: spacing.md, paddingVertical: spacing.lg, paddingHorizontal: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.line }, unread: { backgroundColor: '#FFF9ED' }, pressed: { backgroundColor: colors.ivoryDeep },
  iconWrap: { width: touchTarget, height: touchTarget, borderRadius: radius.pill, backgroundColor: colors.ivoryDeep, alignItems: 'center', justifyContent: 'center' }, body: { flex: 1, gap: spacing.xs }, rowHead: { flexDirection: 'row', gap: spacing.md, justifyContent: 'space-between' }, title: { color: colors.ink, fontWeight: '900' }, when: { color: colors.muted, fontSize: 12 }, name: { color: colors.ink, fontSize: 16, fontWeight: '700' }, detail: { color: colors.muted, fontSize: 13, lineHeight: 18 }, dot: { width: 10, height: 10, borderRadius: radius.pill, backgroundColor: colors.copper, marginTop: spacing.sm },
});
