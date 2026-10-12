import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { TableTile } from '@/components/table-tile';
import { FloorPlanCanvas, type FloorNavigationGuard } from '@/components/floor-plan-canvas';
import { CalloutBanner, PrimaryButton, ScreenState, SegmentedControl } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import {
  addDays,
  formatStartEnd,
  friendlyDate,
  isReservationTimeInPast,
  localIsoDate,
} from '@/lib/dates';
import { isScheduleClosedDay, scheduleSlots } from '@/lib/restaurant-schedule';
import { useRestaurantSchedule } from '@/lib/use-restaurant-schedule';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { Location, TableAvailability } from '@/types/api';

function nextOpenDate(from: string, schedule: any, direction = 1) {
  let candidate = from;
  for (let attempts = 0; attempts < 14; attempts += 1) {
    candidate = addDays(candidate, direction);
    if (!isScheduleClosedDay(schedule, candidate)) return candidate;
  }
  return candidate;
}

export default function TablesScreen() {
  const { schedule } = useRestaurantSchedule();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const compact = width < 720;
  const [{ date, time }, setMoment] = useState({ date: localIsoDate(new Date(), schedule?.timezone), time: 'ahora' });
  const isNow = time === 'ahora';
  const timeSlots = useMemo(() => scheduleSlots(schedule, date), [date, schedule]);
  const [locations, setLocations] = useState<Location[]>([]);
  // Esperamos la lista real de ubicaciones. Usar un id provisional provocaba
  // una consulta inválida al abrir la pantalla en restaurantes sin la zona "1".
  const [locationId, setLocationId] = useState('');
  const [tables, setTables] = useState<TableAvailability[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [occupiedId, setOccupiedId] = useState<{ tableId: number; reservationId: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const actionPending = useRef(false);
  const availabilityRequest = useRef(0);
  const [success, setSuccess] = useState('');
  const occupiedTable = tables.find((table) => table.pk === occupiedId?.tableId && table.conflicto?.reserva_id === occupiedId?.reservationId);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [editingPlan, setEditingPlan] = useState(false);
  const guard = useRef<FloorNavigationGuard | null>(null);
  const onGuardChange = useCallback((next: FloorNavigationGuard | null) => { guard.current = next; }, []);
  const onEditingChange = useCallback((editing: boolean) => {
    setEditingPlan(editing);
    if (editing) { setSelectedIds([]); setOccupiedId(null); }
  }, []);
  const canLeave = useCallback((onDiscard?: () => void) => guard.current?.(onDiscard) ?? true, []);

  useEffect(() => {
    if (!schedule) return;
    const timer = setTimeout(() => {
      setMoment((current) => {
        if (current.time === 'ahora') return { date: localIsoDate(new Date(), schedule.timezone), time: 'ahora' };
        let nextDate = current.time ? current.date : localIsoDate(new Date(), schedule.timezone);
        if (isScheduleClosedDay(schedule, nextDate)) nextDate = nextOpenDate(nextDate, schedule);
        const slots = scheduleSlots(schedule, nextDate);
        const nextTime = slots.find((slot) => !isReservationTimeInPast(nextDate, slot, new Date(), schedule?.timezone)) || slots[0] || '';
        return current.date === nextDate && current.time === nextTime
          ? current
          : { date: nextDate, time: nextTime };
      });
    }, 0);
    return () => clearTimeout(timer);
  }, [schedule]);

  useEffect(() => {
    let active = true;
    api.locations()
      .then((result) => {
        if (!active) return;
        setLocations(result);
        setLocationId((current) => (
          result.some((location) => location.id === current) ? current : (result[0]?.id || '')
        ));
      })
      .catch((reason) => {
        if (active) setError(reason instanceof ApiError ? reason.message : 'No se pudieron cargar las zonas del local.');
      });
    return () => { active = false; };
  }, []);

  const loadAvailability = useCallback(async () => {
    if (!locationId || !date || !time || !locations.some((location) => location.id === locationId)) return;
    const requestId = ++availabilityRequest.current;
    setLoading(true);
    setError('');
    try {
      const result = isNow
        ? await api.currentTableAvailability(locationId)
        : await api.tableAvailability(date, time, locationId, undefined, true);
      if (requestId !== availabilityRequest.current) return;
      if (isNow && result.fecha_local !== date) setMoment({ date: result.fecha_local, time: 'ahora' });
      setTables(result.mesas.filter((table) => table.activa));
      const availableIds = new Set(result.mesas.filter((table) => table.disponible).map((table) => table.pk));
      setSelectedIds((current) => current.filter((id) => availableIds.has(id)));
      setOccupiedId((current) => result.mesas.some((table) => table.pk === current?.tableId && table.conflicto?.reserva_id === current?.reservationId) ? current : null);
    } catch (reason) {
      if (requestId !== availabilityRequest.current) return;
      setTables([]);
      setError(reason instanceof ApiError ? reason.message : 'No se pudo consultar la ocupación de las mesas.');
    } finally {
      if (requestId === availabilityRequest.current) setLoading(false);
    }
  }, [date, isNow, locationId, locations, time]);

  useEffect(() => {
    if (editingPlan) return;
    const timer = setTimeout(() => loadAvailability(), 100);
    return () => { clearTimeout(timer); availabilityRequest.current += 1; };
  }, [loadAvailability, editingPlan]);
  useFocusEffect(useCallback(() => { if (!editingPlan) void loadAvailability(); }, [loadAvailability, editingPlan]));
  useEffect(() => {
    if (!isNow || editingPlan || busy) return;
    const timer = setInterval(() => { void loadAvailability(); }, 30_000);
    return () => clearInterval(timer);
  }, [isNow, editingPlan, busy, loadAvailability]);

  const metrics = useMemo(() => {
    const free = tables.filter((table) => table.disponible);
    return {
      free: free.length,
      occupied: tables.length - free.length,
      seats: free.reduce((sum, table) => sum + table.capacidad, 0),
    };
  }, [tables]);

  const selectedCapacity = useMemo(
    () => tables.filter((table) => selectedIds.includes(table.pk)).reduce((sum, table) => sum + table.capacidad, 0),
    [selectedIds, tables],
  );

  function moveDate(direction: number) {
    if (busy) return;
    const today = localIsoDate(new Date(), schedule?.timezone);
    const candidate = nextOpenDate(date, schedule, direction);
    if (direction < 0 && candidate < today) return;
    const nextTime = isNow
      ? scheduleSlots(schedule, candidate).find((slot) => !isReservationTimeInPast(candidate, slot, new Date(), schedule?.timezone)) || ''
      : candidate === today && isReservationTimeInPast(candidate, time, new Date(), schedule?.timezone)
      ? scheduleSlots(schedule, candidate).find((slot) => !isReservationTimeInPast(candidate, slot, new Date(), schedule?.timezone)) || time
      : time;
    setMoment({ date: candidate, time: nextTime });
    setSelectedIds([]);
    setOccupiedId(null);
  }

  function chooseTime(value: string) {
    if (busy) return;
    if (value === 'ahora') {
      setMoment({ date: localIsoDate(new Date(), schedule?.timezone), time: value });
      setSelectedIds([]);
      setOccupiedId(null);
      return;
    }
    if (isReservationTimeInPast(date, value, new Date(), schedule?.timezone)) return;
    setMoment({ date, time: value });
    setSelectedIds([]);
    setOccupiedId(null);
  }

  function toggleTable(table: TableAvailability) {
    if (busy || loading) return;
    if (!table.disponible) {
      if (isNow && table.conflicto) {
        setSelectedIds([]);
        const reservationId = table.conflicto.reserva_id;
        setOccupiedId((current) => current?.tableId === table.pk ? null : { tableId: table.pk, reservationId });
        return;
      }
      if (table.conflicto?.tipo === 'ocupacion_manual') {
        setSuccess('Pulsa Ahora para liberar esta ocupación manual.');
      } else if (table.conflicto?.reserva_id) {
        router.push({ pathname: '/reserva', params: { id: String(table.conflicto.reserva_id) } });
      }
      return;
    }
    setOccupiedId(null);
    setSelectedIds((current) => current.includes(table.pk)
      ? current.filter((id) => id !== table.pk)
      : [...current, table.pk]);
  }

  function createReservation() {
    if (!selectedIds.length) return;
    const reservationTime = isNow
      ? timeSlots.find((slot) => !isReservationTimeInPast(date, slot, new Date(), schedule?.timezone))
      : time;
    if (!reservationTime) {
      setError('Selecciona una fecha y hora abierta para crear la reserva.');
      return;
    }
    router.push({
      pathname: '/reserva',
      params: {
        mode: 'new',
        date,
        time: reservationTime,
        location: locationId,
        tables: selectedIds.join(','),
        people: String(selectedCapacity),
        from: 'mesas',
      },
    });
  }

  async function occupyTables() {
    if (!isNow || !selectedIds.length || actionPending.current) return;
    actionPending.current = true;
    setBusy(true);
    setError('');
    setSuccess('');
    try {
      await api.occupyTables(locationId, selectedIds);
      setSelectedIds([]);
      await loadAvailability();
      setSuccess('Mesas ocupadas. Se liberarán al terminar la duración configurada o al pulsar Liberar.');
    } catch (reason) {
      await loadAvailability();
      setError(reason instanceof ApiError ? reason.message : 'No se pudieron ocupar las mesas.');
    } finally {
      actionPending.current = false;
      setBusy(false);
    }
  }

  async function releaseTables() {
    const reservationId = occupiedTable?.conflicto?.reserva_id;
    if (!isNow || !reservationId || actionPending.current) return;
    actionPending.current = true;
    setBusy(true);
    setError('');
    setSuccess('');
    try {
      await api.finishReservation(reservationId);
      setOccupiedId(null);
      await loadAvailability();
      setSuccess('Ocupación finalizada y mesas liberadas.');
    } catch (reason) {
      await loadAvailability();
      setError(reason instanceof ApiError ? reason.message : 'No se pudieron liberar las mesas.');
    } finally {
      actionPending.current = false;
      setBusy(false);
    }
  }

  const locationOptions = locations.map((location) => ({
    value: location.id,
    label: location.nombre,
    icon: (location.nombre.toLowerCase().includes('terraza') ? 'umbrella-beach-outline' : 'table-chair') as any,
  }));

  return (
    <AppShell
      title="Mesas"
      subtitle="Consulta la sala, ocupa o libera mesas y prepara reservas."
      navigationGuard={canLeave}
      headerRight={
        <Pressable
          onPress={() => { const go = () => router.push('/mesas-configuracion' as any); if (canLeave(go)) go(); }}
          accessibilityRole="button"
          accessibilityLabel="Configurar inventario de mesas"
          style={({ pressed }) => [styles.settingsButton, pressed && styles.pressed]}
        >
          <MaterialCommunityIcons name="cog-outline" size={19} color={colors.ink} />
          {!compact ? <Text style={styles.settingsButtonText}>Configurar</Text> : null}
        </Pressable>
      }
    >
      <View style={styles.filtersPanel}>
        <View style={[styles.controls, compact && styles.controlsCompact]}>
        <View style={styles.dateControl}>
          <Pressable
            onPress={() => moveDate(-1)}
            disabled={busy || editingPlan || date <= localIsoDate(new Date(), schedule?.timezone)}
            accessibilityRole="button"
            accessibilityLabel="Día anterior"
            style={({ pressed }) => [styles.dateArrow, date <= localIsoDate(new Date(), schedule?.timezone) && styles.disabled, pressed && styles.pressed]}
          >
            <MaterialCommunityIcons name="chevron-left" size={22} color={colors.ink} />
          </Pressable>
          <View style={styles.dateTextWrap}>
            <Text style={styles.dateText}>{friendlyDate(date)}</Text>
            <Text style={styles.dateIso}>{date === localIsoDate(new Date(), schedule?.timezone) ? 'Hoy' : date}</Text>
          </View>
          <Pressable
            onPress={() => moveDate(1)}
            disabled={busy || editingPlan}
            accessibilityRole="button"
            accessibilityLabel="Día siguiente"
            style={({ pressed }) => [styles.dateArrow, pressed && styles.pressed]}
          >
            <MaterialCommunityIcons name="chevron-right" size={22} color={colors.ink} />
          </Pressable>
        </View>

        {locationOptions.length ? (
          <View style={styles.locationControl}>
            <SegmentedControl
              options={locationOptions}
              selected={locationId}
              onSelect={(value) => {
                if (busy) return;
                if (value === locationId) return;
                const changeZone = () => { setLocationId(value); setSelectedIds([]); setOccupiedId(null); };
                if (canLeave(changeZone)) changeZone();
              }}
              size="sm"
            />
          </View>
        ) : null}
        </View>

        <View style={styles.timeHeader}>
          <Text style={styles.timeLabel}>Hora de consulta</Text>
          <Text style={styles.timeCurrent}>{isNow ? 'Ocupación actual' : time ? `Estado a las ${time}` : 'Sin horarios disponibles'}</Text>
        </View>
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          style={styles.timeScroll}
          contentContainerStyle={styles.timeRow}
        >
        <Pressable
          onPress={() => chooseTime('ahora')}
          disabled={busy || editingPlan}
          accessibilityRole="button"
          accessibilityState={{ selected: isNow, disabled: busy || editingPlan }}
          style={({ pressed }) => [styles.timeChip, isNow && styles.timeChipSelected, pressed && styles.pressed]}
        >
          <Text style={[styles.timeText, isNow && styles.timeTextSelected]}>Ahora</Text>
        </Pressable>
        {timeSlots.map((slot) => {
          const selected = slot === time;
          const disabled = isReservationTimeInPast(date, slot, new Date(), schedule?.timezone);
          return (
            <Pressable
              key={slot}
              onPress={() => chooseTime(slot)}
              disabled={busy || disabled || editingPlan}
              accessibilityRole="button"
              accessibilityState={{ selected, disabled: disabled || editingPlan }}
              style={({ pressed }) => [
                styles.timeChip,
                selected && styles.timeChipSelected,
                (disabled || editingPlan) && styles.disabled,
                pressed && styles.pressed,
              ]}
            >
              <Text style={[styles.timeText, selected && styles.timeTextSelected]}>{slot}</Text>
            </Pressable>
          );
        })}
        </ScrollView>
      </View>

      {error ? (
        <CalloutBanner tone="danger" title="No se pudo completar la operación" message={error} />
      ) : null}
      {success ? <CalloutBanner tone="success" title="Sala actualizada" message={success} /> : null}

      <View style={styles.metricsBar}>
        <Metric icon="check-circle-outline" value={metrics.free} label="libres" color={colors.success} />
        <View style={styles.metricDivider} />
        <Metric icon="account-clock-outline" value={metrics.occupied} label="ocupadas" color={colors.danger} />
        <View style={styles.metricDivider} />
        <Metric icon="seat-outline" value={metrics.seats} label="plazas libres" color={colors.primary} />
      </View>

      {selectedIds.length || occupiedTable ? (
        <View style={[styles.selectionBar, compact && styles.selectionBarCompact]}>
          <View style={styles.selectionTextWrap}>
            <Text style={styles.selectionTitle}>
              {occupiedTable ? `Mesa ${occupiedTable.id} ocupada` : `${selectedIds.length} ${selectedIds.length === 1 ? 'mesa seleccionada' : 'mesas seleccionadas'}`}
            </Text>
            <Text style={styles.selectionSubtitle}>{occupiedTable
              ? 'Liberar finaliza la ocupación y libera todas las mesas de este grupo.'
              : `${selectedCapacity} plazas · ${isNow ? `ocupación de ${schedule?.reservation_duration_minutes ?? '—'} min` : 'asignación manual'}`}</Text>
          </View>
          <View style={styles.selectionActions}>
            {occupiedTable ? (
              <>
                {occupiedTable.conflicto?.tipo !== 'ocupacion_manual' ? <PrimaryButton label="Ver reserva" tone="secondary" size="sm" disabled={busy || loading}
                  onPress={() => router.push({ pathname: '/reserva', params: { id: String(occupiedTable.conflicto?.reserva_id) } })} /> : null}
                <PrimaryButton label="Liberar" icon="check-circle-outline" size="sm" loading={busy} disabled={loading} onPress={releaseTables} />
              </>
            ) : (
              <>
                <PrimaryButton label="Crear reserva" icon="arrow-right" tone="secondary" onPress={createReservation} size="sm" disabled={busy || loading} />
                {isNow ? <PrimaryButton label="Ocupar" icon="table-chair" onPress={occupyTables} size="sm" loading={busy} disabled={loading} /> : null}
              </>
            )}
          </View>
        </View>
      ) : (
        <View style={styles.hintRow}>
          <MaterialCommunityIcons name="gesture-tap" size={18} color={colors.primary} />
          <Text style={styles.hintText}>{editingPlan ? 'Estás editando la distribución de la sala. Guarda o cancela para volver a gestionar reservas.' : isNow ? 'Selecciona una mesa libre para ocuparla o una ocupada para liberarla.' : 'Selecciona mesas disponibles para reservar. Pulsa Ahora para ocupar o liberar mesas.'}</Text>
        </View>
      )}

      {loading && !editingPlan && tables.length === 0 ? (
        <ScreenState loading title="Actualizando la sala" message={`Comprobando las mesas para las ${time}.`} />
      ) : (
        <View style={styles.room}>
          <View style={styles.roomHeader}>
            <View>
              <Text style={styles.roomTitle}>{locations.find((location) => location.id === locationId)?.nombre || 'Sala'}</Text>
              <Text style={styles.roomSubtitle}>{isNow ? 'Ocupación actual' : `Estado a las ${time}`} · {friendlyDate(date)}</Text>
            </View>
            <View style={styles.legend}>
              <Legend color={colors.success} label="Disponible" />
              <Legend color={colors.danger} label="Ocupada ahora" />
              <Legend color={colors.primary} label="Elegida" />
            </View>
          </View>
          {tables.length === 0 && !error ? <Text style={styles.roomSubtitle}>Esta zona todavía no tiene mesas. Puedes preparar su fondo y añadir mesas desde Configurar.</Text> : null}
          <FloorPlanCanvas key={locationId} locationId={locationId} tables={tables}
            onEditingChange={onEditingChange} onGuardChange={onGuardChange}
            renderTable={(table, rotation) => {
              const selected = selectedIds.includes(table.pk) || occupiedTable?.pk === table.pk;
              const status = selected
                ? 'selected'
                : !table.activa
                  ? 'unavailable'
                  : table.disponible
                    ? 'free'
                    : 'occupied';
              return (
                <TableTile
                  key={table.pk}
                  id={table.id}
                  namePrefix="M"
                  capacity={table.capacidad}
                  floorRotation={rotation}
                  status={status}
                  disabled={busy || (loading && !editingPlan)}
                  reservation={table.conflicto
                    ? {
                        time: formatStartEnd(table.conflicto.inicio, table.conflicto.fin, schedule?.timezone),
                        name: table.conflicto.nombre,
                        code: table.conflicto.tipo === 'ocupacion_manual' ? '' : table.conflicto.codigo_confirmacion,
                      }
                    : undefined}
                  onPress={editingPlan ? undefined : () => toggleTable(table)}
                />
              );
            }} />
        </View>
      )}
    </AppShell>
  );
}

function Metric({ icon, value, label, color }: { icon: any; value: number; label: string; color: string }) {
  return (
    <View style={styles.metric}>
      <MaterialCommunityIcons name={icon} size={18} color={color} />
      <Text style={styles.metricValue}>{value}</Text>
      <Text style={styles.metricLabel}>{label}</Text>
    </View>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <View style={styles.legendItem}>
      <View style={[styles.legendDot, { backgroundColor: color }]} />
      <Text style={styles.legendText}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  pressed: { opacity: 0.72 },
  disabled: { opacity: 0.35 },
  settingsButton: {
    minHeight: 44,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.xs + 2,
    paddingHorizontal: spacing.md,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.surface,
  },
  settingsButtonText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '700',
    color: colors.ink,
  },
  filtersPanel: {
    padding: spacing.md,
    paddingBottom: spacing.sm,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.lg,
    backgroundColor: colors.surface,
    marginBottom: spacing.md,
  },
  controls: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    marginBottom: spacing.md,
  },
  controlsCompact: {
    alignItems: 'stretch',
    flexDirection: 'column',
  },
  dateControl: {
    minHeight: 54,
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    backgroundColor: colors.surface,
  },
  dateArrow: {
    width: 48,
    minHeight: 52,
    alignItems: 'center',
    justifyContent: 'center',
  },
  dateTextWrap: {
    minWidth: 180,
    alignItems: 'center',
    paddingHorizontal: spacing.sm,
  },
  dateText: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '800',
    color: colors.ink,
  },
  dateIso: {
    fontFamily: typography.fontFamily,
    fontSize: 11,
    color: colors.muted,
    fontVariant: ['tabular-nums'],
  },
  locationControl: {
    minWidth: 280,
  },
  timeHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    marginBottom: spacing.sm,
  },
  timeLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '800',
    color: colors.inkSecondary,
    textTransform: 'uppercase',
    letterSpacing: 0.45,
  },
  timeCurrent: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '700',
    color: colors.primaryActive,
    fontVariant: ['tabular-nums'],
  },
  timeScroll: {
    marginHorizontal: -spacing.md,
  },
  timeRow: {
    gap: spacing.xs,
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.xs,
  },
  timeChip: {
    minWidth: 66,
    minHeight: 44,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.md,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.surface,
  },
  timeChipSelected: {
    backgroundColor: colors.charcoal,
    borderColor: colors.charcoal,
  },
  timeText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '700',
    color: colors.inkSecondary,
    fontVariant: ['tabular-nums'],
  },
  timeTextSelected: { color: colors.white },
  metricsBar: {
    minHeight: 64,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    marginBottom: spacing.md,
    overflow: 'hidden',
  },
  metric: {
    flex: 1,
    minWidth: 96,
    minHeight: 62,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 5,
    paddingHorizontal: spacing.sm,
  },
  metricValue: {
    fontFamily: typography.fontFamily,
    fontSize: 16,
    fontWeight: '900',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  metricLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
  },
  metricDivider: {
    width: 1,
    height: 30,
    backgroundColor: colors.line,
  },
  selectionBar: {
    position: 'sticky' as any,
    top: spacing.sm,
    zIndex: 20,
    minHeight: 66,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    padding: spacing.sm + 2,
    paddingLeft: spacing.lg,
    borderRadius: radius.md,
    backgroundColor: colors.charcoal,
    marginBottom: spacing.md,
  },
  selectionTextWrap: { flex: 1, minWidth: 0 },
  selectionBarCompact: { flexDirection: 'column', alignItems: 'stretch' },
  selectionActions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  selectionTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '800',
    color: colors.white,
  },
  selectionSubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 11.5,
    color: '#CFC8BF',
    marginTop: 2,
  },
  hintRow: {
    minHeight: 48,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    marginBottom: spacing.md,
    paddingHorizontal: spacing.md,
    borderWidth: 1,
    borderColor: colors.primaryBorder,
    borderRadius: radius.md,
    backgroundColor: colors.primarySubtle,
  },
  hintText: {
    flex: 1,
    fontFamily: typography.fontFamily,
    fontSize: 13,
    lineHeight: 18,
    color: colors.inkSecondary,
  },
  room: {
    padding: spacing.lg,
    paddingBottom: spacing.xxl,
    borderWidth: 1,
    borderColor: colors.line,
    borderTopWidth: 3,
    borderTopColor: colors.charcoal,
    borderRadius: radius.lg,
    backgroundColor: colors.surface,
  },
  roomHeader: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    gap: spacing.md,
    marginBottom: spacing.lg,
    flexWrap: 'wrap',
  },
  roomTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 19,
    fontWeight: '900',
    color: colors.ink,
  },
  roomSubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
    marginTop: 2,
  },
  legend: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    flexWrap: 'wrap',
  },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  legendDot: { width: 7, height: 7, borderRadius: 4 },
  legendText: {
    fontFamily: typography.fontFamily,
    fontSize: 11.5,
    fontWeight: '600',
    color: colors.muted,
  },
  tablesGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'flex-start',
    gap: spacing.md,
  },
});
