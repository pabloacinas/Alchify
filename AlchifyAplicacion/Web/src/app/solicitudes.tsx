import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { ObservationsNotice } from '@/components/observations-notice';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, ScreenState, SegmentedControl, StatusBadge } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { formatPhone, friendlyDate, timeAgo, deviceDate, deviceReservationTime } from '@/lib/dates';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { Reservation } from '@/types/api';

type RequestTab = 'pendientes' | 'historial';

export default function RequestsScreen() {
  const [tab, setTab] = useState<RequestTab>('pendientes');
  const [items, setItems] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const router = useRouter();

  const load = useCallback(async () => {
    setError('');
    try {
      const loadStatus = async (estado: 'pendiente' | 'confirmada' | 'cancelada' | 'finalizada') => {
        const result: Reservation[] = [];
        let cursor: string | null = null;
        const seenCursors = new Set<string>();
        do {
          const response = await api.requests({
            estado,
            limit: '100',
            ...(cursor ? { cursor } : {}),
          });
          result.push(...response.items);
          if (!response.next_cursor || seenCursors.has(response.next_cursor)) break;
          seenCursors.add(response.next_cursor);
          cursor = response.next_cursor;
        } while (cursor);
        return result;
      };
      const [pendingItems, confirmedItems, cancelledItems, finishedItems] = await Promise.all([
        loadStatus('pendiente'),
        loadStatus('confirmada'),
        loadStatus('cancelada'),
        loadStatus('finalizada'),
      ]);
      const merged = [...pendingItems, ...confirmedItems, ...cancelledItems, ...finishedItems]
        .sort((left, right) => new Date(right.creado_en).getTime() - new Date(left.creado_en).getTime());
      setItems(merged);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudieron cargar las solicitudes.');
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const pending = useMemo(() => items.filter((item) => item.estado === 'pendiente'), [items]);
  const history = useMemo(() => items.filter((item) => item.estado !== 'pendiente'), [items]);
  const visible = tab === 'pendientes' ? pending : history;

  return (
    <AppShell
      title="Solicitudes"
      subtitle="Decisiones pendientes del equipo del restaurante"
      headerRight={pending.length ? <View style={styles.count}><Text style={styles.countText}>{pending.length}</Text></View> : undefined}
    >
      <View style={styles.toolbar}>
        <SegmentedControl
          selected={tab}
          onSelect={setTab}
          options={[
            { value: 'pendientes', label: `Pendientes (${pending.length})`, icon: 'clock-alert-outline' },
            { value: 'historial', label: 'Historial', icon: 'history' },
          ]}
        />
        <Pressable onPress={load} accessibilityRole="button" accessibilityLabel="Actualizar solicitudes" style={({ pressed }) => [styles.refresh, pressed && styles.pressed]}>
          <MaterialCommunityIcons name="refresh" size={20} color={colors.ink} />
          <Text style={styles.refreshText}>Actualizar</Text>
        </Pressable>
      </View>

      {tab === 'pendientes' ? (
        <CalloutBanner
          tone="warning"
          title="Pendientes de confirmación del restaurante"
          message="Estas solicitudes no bloquean mesas. Al aceptarlas, se comprueba disponibilidad y se asignan mesas; si no hay capacidad, siguen pendientes."
          icon="table-alert"
        />
      ) : null}

      {error ? <CalloutBanner tone="danger" title={error} message="Comprueba la conexión y vuelve a intentarlo." /> : null}
      {loading ? (
        <ScreenState loading title="Abriendo la bandeja" message="Recuperando las solicitudes del restaurante…" />
      ) : visible.length === 0 ? (
        <ScreenState
          icon={tab === 'pendientes' ? 'check-all' : 'history'}
          title={tab === 'pendientes' ? 'Todo está atendido' : 'Todavía no hay historial'}
          message={tab === 'pendientes' ? 'Las nuevas solicitudes aparecerán aquí en cuanto lleguen.' : 'Las decisiones aceptadas o rechazadas aparecerán en esta pestaña.'}
          actionLabel="Actualizar"
          onAction={load}
        />
      ) : (
        <View style={styles.list} accessibilityRole="list">
          {visible.map((item) => (
            <Pressable
              key={item.id}
              accessibilityRole="button"
              accessibilityLabel={`Abrir solicitud de ${item.nombre}`}
              onPress={() => router.push({ pathname: '/solicitud', params: { id: String(item.id) } })}
              style={({ pressed }) => [styles.row, !!item.observaciones && styles.rowObservations, pressed && styles.rowPressed]}
            >
              <View style={styles.timeRail}>
                <Text style={styles.time}>{deviceReservationTime(item.inicio, item.fecha_local, item.hora_local)}</Text>
                <Text style={styles.date}>{friendlyDate(deviceDate(item.inicio) || item.fecha_local)}</Text>
              </View>
              <View style={styles.rowBody}>
                <View style={styles.rowHeading}>
                  <Text style={styles.name} numberOfLines={1}>{item.nombre}</Text>
                  <StatusBadge status={item.estado} />
                </View>
                <View style={styles.metadata}>
                  <Text style={styles.meta}>{item.personas} {item.personas === 1 ? 'persona' : 'personas'}</Text>
                  <Text style={styles.dot}>·</Text>
                  <Text style={styles.meta}>{item.ubicacion.nombre}</Text>
                  <Text style={styles.dot}>·</Text>
                  <Text style={styles.meta}>{formatPhone(item.telefono)}</Text>
                </View>
                <ObservationsNotice value={item.observaciones} compact />
                <Text style={styles.received}>{item.estado === 'pendiente' ? `Recibida ${timeAgo(item.creado_en)}` : `Resuelta ${item.decidida_en ? timeAgo(item.decidida_en) : ''}`}</Text>
              </View>
              <MaterialCommunityIcons name="chevron-right" size={22} color={colors.muted} />
            </Pressable>
          ))}
        </View>
      )}
    </AppShell>
  );
}

const styles = StyleSheet.create({
  rowObservations: { backgroundColor: '#FFFBEB', borderColor: '#FCD34D' },
  toolbar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.md, marginBottom: spacing.lg },
  refresh: { minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: spacing.sm, paddingHorizontal: spacing.md, borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, backgroundColor: colors.surface },
  refreshText: { ...typography.label, color: colors.ink },
  pressed: { opacity: 0.65 },
  count: { minWidth: 32, height: 32, paddingHorizontal: spacing.sm, borderRadius: radius.pill, backgroundColor: colors.warningBg, borderWidth: 1, borderColor: colors.warningBorder, alignItems: 'center', justifyContent: 'center' },
  countText: { ...typography.label, color: colors.warning },
  list: { marginTop: spacing.lg, borderTopWidth: 2, borderTopColor: colors.ink },
  row: { minHeight: 112, flexDirection: 'row', alignItems: 'center', gap: spacing.lg, paddingVertical: spacing.lg, paddingHorizontal: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.line, backgroundColor: colors.background },
  rowPressed: { backgroundColor: colors.surfaceHighlight },
  timeRail: { width: 112, alignSelf: 'stretch', justifyContent: 'center', borderRightWidth: 1, borderRightColor: colors.primary, paddingRight: spacing.lg },
  time: { ...typography.time, fontVariant: ['tabular-nums'] as ('tabular-nums')[], color: colors.ink },
  date: { ...typography.caption, color: colors.muted, marginTop: spacing.xs },
  rowBody: { flex: 1, minWidth: 0, gap: spacing.sm },
  rowHeading: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: spacing.sm },
  name: { ...typography.itemTitle, color: colors.ink, flexShrink: 1 },
  metadata: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.xs },
  meta: { ...typography.body, color: colors.inkSecondary },
  dot: { color: colors.muted },
  received: { ...typography.caption, color: colors.muted },
});
