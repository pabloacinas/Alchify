import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { AppState, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { ScreenState } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { addDays, friendlyDate, localIsoDate } from '@/lib/dates';
import { colors, radius, spacing, touchTarget } from '@/theme/tokens';
import type { Location, Reservation, ReservationStatus } from '@/types/api';

type StatusFilter = 'todas' | ReservationStatus;

export default function AgendaScreen() {
  const [date, setDate] = useState(localIsoDate());
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState<StatusFilter>('todas');
  const [location, setLocation] = useState('todas');
  const [locations, setLocations] = useState<Location[]>([]);
  const [items, setItems] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    setError('');
    try {
      const params: Record<string, string> = { desde: date, hasta: date, limit: '100' };
      if (query.trim()) params.q = query.trim();
      if (status !== 'todas') params.estado = status;
      if (location !== 'todas') params.ubicacion_id = location;
      const [reservations, configuredLocations] = await Promise.all([
        api.reservations(params),
        locations.length ? Promise.resolve(locations) : api.locations(),
      ]);
      setItems(reservations.items);
      setLocations(configuredLocations);
      setUpdatedAt(new Date());
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudo actualizar la agenda.');
    } finally {
      setLoading(false);
    }
  }, [date, location, locations, query, status]);

  useEffect(() => { const timeout = setTimeout(() => load(), 250); return () => clearTimeout(timeout); }, [load]);
  useFocusEffect(useCallback(() => { load(true); }, [load]));
  useEffect(() => {
    const timer = setInterval(() => load(true), 30_000);
    const state = AppState.addEventListener('change', (next) => { if (next === 'active') load(true); });
    return () => { clearInterval(timer); state.remove(); };
  }, [load]);

  const confirmed = useMemo(() => items.filter((item) => item.estado === 'confirmada').length, [items]);
  const guests = useMemo(() => items.filter((item) => item.estado === 'confirmada').reduce((sum, item) => sum + item.personas, 0), [items]);

  return (
    <AppShell title="Agenda" subtitle={friendlyDate(date)}>
      <View style={styles.toolbar}>
        <View style={styles.dateControls}>
          <IconButton icon="chevron-left" label="Día anterior" onPress={() => setDate(addDays(date, -1))} />
          <Pressable onPress={() => setDate(localIsoDate())} style={styles.today} accessibilityRole="button" accessibilityLabel="Ir a hoy"><Text style={styles.todayText}>Hoy</Text></Pressable>
          <IconButton icon="chevron-right" label="Día siguiente" onPress={() => setDate(addDays(date, 1))} />
        </View>
        <View style={styles.searchWrap}>
          <MaterialCommunityIcons name="magnify" size={21} color={colors.muted} />
          <TextInput style={styles.search} value={query} onChangeText={setQuery} placeholder="Nombre o teléfono" placeholderTextColor={colors.muted} accessibilityLabel="Buscar reservas" />
        </View>
      </View>

      <View style={styles.filters}>
        {(['todas', 'confirmada', 'finalizada', 'cancelada'] as StatusFilter[]).map((value) => (
          <Filter key={value} label={value === 'todas' ? 'Todas' : value} active={status === value} onPress={() => setStatus(value)} />
        ))}
        {locations.map((value) => <Filter key={value.id} label={value.nombre} active={location === value.id} onPress={() => setLocation(location === value.id ? 'todas' : value.id)} />)}
      </View>

      <View style={styles.summary}>
        <Text style={styles.summaryStrong}>{confirmed} activas</Text>
        <Text style={styles.summaryDot}>·</Text>
        <Text style={styles.summaryText}>{guests} comensales</Text>
        {updatedAt ? <Text style={styles.updated}>Actualizada {updatedAt.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })}</Text> : null}
      </View>

      {loading ? <ScreenState loading title="Preparando la sala" message="Cargando las reservas del día." /> : error ? (
        <ScreenState title="Agenda no disponible" message={error} actionLabel="Reintentar" onAction={() => load()} />
      ) : items.length === 0 ? (
        <ScreenState title="La agenda está despejada" message="No hay reservas que coincidan con esta fecha y filtros." />
      ) : (
        <View style={styles.timeline}>{items.map((item) => <ReservationRow key={item.id} reservation={item} />)}</View>
      )}

        <Pressable onPress={() => router.push({ pathname: '/reserva', params: { mode: 'new', date } })} style={styles.fab} accessibilityRole="button" accessibilityLabel="Nueva reserva">
          <MaterialCommunityIcons name="plus" size={27} color={colors.white} />
          <Text style={styles.fabText}>Nueva reserva</Text>
        </Pressable>
    </AppShell>
  );
}

