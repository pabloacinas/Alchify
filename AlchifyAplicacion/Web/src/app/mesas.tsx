import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useRouter } from 'expo-router';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { TableTile } from '@/components/table-tile';
import { CalloutBanner, PrimaryButton, ScreenState, SegmentedControl } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import {
  addDays,
  friendlyDate,
  isClosedDay,
  isReservationTimeInPast,
  localIsoDate,
  restaurantTime,
} from '@/lib/dates';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { Location, TableAvailability } from '@/types/api';

const TIME_SLOTS = ['13:00', '13:30', '14:00', '14:30', '15:00', '15:30', '20:30', '21:00', '21:30', '22:00', '22:30', '23:00'];

function nextOpenDate(from: string, direction = 1) {
  let candidate = from;
  for (let attempts = 0; attempts < 14; attempts += 1) {
    candidate = addDays(candidate, direction);
    if (!isClosedDay(candidate)) return candidate;
  }
  return candidate;
}

function initialMoment() {
  let date = localIsoDate();
  const now = restaurantTime();
  if (!isClosedDay(date)) {
    const slot = TIME_SLOTS.find((value) => value > now);
    if (slot) return { date, time: slot };
  }
  date = nextOpenDate(date);
  return { date, time: TIME_SLOTS[0] };
}

