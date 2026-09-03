import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AppState,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  useWindowDimensions,
} from 'react-native';

import { AppShell } from '@/components/app-shell';
import { ScreenState, StatusBadge } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import {
  addDays,
  dateRelativeLabel,
  formatPhone,
  friendlyDate,
  getWeekDays,
  isPastDay,
  localIsoDate,
} from '@/lib/dates';
import {
  isScheduleClosedDay,
  isScheduleShiftTime,
  scheduleSlotsForShift,
} from '@/lib/restaurant-schedule';
import { useRestaurantSchedule } from '@/lib/use-restaurant-schedule';
import { colors, radius, shadows, spacing, touchTarget, typography } from '@/theme/tokens';
import type { Location, Reservation, ReservationStatus } from '@/types/api';

type StatusFilter = 'todas' | 'confirmada' | 'cancelada' | 'finalizada';
type ShiftFilter = 'todos' | 'comida' | 'cena';

export default function AgendaScreen() {
  const { schedule } = useRestaurantSchedule();
  const { width } = useWindowDimensions();
  const isCompact = width < 840;
  const [date, setDate] = useState(localIsoDate());
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState<StatusFilter>('confirmada');
  const [location, setLocation] = useState('todas');
  const [shift, setShift] = useState<ShiftFilter>('todos');
  const [timeFilter, setTimeFilter] = useState<string | null>(null);
  const [timeFilterOpen, setTimeFilterOpen] = useState(false);
  const [locations, setLocations] = useState<Location[]>([]);
  const [items, setItems] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const dateInputRef = useRef<any>(null);
  const dayScrollRef = useRef<ScrollView>(null);
  const locationsRef = useRef<Location[]>([]);
  const locationsLoadedRef = useRef(false);

  const load = useCallback(
    async (quiet = false) => {
      if (!quiet) setLoading(true);
      setError('');
      try {
        const params: Record<string, string> = { desde: date, hasta: date, limit: '100' };
        if (query.trim()) params.q = query.trim();
        if (status !== 'todas') params.estado = status;
        if (location !== 'todas') params.ubicacion_id = location;

        const [reservations, configuredLocations] = await Promise.all([
          api.reservations(params),
          locationsLoadedRef.current ? Promise.resolve(locationsRef.current) : api.locations(),
        ]);
        if (!locationsLoadedRef.current) {
          locationsRef.current = configuredLocations;
          locationsLoadedRef.current = true;
        }
        setItems(reservations.items);
        setLocations(configuredLocations);
      } catch (reason) {
        setError(reason instanceof ApiError ? reason.message : 'No se pudo actualizar la agenda.');
      } finally {
        setLoading(false);
      }
    },
    [date, location, query, status]
  );

  useEffect(() => {
    const timeout = setTimeout(() => load(), 200);
    return () => clearTimeout(timeout);
  }, [load]);

  useFocusEffect(
    useCallback(() => {
      load(true);
    }, [load])
  );

  useEffect(() => {
    const timer = setInterval(() => load(true), 30_000);
    const state = AppState.addEventListener('change', (next) => {
      if (next === 'active') load(true);
    });
    return () => {
      clearInterval(timer);
      state.remove();
    };
  }, [load]);

  const availableTimeSlots = useMemo(
    () => scheduleSlotsForShift(schedule, date, shift),
    [schedule, date, shift]
  );

  useEffect(() => {
    if (timeFilter && !availableTimeSlots.includes(timeFilter)) {
      setTimeFilter(null);
    }
  }, [availableTimeSlots, timeFilter]);

  useEffect(() => {
    setTimeFilterOpen(false);
  }, [date, shift]);

  const filteredItems = useMemo(() => {
    return items.filter((item) => {
      if (!isScheduleShiftTime(schedule, date, item.hora_local, shift)) return false;
      if (timeFilter && item.hora_local.slice(0, 5) !== timeFilter) return false;
      return true;
    });
  }, [items, schedule, date, shift, timeFilter]);

  const activeReservationsCount = useMemo(
    () => filteredItems.filter((item) => item.estado === 'confirmada').length,
    [filteredItems]
  );
  const totalGuestsCount = useMemo(
    () =>
      filteredItems
        .filter((item) => item.estado === 'confirmada')
        .reduce((sum, item) => sum + item.personas, 0),
    [filteredItems]
  );

  const newReservationBlocked = isPastDay(date) || isScheduleClosedDay(schedule, date);
  const newReservationBlockedReason = isPastDay(date)
    ? 'No se pueden crear reservas en días pasados.'
    : isScheduleClosedDay(schedule, date)
      ? 'El local está cerrado este día, no se pueden crear reservas.'
      : '';

  const weekDays = useMemo(() => getWeekDays(date), [date]);
  const compactDays = useMemo(() => {
    const SHORT_NAMES = ['DOM', 'LUN', 'MAR', 'MIÉ', 'JUE', 'VIE', 'SÁB'];
    const [y, m] = date.split('-').map(Number);
    const numDays = new Date(y, m, 0).getDate();
    return Array.from({ length: numDays }, (_, index) => {
      const d = index + 1;
      const iso = `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const jsDate = new Date(y, m - 1, d);
      return {
        date: iso,
        dayShort: SHORT_NAMES[jsDate.getDay()],
        dayNumber: d,
        isToday: iso === localIsoDate(),
      };
    });
  }, [date]);
  const visibleDays = isCompact ? compactDays : weekDays;
  const relativeLabel = dateRelativeLabel(date);
  const formattedFriendlyDate = friendlyDate(date);

  useEffect(() => {
    if (!isCompact) return;
    const selectedIndex = visibleDays.findIndex((dayItem) => dayItem.date === date);
    if (selectedIndex < 0) return;
    const DAY_WIDTH = 56;
    const GAP = 4;
    const ITEM_TOTAL = DAY_WIDTH + GAP;
    const timer = setTimeout(() => {
      dayScrollRef.current?.scrollTo({
        x: Math.max(0, selectedIndex * ITEM_TOTAL - width / 2 + DAY_WIDTH / 2),
        animated: false,
      });
    }, 0);
    return () => clearTimeout(timer);
  }, [date, isCompact, visibleDays, width]);

  const handleOpenCalendar = () => {
    if (Platform.OS === 'web' && dateInputRef.current) {
      try {
        if (typeof dateInputRef.current.showPicker === 'function') {
          dateInputRef.current.showPicker();
        } else {
          dateInputRef.current.focus();
          dateInputRef.current.click();
        }
      } catch (err) {
        console.error('Error opening date picker:', err);
      }
    }
  };

  return (
    <AppShell
      title="Agenda"
      subtitle={relativeLabel ? `${relativeLabel} · ${formattedFriendlyDate}` : formattedFriendlyDate}
    >
      <View style={styles.weekSection}>
        <View style={[styles.calendarRow, isCompact && { top: -68 }]}>
          <View style={styles.calendarTriggerWrapper}>
            <View style={styles.calendarBtn} pointerEvents="none">
              <MaterialCommunityIcons name="calendar-month-outline" size={33} color={colors.primary} />
            </View>
            {Platform.OS === 'web' ? (
              <input
                ref={dateInputRef}
                type="date"
                value={date}
                min={localIsoDate()}
                onChange={(e) => {
                  if (e.target.value) setDate(e.target.value);
                }}
                onClick={(e) => {
                  try {
                    (e.currentTarget as any).showPicker?.();
                  } catch (_) { }
                }}
                tabIndex={0}
                aria-label="Elegir fecha del calendario"
                style={styles.hiddenNativeDateInput as any}
              />
            ) : (
              <Pressable
                onPress={handleOpenCalendar}
                style={styles.calendarOverlayPressable}
                accessibilityRole="button"
                accessibilityLabel="Elegir fecha del calendario"
              />
            )}
          </View>
        </View>
        <View style={styles.weekBar}>
          <Pressable
            onPress={() => setDate(addDays(date, -1))}
            style={({ pressed }) => [
              styles.weekNavArrow,
              isCompact && styles.weekNavArrowCompact,
              pressed && styles.pressed,
            ]}
            accessibilityRole="button"
            accessibilityLabel="Día anterior"
          >
            <MaterialCommunityIcons name="chevron-left" size={24} color={colors.ink} />
          </Pressable>

          {isCompact ? (
            <View style={styles.daysScrollWrapper}>
              <ScrollView
                ref={dayScrollRef}
                horizontal
                nestedScrollEnabled
                directionalLockEnabled
                showsHorizontalScrollIndicator={false}
                style={styles.daysScroll}
                contentContainerStyle={styles.daysRowCompact}
                accessibilityLabel="Días del calendario"
              >
                {visibleDays.map((dayItem) => {
                  const isSelected = dayItem.date === date;
                  return (
                    <Pressable
                      key={dayItem.date}
                      onPress={() => setDate(dayItem.date)}
                      style={[
                        styles.dayTab,
                        styles.dayTabCompact,
                        isSelected && styles.dayTabSelected,
                        dayItem.isToday && !isSelected && styles.dayTabToday,
                      ]}
                      accessibilityRole="button"
                      accessibilityLabel={`${dayItem.dayShort} ${dayItem.dayNumber}`}
                    >
                      <Text style={[styles.dayShortText, isSelected && styles.dayTextSelected]}>
                        {dayItem.dayShort}
                      </Text>
                      <Text style={[styles.dayNumberText, isSelected && styles.dayTextSelected]}>
                        {dayItem.dayNumber}
                      </Text>
                      {dayItem.isToday ? (
                        <View
                          style={[
                            styles.todayIndicatorDot,
                            isSelected && styles.todayIndicatorDotSelected,
                          ]}
                        />
                      ) : (
                        <View style={styles.dotPlaceholder} />
                      )}
                    </Pressable>
                  );
                })}
              </ScrollView>
            </View>
          ) : (
            <View style={styles.daysRow}>
              {visibleDays.map((dayItem) => {
                const isSelected = dayItem.date === date;
                return (
                  <Pressable
                    key={dayItem.date}
                    onPress={() => setDate(dayItem.date)}
                    style={[
                      styles.dayTab,
                      isSelected && styles.dayTabSelected,
                      dayItem.isToday && !isSelected && styles.dayTabToday,
                    ]}
                    accessibilityRole="button"
                    accessibilityLabel={`${dayItem.dayShort} ${dayItem.dayNumber}`}
                  >
                    <Text style={[styles.dayShortText, isSelected && styles.dayTextSelected]}>
                      {dayItem.dayShort}
                    </Text>
                    <Text style={[styles.dayNumberText, isSelected && styles.dayTextSelected]}>
                      {dayItem.dayNumber}
                    </Text>
                    {dayItem.isToday ? (
                      <View
                        style={[
                          styles.todayIndicatorDot,
                          isSelected && styles.todayIndicatorDotSelected,
                        ]}
                      />
                    ) : (
                      <View style={styles.dotPlaceholder} />
                    )}
                  </Pressable>
                );
              })}
            </View>
          )}

          <Pressable
            onPress={() => setDate(addDays(date, 1))}
            style={({ pressed }) => [
              styles.weekNavArrow,
              isCompact && styles.weekNavArrowCompact,
              pressed && styles.pressed,
            ]}
            accessibilityRole="button"
            accessibilityLabel="Día siguiente"
          >
            <MaterialCommunityIcons name="chevron-right" size={24} color={colors.ink} />
          </Pressable>
        </View>
      </View>

      <View style={[styles.serviceFiltersRow, isCompact && styles.serviceFiltersRowCompact]}>
        <View style={[styles.shiftsContainer, isCompact && styles.shiftsContainerCompact]}>
          {(
            [
              { id: 'todos', label: 'Todo el día', icon: 'clock-outline' },
              { id: 'comida', label: 'Comida', icon: 'weather-sunny' },
              { id: 'cena', label: 'Cena', icon: 'weather-night' },
            ] as const
          ).map((s) => {
            const isSelected = shift === s.id;
            return (
              <Pressable
                key={s.id}
                onPress={() => setShift(s.id)}
                accessibilityRole="tab"
                accessibilityState={{ selected: isSelected }}
                style={[styles.shiftTab, isSelected && styles.shiftTabActive]}
              >
                <MaterialCommunityIcons
                  name={s.icon as any}
                  size={16}
                  color={isSelected ? colors.white : colors.inkSecondary}
                  style={{ marginRight: 6 }}
                />
                <Text style={[styles.shiftTabText, isSelected && styles.shiftTabTextActive]}>
                  {s.label}
                </Text>
              </Pressable>
            );
          })}
        </View>

        <View style={[styles.timeFilterWrapper, isCompact && styles.timeFilterWrapperCompact]}>
          <Pressable
            onPress={() => availableTimeSlots.length > 0 && setTimeFilterOpen((open) => !open)}
            disabled={availableTimeSlots.length === 0}
            style={({ pressed }) => [
              styles.timeFilterButton,
              timeFilter && styles.timeFilterButtonActive,
              availableTimeSlots.length === 0 && styles.timeFilterButtonDisabled,
              pressed && styles.pressed,
            ]}
            accessibilityRole="button"
            accessibilityState={{ expanded: timeFilterOpen, disabled: availableTimeSlots.length === 0 }}
            accessibilityLabel={timeFilter ? `Filtrar por hora ${timeFilter}` : 'Filtrar por hora'}
          >
            <MaterialCommunityIcons
              name="clock-time-four-outline"
              size={17}
              color={timeFilter ? colors.primary : colors.inkSecondary}
            />
            <Text style={[styles.timeFilterButtonText, timeFilter && styles.timeFilterButtonTextActive]}>
              {timeFilter ?? 'Todas las horas'}
            </Text>
            <MaterialCommunityIcons
              name={timeFilterOpen ? 'chevron-up' : 'chevron-down'}
              size={18}
              color={colors.muted}
            />
          </Pressable>

          {timeFilterOpen ? (
            <View style={[styles.timeFilterMenu, isCompact && styles.timeFilterMenuCompact]}>
              <ScrollView
                style={styles.timeFilterMenuScroll}
                contentContainerStyle={styles.timeFilterMenuContent}
                showsVerticalScrollIndicator={false}
                nestedScrollEnabled
              >
                <Pressable
                  onPress={() => {
                    setTimeFilter(null);
                    setTimeFilterOpen(false);
                  }}
                  style={({ pressed }) => [
                    styles.timeFilterOption,
                    !timeFilter && styles.timeFilterOptionSelected,
                    pressed && styles.pressed,
                  ]}
                >
                  <Text style={[styles.timeFilterOptionText, !timeFilter && styles.timeFilterOptionTextSelected]}>
                    Todas las horas
                  </Text>
                  {!timeFilter ? (
                    <MaterialCommunityIcons name="check" size={17} color={colors.primary} />
                  ) : null}
                </Pressable>
                {availableTimeSlots.map((slot) => {
                  const selected = timeFilter === slot;
                  return (
                    <Pressable
                      key={slot}
                      onPress={() => {
                        setTimeFilter(slot);
                        setTimeFilterOpen(false);
                      }}
                      style={({ pressed }) => [
                        styles.timeFilterOption,
                        selected && styles.timeFilterOptionSelected,
                        pressed && styles.pressed,
                      ]}
                    >
                      <Text style={[styles.timeFilterOptionText, selected && styles.timeFilterOptionTextSelected]}>
                        {slot}
                      </Text>
                      {selected ? (
                        <MaterialCommunityIcons name="check" size={17} color={colors.primary} />
                      ) : null}
                    </Pressable>
                  );
                })}
              </ScrollView>
            </View>
          ) : null}
        </View>
      </View>

      <View style={styles.searchContainer}>
        <MaterialCommunityIcons name="magnify" size={20} color={colors.muted} style={styles.searchIcon} />
        <TextInput
          style={styles.searchInput}
          value={query}
          onChangeText={setQuery}
          placeholder="Buscar por cliente o teléfono..."
          placeholderTextColor={colors.mutedLight}
          accessibilityLabel="Buscar reservas"
          returnKeyType="search"
        />
        {query.length > 0 ? (
          <Pressable
            onPress={() => setQuery('')}
            style={styles.searchClearBtn}
            accessibilityRole="button"
            accessibilityLabel="Borrar búsqueda"
          >
            <MaterialCommunityIcons name="close-circle" size={18} color={colors.muted} />
          </Pressable>
        ) : null}
      </View>

      {isCompact ? (
        <View style={[styles.filtersRowContainer, styles.filtersRowContainerCompact]}>
          <MobileFilterRow label="Estado">
            <FilterChip
              label="Confirmadas"
              active={status === 'confirmada'}
              onPress={() => setStatus(status === 'confirmada' ? 'todas' : 'confirmada')}
              compact
            />
            <FilterChip
              label="Canceladas"
              active={status === 'cancelada'}
              onPress={() => setStatus(status === 'cancelada' ? 'todas' : 'cancelada')}
              compact
            />
            <FilterChip
              label="Finalizadas"
              active={status === 'finalizada'}
              onPress={() => setStatus(status === 'finalizada' ? 'todas' : 'finalizada')}
              compact
            />
            <FilterChip
              label="Todas"
              active={status === 'todas'}
              onPress={() => setStatus('todas')}
              compact
            />
          </MobileFilterRow>

          <MobileFilterRow label="Zona">
            <FilterChip
              label="Todas"
              active={location === 'todas'}
              onPress={() => setLocation('todas')}
              compact
            />
            {locations.map((loc) => (
              <FilterChip
                key={loc.id}
                label={loc.nombre}
                active={location === loc.id}
                onPress={() => setLocation(location === loc.id ? 'todas' : loc.id)}
                compact
              />
            ))}
          </MobileFilterRow>
        </View>
      ) : (
        <View style={styles.filtersRowContainer}>
          <View style={styles.statusFiltersGroup}>
            <Text style={styles.locationGroupLabel}>Estado</Text>
            <FilterChip
              label="Confirmadas"
              active={status === 'confirmada'}
              onPress={() => setStatus(status === 'confirmada' ? 'todas' : 'confirmada')}
            />
            <FilterChip
              label="Canceladas"
              active={status === 'cancelada'}
              onPress={() => setStatus(status === 'cancelada' ? 'todas' : 'cancelada')}
            />
            <FilterChip
              label="Finalizadas"
              active={status === 'finalizada'}
              onPress={() => setStatus(status === 'finalizada' ? 'todas' : 'finalizada')}
            />
            <FilterChip label="Todas" active={status === 'todas'} onPress={() => setStatus('todas')} />
          </View>

          <View style={styles.locationFiltersGroup}>
            <Text style={styles.locationGroupLabel}>Zona</Text>
            <FilterChip
              label="Todas"
              active={location === 'todas'}
              onPress={() => setLocation('todas')}
            />
            {locations.map((loc) => (
              <FilterChip
                key={loc.id}
                label={loc.nombre}
                active={location === loc.id}
                onPress={() => setLocation(location === loc.id ? 'todas' : loc.id)}
              />
            ))}
          </View>
        </View>
      )}

      <View style={styles.statsBar}>
        <View style={styles.statsMetrics}>
          <Text style={styles.statsNumber}>{totalGuestsCount}</Text>
          <Text style={styles.statsLabel}>comensales</Text>
          <Text style={styles.statsDot}>·</Text>
          <Text style={styles.statsNumber}>{activeReservationsCount}</Text>
          <Text style={styles.statsLabel}>
            {activeReservationsCount === 1 ? 'reserva confirmada' : 'reservas confirmadas'}
          </Text>
        </View>
      </View>

      {isCompact ? (
        <Pressable
          onPress={() => router.push({ pathname: '/reserva', params: { mode: 'new', date } })}
          disabled={newReservationBlocked}
          style={({ pressed }) => [
            styles.fab,
            styles.fabInFlow,
            pressed && styles.fabPressed,
            newReservationBlocked && styles.fabDisabled,
          ]}
          accessibilityRole="button"
          accessibilityState={{ disabled: newReservationBlocked }}
          accessibilityLabel={newReservationBlocked ? newReservationBlockedReason : 'Crear nueva reserva'}
        >
          <MaterialCommunityIcons name="plus" size={22} color={colors.white} />
          <Text style={styles.fabText}>Nueva reserva</Text>
        </Pressable>
      ) : null}

      {newReservationBlocked ? (
        <Text style={styles.newReservationBlockedText}>{newReservationBlockedReason}</Text>
      ) : null}

      {loading ? (
        <ScreenState
          loading
          title="Preparando la sala"
          message="Cargando las reservas y disponibilidad del día..."
        />
      ) : error ? (
        <ScreenState
          title="Agenda no disponible"
          message={error}
          actionLabel="Reintentar"
          onAction={() => load()}
          icon="alert-circle-outline"
        />
      ) : filteredItems.length === 0 ? (
        <ScreenState
          title="Sin reservas que mostrar"
          message={
            query.trim()
              ? `No hay coincidencias para "${query}".`
              : 'No hay reservas registradas para esta fecha y filtros seleccionados.'
          }
          icon="calendar-blank-outline"
        />
      ) : (
        <View style={styles.reservationList}>
          {filteredItems.map((item, index) => (
            <ReservationRow key={item.id} reservation={item} isLast={index === filteredItems.length - 1} />
          ))}
        </View>
      )}

      {!isCompact ? <View style={styles.bottomListSpacer} /> : null}

      {!isCompact ? (
        <Pressable
          onPress={() => router.push({ pathname: '/reserva', params: { mode: 'new', date } })}
          disabled={newReservationBlocked}
          style={({ pressed }) => [
            styles.fab,
            styles.fabWide,
            pressed && styles.fabPressed,
            newReservationBlocked && styles.fabDisabled,
          ]}
          accessibilityRole="button"
          accessibilityState={{ disabled: newReservationBlocked }}
          accessibilityLabel={newReservationBlocked ? newReservationBlockedReason : 'Crear nueva reserva'}
        >
          <MaterialCommunityIcons name="plus" size={22} color={colors.white} />
          <Text style={styles.fabText}>Nueva reserva</Text>
        </Pressable>
      ) : null}
    </AppShell>
  );
}

function MobileFilterRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <View style={styles.mobileFilterRow}>
      <Text style={styles.mobileFilterLabel}>{label}</Text>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={styles.mobileFilterScroll}
        contentContainerStyle={styles.mobileFilterSegments}
      >
        {children}
      </ScrollView>
    </View>
  );
}

function FilterChip({
  label,
  active,
  onPress,
  compact = false,
}: {
  label: string;
  active: boolean;
  onPress: () => void;
  compact?: boolean;
}) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityState={{ selected: active }}
      style={({ pressed }) => [
        styles.filterChip,
        compact && styles.filterSegment,
        active && styles.filterChipActive,
        compact && active && styles.filterSegmentActive,
        pressed && styles.pressed,
      ]}
    >
      <Text
        style={[
          styles.filterChipText,
          compact && styles.filterSegmentText,
          active && styles.filterChipTextActive,
        ]}
      >
        {label}
      </Text>
    </Pressable>
  );
}

function ReservationRow({
  reservation,
  isLast,
}: {
  reservation: Reservation;
  isLast: boolean;
}) {
  const tableDisplay =
    reservation.mesas && reservation.mesas.length > 0
      ? reservation.mesas.map((m) => `M${m.id} (${m.capacidad}p)`).join(' + ')
      : 'Sin mesa asignada';

  const isCancelled = reservation.estado === 'cancelada';
  const isFinished = reservation.estado === 'finalizada';

  return (
    <Pressable
      onPress={() => router.push({ pathname: '/reserva', params: { id: String(reservation.id) } })}
      style={({ pressed }) => [
        styles.rowItem,
        isLast && styles.rowItemLast,
        isCancelled && styles.rowItemCancelled,
        isFinished && styles.rowItemFinished,
        pressed && styles.rowItemPressed,
      ]}
      accessibilityRole="button"
      accessibilityLabel={`Reserva de ${reservation.nombre}, ${reservation.personas} personas a las ${reservation.hora_local}`}
    >
      <View style={styles.rowTimeCol}>
        <Text style={[styles.rowTimeText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
          {reservation.hora_local}
        </Text>
        <View
          style={[
            styles.rowTimePill,
            reservation.estado === 'confirmada' && styles.rowTimePillActive,
            isFinished && styles.rowTimePillNeutral,
            isCancelled && styles.rowTimePillDanger,
          ]}
        />
      </View>

      <View style={styles.rowDetailsCol}>
        <View style={styles.rowTopRow}>
          <Text
            style={[styles.rowGuestName, (isCancelled || isFinished) && styles.rowTextCancelled]}
            numberOfLines={1}
          >
            {reservation.nombre}
          </Text>
          <StatusBadge status={reservation.estado} />
        </View>

        {reservation.codigo_confirmacion ? (
          <View style={styles.rowCodeRow}>
            <MaterialCommunityIcons name="ticket-confirmation-outline" size={14} color={colors.primary} />
            <Text style={[styles.rowCodeText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
              {reservation.codigo_confirmacion}
            </Text>
          </View>
        ) : null}

        <View style={styles.rowMetaRow}>
          <View style={styles.metaItem}>
            <MaterialCommunityIcons name="account-group-outline" size={14} color={colors.inkSecondary} />
            <Text style={[styles.metaText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
              {reservation.personas} {reservation.personas === 1 ? 'persona' : 'personas'}
            </Text>
          </View>

          <Text style={styles.metaDot}>·</Text>

          <View style={styles.metaItem}>
            <MaterialCommunityIcons name="map-marker-outline" size={14} color={colors.inkSecondary} />
            <Text style={[styles.metaText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
              {reservation.ubicacion?.nombre || 'Sala'}
            </Text>
          </View>
        </View>

        <View style={styles.metaItemFull}>
          <MaterialCommunityIcons name="silverware-fork-knife" size={14} color={colors.primary} />
          <Text style={[styles.metaTableText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
            {tableDisplay}
          </Text>
        </View>

        <View style={styles.rowPhoneRow}>
          <MaterialCommunityIcons name="phone-outline" size={13} color={colors.muted} />
          <Text style={[styles.rowPhoneText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
            {formatPhone(reservation.telefono)}
          </Text>
        </View>
      </View>

      <View style={styles.rowChevron}>
        <MaterialCommunityIcons name="chevron-right" size={22} color={colors.mutedLight} />
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  pressed: {
    opacity: 0.75,
  },
  weekSection: {
    marginBottom: spacing.sm,
    position: 'relative',
  },
  calendarRow: {
    position: 'absolute',
    top: -72.5,
    right: 0,
    zIndex: 10,
    alignItems: 'center',
    justifyContent: 'center',
  },
  weekBar: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.xs + 2,
    borderWidth: 1,
    borderColor: colors.line,
    minHeight: 62,
    overflow: 'hidden',
    ...shadows.sm,
  },
  weekNavArrow: {
    width: 40,
    height: 50,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSubtle,
    alignItems: 'center',
    justifyContent: 'center',
    cursor: 'pointer',
  } as any,
  weekNavArrowCompact: {
    display: 'none',
  },
  daysRow: {
    flex: 1,
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.xs,
    gap: 4,
  },
  daysScrollWrapper: {
    flex: 1,
    overflow: 'hidden',
  },
  daysScroll: {
    flex: 1,
  },
  daysRowCompact: {
    flexDirection: 'row',
    flexGrow: 0,
    justifyContent: 'flex-start',
    alignItems: 'stretch',
    paddingHorizontal: spacing.xs,
    gap: 4,
  },
  dayTab: {
    flex: 1,
    minHeight: 50,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSubtle,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 5,
    cursor: 'pointer',
  } as any,
  dayTabCompact: {
    flexGrow: 0,
    flexShrink: 0,
    flexBasis: 56,
    width: 56,
    minHeight: 54,
  },
  dayTabToday: {
    borderWidth: 1.5,
    borderColor: colors.primaryBorder,
  },
  dayTabSelected: {
    backgroundColor: colors.charcoal,
  },
  dayShortText: {
    fontFamily: typography.fontFamily,
    fontSize: 10.5,
    fontWeight: '700',
    color: colors.muted,
    letterSpacing: 0.2,
  },
  dayNumberText: {
    fontFamily: typography.fontFamily,
    fontSize: 16,
    fontWeight: '800',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
    marginTop: 1,
  },
  dayTextSelected: {
    color: colors.white,
  },
  todayIndicatorDot: {
    width: 4,
    height: 4,
    borderRadius: 2,
    backgroundColor: colors.primary,
    marginTop: 2,
  },
  todayIndicatorDotSelected: {
    backgroundColor: colors.primary,
  },
  dotPlaceholder: {
    width: 4,
    height: 4,
    marginTop: 2,
  },
  calendarTriggerWrapper: {
    position: 'relative',
    width: 60,
    height: 58,
    marginLeft: spacing.xs,
  },
  calendarBtn: {
    width: 58,
    height: 58,
    borderRadius: radius.sm,
    backgroundColor: colors.primarySubtle,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.primaryBorder,
  },
  calendarOverlayPressable: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
  },
  hiddenNativeDateInput: {
    position: 'absolute',
    top: 0,
    left: 0,
    width: '100%',
    height: '100%',
    opacity: 0,
    cursor: 'pointer',
    zIndex: 10,
    borderWidth: 0,
    padding: 0,
    margin: 0,
  },
  serviceFiltersRow: {
    flexDirection: 'row',
    alignItems: 'stretch',
    gap: spacing.sm,
    marginBottom: spacing.md,
    position: 'relative',
    zIndex: 40,
  },
  serviceFiltersRowCompact: {
    flexDirection: 'column',
    gap: spacing.xs + 2,
  },
  shiftsContainer: {
    flex: 1,
    flexDirection: 'row',
    backgroundColor: colors.surfaceSubtle,
    borderRadius: radius.md,
    padding: 4,
    borderWidth: 1,
    borderColor: colors.line,
    minHeight: 44,
  },
  shiftsContainerCompact: {
    width: '100%',
  },
  shiftTab: {
    flex: 1,
    minHeight: 36,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.sm,
    paddingHorizontal: spacing.sm,
  },
  shiftTabActive: {
    backgroundColor: colors.primary,
    ...shadows.sm,
  },
  shiftTabText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.inkSecondary,
  },
  shiftTabTextActive: {
    color: colors.white,
    fontWeight: '700',
  },
  timeFilterWrapper: {
    width: 178,
    position: 'relative',
    zIndex: 60,
  },
  timeFilterWrapperCompact: {
    width: '100%',
  },
  timeFilterButton: {
    minHeight: 44,
    height: '100%',
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.xs,
    paddingHorizontal: spacing.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    ...shadows.sm,
  },
  timeFilterButtonActive: {
    borderColor: colors.primaryBorder,
    backgroundColor: colors.primarySubtle,
  },
  timeFilterButtonDisabled: {
    opacity: 0.55,
  },
  timeFilterButtonText: {
    flex: 1,
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.inkSecondary,
  },
  timeFilterButtonTextActive: {
    color: colors.primary,
    fontWeight: '700',
  },
  timeFilterMenu: {
    position: 'absolute',
    top: 50,
    right: 0,
    width: 178,
    maxHeight: 292,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    overflow: 'hidden',
    ...shadows.fab,
  },
  timeFilterMenuCompact: {
    left: 0,
    right: 0,
    width: '100%',
  },
  timeFilterMenuScroll: {
    maxHeight: 292,
  },
  timeFilterMenuContent: {
    paddingVertical: 4,
  },
  timeFilterOption: {
    minHeight: 42,
    paddingHorizontal: spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.sm,
  },
  timeFilterOptionSelected: {
    backgroundColor: colors.primarySubtle,
  },
  timeFilterOptionText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.inkSecondary,
    fontVariant: ['tabular-nums'],
  },
  timeFilterOptionTextSelected: {
    color: colors.primary,
    fontWeight: '700',
  },
  searchContainer: {
    minHeight: 44,
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    paddingHorizontal: spacing.md,
    marginBottom: spacing.sm,
  },
  searchIcon: {
    marginRight: spacing.sm,
  },
  searchInput: {
    flex: 1,
    fontFamily: typography.fontFamily,
    fontSize: 14,
    color: colors.ink,
    minHeight: 40,
    outlineStyle: 'none',
  } as any,
  searchClearBtn: {
    padding: spacing.xs,
  },
  filtersRowContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    flexWrap: 'wrap',
    marginBottom: spacing.md,
  },
  filtersRowContainerCompact: {
    alignItems: 'stretch',
    gap: spacing.sm,
  },
  statusFiltersGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs + 2,
    flexWrap: 'wrap',
  },
  locationFiltersGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs + 2,
    flexWrap: 'wrap',
    marginLeft: 'auto',
  },
  locationGroupLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '600',
    color: colors.muted,
    marginRight: 2,
  },
  mobileFilterRow: {
    width: '100%',
    flexWrap: 'nowrap',
    gap: spacing.sm,
    marginLeft: 0,
  },
  mobileFilterLabel: {
    width: 48,
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '700',
    color: colors.inkSecondary,
  },
  mobileFilterScroll: {
    flex: 1,
  },
  mobileFilterSegments: {
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.sm,
    overflow: 'hidden',
    backgroundColor: colors.surface,
  },
  filterChip: {
    minHeight: 32,
    paddingHorizontal: spacing.md,
    borderRadius: radius.pill,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
    alignItems: 'center',
    justifyContent: 'center',
  },
  filterChipActive: {
    backgroundColor: colors.charcoal,
    borderColor: colors.charcoal,
  },
  filterChipText: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '600',
    color: colors.inkSecondary,
  },
  filterChipTextActive: {
    color: colors.white,
    fontWeight: '700',
  },
  filterSegment: {
    minHeight: 44,
    paddingHorizontal: spacing.sm + 2,
    borderRadius: 0,
    borderWidth: 0,
    borderRightWidth: 1,
    borderRightColor: colors.line,
    backgroundColor: colors.surface,
  },
  filterSegmentActive: {
    backgroundColor: colors.charcoal,
    borderRightColor: colors.charcoal,
  },
  filterSegmentText: {
    fontSize: 11.5,
  },
  statsBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.xs,
    marginBottom: spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
  statsMetrics: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  statsNumber: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '800',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  statsLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.muted,
  },
  statsDot: {
    color: colors.primary,
    fontWeight: '900',
    marginHorizontal: 4,
  },
  reservationList: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.line,
    overflow: 'hidden',
    ...shadows.sm,
  },
  rowItem: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: spacing.md + 4,
    paddingHorizontal: spacing.lg + 2,
    borderBottomWidth: 1,
    borderBottomColor: colors.lineSubtle,
    backgroundColor: colors.surface,
    minHeight: 86,
    gap: spacing.sm,
    cursor: 'pointer',
  } as any,
  rowItemLast: {
    borderBottomWidth: 0,
  },
  rowItemCancelled: {
    backgroundColor: '#FAFAFA',
    opacity: 0.78,
  },
  rowItemFinished: {
    backgroundColor: colors.neutralBg,
  },
  rowItemPressed: {
    backgroundColor: colors.surfaceHighlight,
  },
  rowTimeCol: {
    width: 64,
    alignItems: 'flex-start',
    justifyContent: 'center',
    gap: 6,
  },
  rowTimeText: {
    fontFamily: typography.fontFamily,
    fontSize: 18,
    fontWeight: '800',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  rowTimePill: {
    width: 28,
    height: 3.5,
    borderRadius: 2,
    backgroundColor: colors.line,
  },
  rowTimePillActive: {
    backgroundColor: colors.primary,
  },
  rowTimePillNeutral: {
    backgroundColor: colors.neutral,
  },
  rowTimePillDanger: {
    backgroundColor: colors.danger,
  },
  rowDetailsCol: {
    flex: 1,
    gap: 5,
    paddingLeft: spacing.xs,
  },
  rowTopRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.sm,
  },
  rowGuestName: {
    fontFamily: typography.fontFamily,
    fontSize: 17,
    fontWeight: '700',
    color: colors.ink,
    flex: 1,
  },
  rowMetaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: 6,
  },
  metaItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  metaItemFull: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 4,
    flexWrap: 'wrap',
  },
  metaText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.inkSecondary,
    fontWeight: '500',
  },
  metaTableText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.primary,
    fontWeight: '600',
    flexShrink: 1,
    flexWrap: 'wrap',
  },
  metaDot: {
    color: colors.mutedLight,
    fontSize: 11,
  },
  rowPhoneRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginTop: 1,
  },
  rowPhoneText: {
    fontFamily: typography.fontFamily,
    fontSize: 12.5,
    color: colors.muted,
    fontVariant: ['tabular-nums'],
  },
  rowCodeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginTop: 1,
  },
  rowCodeText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '700',
    color: colors.primary,
  },
  rowTextCancelled: {
    color: colors.muted,
  },
  rowChevron: {
    paddingLeft: spacing.xs,
  },
  fab: {
    position: (Platform.OS === 'web' ? 'fixed' : 'absolute') as any,
    right: spacing.lg,
    minHeight: 50,
    backgroundColor: colors.primary,
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: spacing.lg,
    borderRadius: radius.pill,
    gap: spacing.xs + 2,
    zIndex: 90,
    ...shadows.fab,
  },
  fabInFlow: {
    position: 'relative',
    right: 'auto',
    width: '100%',
    justifyContent: 'center',
    marginBottom: spacing.md,
    minHeight: touchTarget,
  } as any,
  fabWide: {
    bottom: 28,
  },
  fabPressed: {
    backgroundColor: colors.primaryActive,
    transform: [{ scale: 0.97 }],
  },
  fabDisabled: {
    backgroundColor: colors.mutedLight,
    opacity: 0.6,
    ...(Platform.OS === 'web' ? ({ cursor: 'not-allowed' } as any) : null),
  },
  newReservationBlockedText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.inkSecondary,
    textAlign: 'center',
    marginBottom: spacing.md,
  },
  fabText: {
    fontFamily: typography.fontFamily,
    color: colors.white,
    fontSize: 14,
    fontWeight: '700',
    letterSpacing: -0.2,
  },
  bottomListSpacer: {
    height: 72,
  },
});