function ReservationRow({ reservation }: { reservation: Reservation }) {
  const tableText = reservation.mesas?.length ? reservation.mesas.map((table) => `M${table.id}`).join(' · ') : 'Mesas en detalle';
  return (
      <Pressable onPress={() => router.push({ pathname: '/reserva', params: { id: String(reservation.id) } })} style={({ pressed }) => [styles.row, pressed && styles.rowPressed]} accessibilityRole="link">
        <View style={styles.timeRail}><Text style={styles.time}>{reservation.hora_local}</Text><View style={styles.timelineMark} /></View>
        <View style={styles.rowBody}>
          <View style={styles.rowHeading}><Text style={styles.name}>{reservation.nombre}</Text><Status status={reservation.estado} /></View>
          <Text style={styles.meta}>{reservation.personas} pax · {reservation.ubicacion.nombre} · {tableText}</Text>
          <Text style={styles.phone}>{reservation.telefono}</Text>
        </View>
        <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
      </Pressable>
  );
}

function Status({ status }: { status: ReservationStatus }) {
  const labels = { confirmada: 'Activa', finalizada: 'Finalizada', cancelada: 'Cancelada' };
  return <View style={[styles.status, styles[`status_${status}`]]}><Text style={[styles.statusText, styles[`statusText_${status}`]]}>{labels[status]}</Text></View>;
}

function Filter({ label, active, onPress }: { label: string; active: boolean; onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: active }} aria-pressed={active} style={[styles.filter, active && styles.filterActive]}><Text style={[styles.filterText, active && styles.filterTextActive]}>{label}</Text></Pressable>;
}

function IconButton({ icon, label, onPress }: { icon: keyof typeof MaterialCommunityIcons.glyphMap; label: string; onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} style={styles.iconButton}><MaterialCommunityIcons name={icon} size={25} color={colors.ink} /></Pressable>;
}

const styles = StyleSheet.create({
  toolbar: { flexDirection: 'row', gap: spacing.md, alignItems: 'center', flexWrap: 'wrap' },
  dateControls: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  iconButton: { width: touchTarget, height: touchTarget, alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, backgroundColor: colors.paper },
  today: { minHeight: touchTarget, paddingHorizontal: spacing.lg, justifyContent: 'center' },
  todayText: { color: colors.ink, fontWeight: '800' },
  searchWrap: { flex: 1, minWidth: 220, minHeight: touchTarget, flexDirection: 'row', alignItems: 'center', gap: spacing.sm, borderWidth: 1, borderColor: colors.line, backgroundColor: colors.paper, borderRadius: radius.md, paddingHorizontal: spacing.md },
  search: { flex: 1, color: colors.ink, fontSize: 16, outlineStyle: 'none' } as any,
  filters: { flexDirection: 'row', gap: spacing.sm, flexWrap: 'wrap', marginTop: spacing.md },
  filter: { minHeight: touchTarget, justifyContent: 'center', paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.line },
  filterActive: { backgroundColor: colors.charcoal, borderColor: colors.charcoal },
  filterText: { color: colors.muted, fontSize: 13, fontWeight: '700', textTransform: 'capitalize' },
  filterTextActive: { color: colors.ivory },
  summary: { minHeight: 52, flexDirection: 'row', alignItems: 'center', gap: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.line, marginTop: spacing.lg },
  summaryStrong: { color: colors.ink, fontWeight: '900' }, summaryText: { color: colors.muted }, summaryDot: { color: colors.copper },
  updated: { marginLeft: 'auto', color: colors.muted, fontSize: 12 },
  timeline: { borderTopWidth: 1, borderTopColor: colors.line },
  row: { minHeight: 96, flexDirection: 'row', alignItems: 'center', borderBottomWidth: 1, borderBottomColor: colors.line, gap: spacing.md, paddingVertical: spacing.md },
  rowPressed: { backgroundColor: colors.ivoryDeep },
  timeRail: { width: 66, alignSelf: 'stretch', alignItems: 'flex-start', justifyContent: 'center' },
  time: { color: colors.ink, fontSize: 19, fontWeight: '900', fontVariant: ['tabular-nums'] },
  timelineMark: { position: 'absolute', right: 0, top: 0, bottom: 0, width: 3, backgroundColor: colors.copper },
  rowBody: { flex: 1, gap: spacing.xs },
  rowHeading: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, flexWrap: 'wrap' },
  name: { color: colors.ink, fontSize: 17, fontWeight: '800' },
  meta: { color: colors.muted, fontSize: 14 }, phone: { color: colors.ink, fontSize: 13 },
  status: { borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 3 },
  status_confirmada: { backgroundColor: '#DCEBDD' }, status_finalizada: { backgroundColor: colors.ivoryDeep }, status_cancelada: { backgroundColor: '#F0DAD7' },
  statusText: { fontSize: 11, fontWeight: '800' }, statusText_confirmada: { color: colors.success }, statusText_finalizada: { color: colors.muted }, statusText_cancelada: { color: colors.danger },
  fab: { position: 'absolute', right: spacing.xl, bottom: 92, minHeight: 54, flexDirection: 'row', alignItems: 'center', gap: spacing.sm, backgroundColor: colors.copper, paddingHorizontal: spacing.lg, borderRadius: radius.pill, shadowColor: colors.charcoal, shadowOpacity: 0.2, shadowRadius: 10, shadowOffset: { width: 0, height: 5 } },
  fabText: { color: colors.white, fontSize: 15, fontWeight: '900' },
});