export default function TablesScreen() {
  const router = useRouter();
  const { width } = useWindowDimensions();
  const compact = width < 720;
  const [{ date, time }, setMoment] = useState(initialMoment);
  const [locations, setLocations] = useState<Location[]>([]);
  const [locationId, setLocationId] = useState('1');
  const [tables, setTables] = useState<TableAvailability[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    api.locations()
      .then((result) => {
        if (!active) return;
        setLocations(result);
        setLocationId((current) => (
          result.length && !result.some((location) => location.id === current) ? result[0].id : current
        ));
      })
      .catch((reason) => {
        if (active) setError(reason instanceof ApiError ? reason.message : 'No se pudieron cargar las zonas del local.');
      });
    return () => { active = false; };
  }, []);

  const loadAvailability = useCallback(async () => {
    if (!locationId || !date || !time) return;
    setLoading(true);
    setError('');
    try {
      const result = await api.tableAvailability(date, time, locationId);
      setTables(result.mesas);
      const availableIds = new Set(result.mesas.filter((table) => table.disponible).map((table) => table.id));
      setSelectedIds((current) => current.filter((id) => availableIds.has(id)));
    } catch (reason) {
      setTables([]);
      setError(reason instanceof ApiError ? reason.message : 'No se pudo consultar la ocupación de las mesas.');
    } finally {
      setLoading(false);
    }
  }, [date, locationId, time]);

  useEffect(() => {
    const timer = setTimeout(() => loadAvailability(), 100);
    return () => clearTimeout(timer);
  }, [loadAvailability]);

  const metrics = useMemo(() => {
    const free = tables.filter((table) => table.disponible);
    return {
      free: free.length,
      occupied: tables.length - free.length,
      seats: free.reduce((sum, table) => sum + table.capacidad, 0),
    };
  }, [tables]);

  const selectedCapacity = useMemo(
    () => tables.filter((table) => selectedIds.includes(table.id)).reduce((sum, table) => sum + table.capacidad, 0),
    [selectedIds, tables],
  );

  function moveDate(direction: number) {
    const today = localIsoDate();
    const candidate = nextOpenDate(date, direction);
    if (direction < 0 && candidate < today) return;
    const nextTime = candidate === today && isReservationTimeInPast(candidate, time)
      ? TIME_SLOTS.find((slot) => !isReservationTimeInPast(candidate, slot)) || time
      : time;
    setMoment({ date: candidate, time: nextTime });
    setSelectedIds([]);
  }

  function chooseTime(value: string) {
    if (isReservationTimeInPast(date, value)) return;
    setMoment({ date, time: value });
    setSelectedIds([]);
  }

  function toggleTable(table: TableAvailability) {
    if (!table.disponible) {
      if (table.conflicto?.reserva_id) {
        router.push({ pathname: '/reserva', params: { id: String(table.conflicto.reserva_id) } });
      }
      return;
    }
    setSelectedIds((current) => current.includes(table.id)
      ? current.filter((id) => id !== table.id)
      : [...current, table.id]);
  }

  function createReservation() {
    if (!selectedIds.length) return;
    router.push({
      pathname: '/reserva',
      params: {
        mode: 'new',
        date,
        time,
        location: locationId,
        tables: selectedIds.join(','),
        people: String(selectedCapacity),
        from: 'mesas',
      },
    });
  }

  const locationOptions = locations.map((location) => ({
    value: location.id,
    label: location.nombre,
    icon: (location.nombre.toLowerCase().includes('terraza') ? 'umbrella-beach-outline' : 'table-chair') as any,
  }));

  return (
    <AppShell
      title="Mesas"
      subtitle="Consulta la ocupación y prepara una reserva desde el plano de sala."
      headerRight={
        <Pressable
          onPress={() => router.push('/mesas-configuracion' as any)}
          accessibilityRole="button"
          accessibilityLabel="Configurar inventario de mesas"
          style={({ pressed }) => [styles.settingsButton, pressed && styles.pressed]}
        >
          <MaterialCommunityIcons name="cog-outline" size={19} color={colors.ink} />
          {!compact ? <Text style={styles.settingsButtonText}>Configurar</Text> : null}
        </Pressable>
      }
    >
      <View style={[styles.controls, compact && styles.controlsCompact]}>
        <View style={styles.dateControl}>
          <Pressable
            onPress={() => moveDate(-1)}
            disabled={date <= localIsoDate()}
            accessibilityRole="button"
            accessibilityLabel="Día anterior"
            style={({ pressed }) => [styles.dateArrow, date <= localIsoDate() && styles.disabled, pressed && styles.pressed]}
          >
            <MaterialCommunityIcons name="chevron-left" size={22} color={colors.ink} />
          </Pressable>
          <View style={styles.dateTextWrap}>
            <Text style={styles.dateText}>{friendlyDate(date)}</Text>
            <Text style={styles.dateIso}>{date}</Text>
          </View>
          <Pressable
            onPress={() => moveDate(1)}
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
                setLocationId(value);
                setSelectedIds([]);
              }}
              size="sm"
            />
          </View>
        ) : null}
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.timeScroll} contentContainerStyle={styles.timeRow}>
        {TIME_SLOTS.map((slot) => {
          const selected = slot === time;
          const disabled = isReservationTimeInPast(date, slot);
          return (
            <Pressable
              key={slot}
              onPress={() => chooseTime(slot)}
              disabled={disabled}
              accessibilityRole="button"
              accessibilityState={{ selected, disabled }}
              style={({ pressed }) => [
                styles.timeChip,
                selected && styles.timeChipSelected,
                disabled && styles.disabled,
                pressed && styles.pressed,
              ]}
            >
              <Text style={[styles.timeText, selected && styles.timeTextSelected]}>{slot}</Text>
            </Pressable>
          );
        })}
      </ScrollView>

      {error ? (
        <CalloutBanner tone="danger" title="No se pudo mostrar la sala" message={error} />
      ) : null}

      <View style={styles.metricsBar}>
        <Metric icon="check-circle-outline" value={metrics.free} label="libres" color={colors.success} />
        <View style={styles.metricDivider} />
        <Metric icon="account-clock-outline" value={metrics.occupied} label="ocupadas" color={colors.danger} />
        <View style={styles.metricDivider} />
        <Metric icon="seat-outline" value={metrics.seats} label="plazas libres" color={colors.primary} />
      </View>

      {selectedIds.length ? (
        <View style={styles.selectionBar}>
          <View style={styles.selectionTextWrap}>
            <Text style={styles.selectionTitle}>
              {selectedIds.length} {selectedIds.length === 1 ? 'mesa seleccionada' : 'mesas seleccionadas'}
            </Text>
            <Text style={styles.selectionSubtitle}>{selectedCapacity} plazas · asignación manual</Text>
          </View>
          <PrimaryButton
            label="Crear reserva"
            icon="arrow-right"
            onPress={createReservation}
            size={compact ? 'sm' : 'md'}
          />
        </View>
      ) : (
        <View style={styles.hintRow}>
          <MaterialCommunityIcons name="gesture-tap" size={18} color={colors.primary} />
          <Text style={styles.hintText}>Selecciona una o varias mesas libres. Las ocupadas abren su reserva.</Text>
        </View>
      )}

      {loading ? (
        <ScreenState loading title="Actualizando la sala" message={`Comprobando las mesas para las ${time}.`} />
      ) : tables.length === 0 && !error ? (
        <ScreenState
          title="No hay mesas en esta zona"
          message="Añade mesas desde Configurar para empezar a gestionar el plano."
          actionLabel="Configurar mesas"
          onAction={() => router.push('/mesas-configuracion' as any)}
          icon="table-chair"
        />
      ) : (
        <View style={styles.room}>
          <View style={styles.roomHeader}>
            <View>
              <Text style={styles.roomTitle}>{locations.find((location) => location.id === locationId)?.nombre || 'Sala'}</Text>
              <Text style={styles.roomSubtitle}>{time} · {friendlyDate(date)}</Text>
            </View>
            <View style={styles.legend}>
              <Legend color={colors.success} label="Libre" />
              <Legend color={colors.danger} label="Ocupada" />
              <Legend color={colors.primary} label="Elegida" />
            </View>
          </View>
          <View style={styles.tablesGrid}>
            {tables.map((table) => {
              const selected = selectedIds.includes(table.id);
              return (
                <TableTile
                  key={table.id}
                  id={table.id}
                  capacity={table.capacidad}
                  status={selected ? 'selected' : table.disponible ? 'free' : 'occupied'}
                  detail={table.conflicto ? `Reserva #${table.conflicto.reserva_id}` : undefined}
                  onPress={() => toggleTable(table)}
                />
              );
            })}
          </View>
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
  timeScroll: {
    marginBottom: spacing.md,
  },
  timeRow: {
    gap: spacing.xs,
    paddingRight: spacing.md,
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
    minHeight: 58,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    borderTopWidth: 1,
    borderBottomWidth: 1,
    borderColor: colors.line,
    marginBottom: spacing.md,
    flexWrap: 'wrap',
  },
  metric: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 5,
    paddingHorizontal: spacing.lg,
    minHeight: 48,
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
    height: 22,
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
    paddingHorizontal: spacing.sm,
  },
  hintText: {
    flex: 1,
    fontFamily: typography.fontFamily,
    fontSize: 13,
    lineHeight: 18,
    color: colors.inkSecondary,
  },
  room: {
    borderTopWidth: 2,
    borderTopColor: colors.charcoal,
    paddingTop: spacing.lg,
    paddingBottom: spacing.xxl,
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
