import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { ObservationsNotice } from '@/components/observations-notice';
import { DateTimePicker } from '@expo/ui/community/datetime-picker';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AppState,
  Modal,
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
  deviceReservationTime,
  friendlyDate,
  getWeekDays,
  isPastDay,
  localIsoDate,
} from '@/lib/dates';
import {
  isScheduleClosedDay,
  isScheduleShiftTime,
  isScheduleTimeInRange,
  scheduleSlotsForShift,
  scheduleTimeRangeLabel,
} from '@/lib/restaurant-schedule';
import { useRestaurantSchedule } from '@/lib/use-restaurant-schedule';
import { colors, radius, shadows, spacing, touchTarget, typography } from '@/theme/tokens';
import type { Location, Reservation } from '@/types/api';

type StatusFilter = 'todas' | 'confirmada' | 'cancelada' | 'finalizada';
type ShiftFilter = 'todos' | 'comida' | 'cena';

export default function AgendaScreen() {
  const { schedule } = useRestaurantSchedule();
  const { width } = useWindowDimensions();
  const isCompact = width < 840;
  const [initialDate] = useState(() => localIsoDate());
  const [date, setDate] = useState(initialDate);
  useEffect(() => {
    if (!schedule) return;
    const timer = setTimeout(() => setDate((current) => current === initialDate ? localIsoDate(new Date(), schedule.timezone) : current), 0);
    return () => clearTimeout(timer);
  }, [schedule, initialDate]);
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState<StatusFilter>('confirmada');
  const [location, setLocation] = useState('todas');
  const [shift, setShift] = useState<ShiftFilter>('todos');
  const [timeFilter, setTimeFilter] = useState<string | null>(null);
  const [nativeDatePickerOpen, setNativeDatePickerOpen] = useState(false);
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

  useFocusEffect(useCallback(() => { load(true); }, [load]));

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
  const activeTimeFilter = timeFilter && availableTimeSlots.includes(timeFilter) ? timeFilter : null;

  function selectDate(nextDate: string) {
    setDate(nextDate);
  }

  function selectShift(nextShift: ShiftFilter) {
    setShift(nextShift);
  }

  const filteredItems = useMemo(() => {
    return items.filter((item) => {
      if (!isScheduleShiftTime(schedule, date, item.hora_local, shift)) return false;
      if (activeTimeFilter && !isScheduleTimeInRange(schedule, item.hora_local, activeTimeFilter)) return false;
      return true;
    });
  }, [items, schedule, date, shift, activeTimeFilter]);

  const activeReservationsCount = useMemo(
    () => filteredItems.filter((item) => item.estado === 'confirmada').length,
    [filteredItems]
  );
  const totalGuestsCount = useMemo(
    () => filteredItems
      .filter((item) => item.estado === 'confirmada')
      .reduce((sum, item) => sum + item.personas, 0),
    [filteredItems]
  );

  const newReservationBlocked = isPastDay(date, new Date(), schedule?.timezone) || isScheduleClosedDay(schedule, date);
  const newReservationBlockedReason = isPastDay(date, new Date(), schedule?.timezone)
    ? 'No se pueden crear reservas en días pasados.'
    : isScheduleClosedDay(schedule, date)
      ? 'El local está cerrado este día, no se pueden crear reservas.'
      : '';

  const weekDays = useMemo(() => getWeekDays(date, schedule?.timezone), [date, schedule?.timezone]);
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
        isToday: iso === localIsoDate(new Date(), schedule?.timezone),
      };
    });
  }, [date, schedule?.timezone]);
  const visibleDays = isCompact ? compactDays : weekDays;
  const relativeLabel = dateRelativeLabel(date, schedule?.timezone);
  const formattedFriendlyDate = friendlyDate(date);

  useEffect(() => {
    if (!isCompact) return;
    const selectedIndex = visibleDays.findIndex((dayItem) => dayItem.date === date);
    if (selectedIndex < 0) return;
    const DAY_WIDTH = 56;
    const GAP = 4;
    const timer = setTimeout(() => {
      dayScrollRef.current?.scrollTo({
        x: Math.max(0, selectedIndex * (DAY_WIDTH + GAP) - width / 2 + DAY_WIDTH / 2),
        animated: false,
      });
    }, 0);
    return () => clearTimeout(timer);
  }, [date, isCompact, visibleDays, width]);

  const handleOpenCalendar = () => {
    if (Platform.OS === 'web' && dateInputRef.current) {
      try {
        if (typeof dateInputRef.current.showPicker === 'function') dateInputRef.current.showPicker();
        else {
          dateInputRef.current.focus();
          dateInputRef.current.click();
        }
      } catch (err) {
        console.error('Error opening date picker:', err);
      }
    } else {
      setNativeDatePickerOpen(true);
    }
  };

  function selectNativeDate(nextDate: Date) {
    const nextIsoDate = [nextDate.getFullYear(), nextDate.getMonth() + 1, nextDate.getDate()]
      .map((value, index) => index === 0 ? String(value) : String(value).padStart(2, '0'))
      .join('-');
    if (nextIsoDate >= localIsoDate(new Date(), schedule?.timezone)) selectDate(nextIsoDate);
    setNativeDatePickerOpen(false);
  }

  return (
    <AppShell
      title="Agenda"
      subtitle={relativeLabel ? `${relativeLabel} · ${formattedFriendlyDate}` : formattedFriendlyDate}
    >
      <View style={styles.agendaPrimary}>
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
                min={localIsoDate(new Date(), schedule?.timezone)}
                onChange={(e) => { if (e.target.value) selectDate(e.target.value); }}
                onClick={(e) => {
                  try { (e.currentTarget as any).showPicker?.(); } catch { }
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

        {Platform.OS !== 'web' && nativeDatePickerOpen ? (
          <DateTimePicker
            value={new Date(`${date}T12:00:00`)}
            mode="date"
            minimumDate={new Date(`${localIsoDate(new Date(), schedule?.timezone)}T00:00:00`)}
            presentation="dialog"
            accentColor={colors.primary}
            positiveButton={{ label: 'Aceptar' }}
            negativeButton={{ label: 'Cancelar' }}
            onValueChange={(_, selectedDate) => selectNativeDate(selectedDate)}
            onDismiss={() => setNativeDatePickerOpen(false)}
          />
        ) : null}

        <View style={styles.weekBar}>
          <Pressable
            onPress={() => selectDate(addDays(date, -1))}
            style={({ pressed }) => [styles.weekNavArrow, isCompact && styles.weekNavArrowCompact, pressed && styles.pressed]}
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
                {visibleDays.map((dayItem) => (
                  <DayTab key={dayItem.date} dayItem={dayItem} selected={dayItem.date === date} compact onPress={() => selectDate(dayItem.date)} />
                ))}
              </ScrollView>
            </View>
          ) : (
            <View style={styles.daysRow}>
              {visibleDays.map((dayItem) => (
                <DayTab key={dayItem.date} dayItem={dayItem} selected={dayItem.date === date} onPress={() => selectDate(dayItem.date)} />
              ))}
            </View>
          )}

          <Pressable
            onPress={() => selectDate(addDays(date, 1))}
            style={({ pressed }) => [styles.weekNavArrow, isCompact && styles.weekNavArrowCompact, pressed && styles.pressed]}
            accessibilityRole="button"
            accessibilityLabel="Día siguiente"
          >
            <MaterialCommunityIcons name="chevron-right" size={24} color={colors.ink} />
          </Pressable>
        </View>
        </View>

        <View style={styles.serviceFiltersRow}>
        <View style={styles.shiftsContainer}>
          {([
            { id: 'todos', label: 'Todo el día', icon: 'clock-outline' },
            { id: 'comida', label: 'Comida', icon: 'weather-sunny' },
            { id: 'cena', label: 'Cena', icon: 'weather-night' },
          ] as const).map((serviceShift) => {
            const selected = shift === serviceShift.id;
            return (
              <Pressable
                key={serviceShift.id}
                onPress={() => selectShift(serviceShift.id)}
                accessibilityRole="tab"
                accessibilityState={{ selected }}
                style={[styles.shiftTab, selected && styles.shiftTabActive]}
              >
                <MaterialCommunityIcons
                  name={serviceShift.icon as any}
                  size={16}
                  color={selected ? colors.white : colors.inkSecondary}
                  style={{ marginRight: 6 }}
                />
                <Text style={[styles.shiftTabText, selected && styles.shiftTabTextActive]}>{serviceShift.label}</Text>
              </Pressable>
            );
          })}
        </View>

        <AgendaSelect
          label="Rango horario"
          value={activeTimeFilter || 'todas'}
          onValueChange={(value) => setTimeFilter(value === 'todas' ? null : value)}
          icon="clock-time-four-outline"
          labelInside
          style={styles.timeRangeSelect}
          options={[
            { label: 'Sin rango específico', value: 'todas' },
            ...availableTimeSlots.map((slot) => ({ label: scheduleTimeRangeLabel(schedule, slot), value: slot })),
          ]}
        />
        </View>
      </View>

      <View style={styles.secondaryFiltersPanel}>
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
          <Pressable onPress={() => setQuery('')} style={styles.searchClearBtn} accessibilityRole="button" accessibilityLabel="Borrar búsqueda">
            <MaterialCommunityIcons name="close-circle" size={18} color={colors.muted} />
          </Pressable>
        ) : null}
        </View>

        <View style={styles.agendaSelectRow}>
          <AgendaSelect
            label="Estado"
            value={status}
            onValueChange={(value) => setStatus(value as StatusFilter)}
            icon="check-circle-outline"
            style={[styles.secondaryAgendaSelect, !isCompact && styles.secondaryAgendaSelectWide]}
            options={[
              { label: 'Confirmadas', value: 'confirmada' },
              { label: 'Canceladas', value: 'cancelada' },
              { label: 'Finalizadas', value: 'finalizada' },
              { label: 'Todas', value: 'todas' },
            ]}
          />
          <AgendaSelect
            label="Zona"
            value={location}
            onValueChange={setLocation}
            icon="map-marker-outline"
            style={[styles.secondaryAgendaSelect, !isCompact && styles.secondaryAgendaSelectWide]}
            options={[
              { label: 'Todas', value: 'todas' },
              ...locations.map((loc) => ({ label: loc.nombre, value: loc.id })),
            ]}
          />
        </View>
      </View>

      <View style={styles.statsBar}>
        <View style={styles.statsMetrics}>
          <Text style={styles.statsNumber}>{totalGuestsCount}</Text>
          <Text style={styles.statsLabel}>comensales</Text>
          <Text style={styles.statsDot}>·</Text>
          <Text style={styles.statsNumber}>{activeReservationsCount}</Text>
          <Text style={styles.statsLabel}>{activeReservationsCount === 1 ? 'reserva confirmada' : 'reservas confirmadas'}</Text>
        </View>
      </View>

      {isCompact ? (
        <Pressable
          onPress={() => router.push({ pathname: '/reserva', params: { mode: 'new', date } })}
          disabled={newReservationBlocked}
          style={({ pressed }) => [styles.fab, styles.fabInFlow, pressed && styles.fabPressed, newReservationBlocked && styles.fabDisabled]}
          accessibilityRole="button"
          accessibilityState={{ disabled: newReservationBlocked }}
          accessibilityLabel={newReservationBlocked ? newReservationBlockedReason : 'Crear nueva reserva'}
        >
          <MaterialCommunityIcons name="plus" size={22} color={colors.white} />
          <Text style={styles.fabText}>Nueva reserva</Text>
        </Pressable>
      ) : null}

      {newReservationBlocked ? <Text style={styles.newReservationBlockedText}>{newReservationBlockedReason}</Text> : null}

      {loading ? (
        <ScreenState loading title="Preparando la sala" message="Cargando las reservas y disponibilidad del día..." />
      ) : error ? (
        <ScreenState title="Agenda no disponible" message={error} actionLabel="Reintentar" onAction={() => load()} icon="alert-circle-outline" />
      ) : filteredItems.length === 0 ? (
        <ScreenState
          title="Sin reservas que mostrar"
          message={query.trim() ? `No hay coincidencias para "${query}".` : 'No hay reservas registradas para esta fecha y filtros seleccionados.'}
          icon="calendar-blank-outline"
        />
      ) : (
        <View style={styles.reservationList}>
          {filteredItems.map((item, index) => (
            <ReservationRow key={item.id} reservation={item} isLast={index === filteredItems.length - 1} />
          ))}
        </View>
      )}

      {!isCompact ? (
        <Pressable
          onPress={() => router.push({ pathname: '/reserva', params: { mode: 'new', date } })}
          disabled={newReservationBlocked}
          style={({ pressed }) => [styles.fab, styles.fabWide, pressed && styles.fabPressed, newReservationBlocked && styles.fabDisabled]}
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

function DayTab({ dayItem, selected, compact = false, onPress }: {
  dayItem: { date: string; dayShort: string; dayNumber: number; isToday: boolean };
  selected: boolean;
  compact?: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      onPress={onPress}
      style={[styles.dayTab, compact && styles.dayTabCompact, selected && styles.dayTabSelected, dayItem.isToday && !selected && styles.dayTabToday]}
      accessibilityRole="button"
      accessibilityLabel={`${dayItem.dayShort} ${dayItem.dayNumber}`}
    >
      <Text style={[styles.dayShortText, selected && styles.dayTextSelected]}>{dayItem.dayShort}</Text>
      <Text style={[styles.dayNumberText, selected && styles.dayTextSelected]}>{dayItem.dayNumber}</Text>
      {dayItem.isToday ? <View style={[styles.todayIndicatorDot, selected && styles.todayIndicatorDotSelected]} /> : <View style={styles.dotPlaceholder} />}
    </Pressable>
  );
}

type AgendaSelectOption = { label: string; value: string };
type SelectAnchor = { x: number; y: number; width: number; height: number };

function AgendaSelect({
  label,
  value,
  onValueChange,
  options,
  icon,
  labelInside = false,
  style,
}: {
  label: string;
  value: string;
  onValueChange: (value: string) => void;
  options: AgendaSelectOption[];
  icon: string;
  labelInside?: boolean;
  style?: any;
}) {
  const [open, setOpen] = useState(false);
  const [anchor, setAnchor] = useState<SelectAnchor | null>(null);
  const triggerRef = useRef<any>(null);
  const { width, height } = useWindowDimensions();
  // Android debe comportarse como la versión web: el menú se ancla al
  // selector que lo abre. El bottom sheet nativo fue el origen del menú
  // desplazado al margen inferior de la pantalla en la app Android.
  const useSheet = Platform.OS === 'ios';
  const selectedOption = options.find((option) => option.value === value) ?? options[0];
  const valueText = labelInside && value === options[0]?.value ? label : selectedOption?.label ?? label;

  const close = useCallback(() => setOpen(false), []);

  const openSelect = useCallback(() => {
    if (useSheet) {
      setOpen(true);
      return;
    }

    const node = triggerRef.current;
    if (!node?.measureInWindow) {
      setAnchor(null);
      setOpen(true);
      return;
    }

    node.measureInWindow((x: number, y: number, measuredWidth: number, measuredHeight: number) => {
      setAnchor({ x, y, width: measuredWidth, height: measuredHeight });
      setOpen(true);
    });
  }, [useSheet]);

  const menuHeight = Math.min(options.length * 44 + spacing.xs * 2, width < 840 ? 228 : 264);
  const viewportMenuWidth = Math.max(0, width - spacing.md * 2);
  const minimumMenuWidth = Math.min(width < 840 ? 180 : 220, viewportMenuWidth);
  const menuWidth = Math.min(Math.max(anchor?.width ?? minimumMenuWidth, minimumMenuWidth), viewportMenuWidth);
  const desktopLeft = anchor
    ? Math.max(spacing.md, Math.min(anchor.x, width - menuWidth - spacing.md))
    : spacing.md;
  const preferredTop = anchor ? anchor.y + anchor.height + 6 : spacing.md;
  const desktopTop = preferredTop + menuHeight <= height - spacing.md
    ? preferredTop
    : Math.max(spacing.md, (anchor?.y ?? spacing.md) - menuHeight - 6);

  const optionList = (
    <ScrollView
      style={[styles.agendaSelectOptions, { maxHeight: menuHeight }]}
      contentContainerStyle={styles.agendaSelectOptionsContent}
      showsVerticalScrollIndicator={false}
      nestedScrollEnabled
      keyboardShouldPersistTaps="handled"
    >
      {options.map((option) => {
        const selected = option.value === value;
        return (
          <Pressable
            key={option.value}
            onPress={() => {
              onValueChange(option.value);
              close();
            }}
            accessibilityRole="button"
            accessibilityState={{ selected }}
            style={({ pressed }) => [styles.agendaSelectOption, selected && styles.agendaSelectOptionSelected, pressed && styles.agendaSelectOptionPressed]}
          >
            <Text numberOfLines={1} style={[styles.agendaSelectOptionText, selected && styles.agendaSelectOptionTextSelected]}>{option.label}</Text>
            {selected ? <MaterialCommunityIcons name="check" size={18} color={colors.primary} /> : null}
          </Pressable>
        );
      })}
    </ScrollView>
  );

  return (
    <View style={[styles.agendaSelect, labelInside && styles.agendaSelectLabelInside, style]}>
      {!labelInside ? <Text style={styles.agendaSelectLabel}>{label}</Text> : null}
      <Pressable
        ref={triggerRef}
        onPress={openSelect}
        accessibilityRole="button"
        accessibilityLabel={`${label}: ${valueText}`}
        accessibilityState={{ expanded: open }}
        style={({ pressed }) => [styles.agendaSelectControl, open && styles.agendaSelectControlOpen, pressed && styles.pressed]}
      >
        <View style={styles.agendaSelectValue}>
          <View style={styles.agendaSelectIcon}>
            <MaterialCommunityIcons name={icon as any} size={16} color={colors.primary} />
          </View>
          <Text numberOfLines={1} style={styles.agendaSelectValueText}>{valueText}</Text>
        </View>
        <MaterialCommunityIcons name={open ? 'chevron-up' : 'chevron-down'} size={20} color={colors.primary} />
      </Pressable>

      <Modal transparent visible={open} animationType={useSheet ? 'slide' : 'fade'} onRequestClose={close}>
        <View style={[styles.agendaSelectOverlay, useSheet ? styles.agendaSelectOverlaySheet : styles.agendaSelectOverlayDesktop]}>
          <Pressable
            style={styles.agendaSelectBackdrop}
            onPress={close}
            accessibilityRole="button"
            accessibilityLabel="Cerrar selector"
          />

          {useSheet ? (
            <View style={styles.agendaSelectSheet}>
              <View style={styles.agendaSelectSheetHeader}>
                <Text style={styles.agendaSelectSheetTitle}>{label}</Text>
                <Pressable onPress={close} style={styles.agendaSelectClose} accessibilityRole="button" accessibilityLabel="Cerrar selector">
                  <MaterialCommunityIcons name="close" size={20} color={colors.inkSecondary} />
                </Pressable>
              </View>
              {optionList}
            </View>
          ) : (
            <View
              style={[
                styles.agendaSelectDesktopMenu,
                { left: desktopLeft, top: desktopTop, width: menuWidth, maxHeight: menuHeight },
              ]}
            >
              {optionList}
            </View>
          )}
        </View>
      </Modal>
    </View>
  );
}

function ReservationRow({ reservation, isLast }: { reservation: Reservation; isLast: boolean }) {
  const tableDisplay = reservation.mesas && reservation.mesas.length > 0
    ? reservation.mesas.map((m) => `M${m.id} (${m.capacidad}p)`).join(' + ')
    : 'Sin mesa asignada';
  const isCancelled = reservation.estado === 'cancelada';
  const isFinished = reservation.estado === 'finalizada';

  return (
    <Pressable
      onPress={() => router.push({ pathname: reservation.estado === 'pendiente' ? '/solicitud' : '/reserva', params: { id: String(reservation.id) } })}
      style={({ pressed }) => [styles.rowItem, isLast && styles.rowItemLast, isCancelled && styles.rowItemCancelled, isFinished && styles.rowItemFinished, !!reservation.observaciones && styles.rowItemObservations, pressed && styles.rowItemPressed]}
      accessibilityRole="button"
      accessibilityLabel={`Reserva de ${reservation.nombre}, ${reservation.personas} personas a las ${deviceReservationTime(reservation.inicio, reservation.fecha_local, reservation.hora_local)}`}
    >
      <View style={styles.rowTimeCol}>
        <Text style={[styles.rowTimeText, (isCancelled || isFinished) && styles.rowTextCancelled]}>{deviceReservationTime(reservation.inicio, reservation.fecha_local, reservation.hora_local)}</Text>
        <View style={[styles.rowTimePill, reservation.estado === 'confirmada' && styles.rowTimePillActive, isFinished && styles.rowTimePillNeutral, isCancelled && styles.rowTimePillDanger]} />
      </View>

      <View style={styles.rowDetailsCol}>
        <View style={styles.rowTopRow}>
          <Text style={[styles.rowGuestName, (isCancelled || isFinished) && styles.rowTextCancelled]} numberOfLines={1}>{reservation.nombre}</Text>
          <StatusBadge status={reservation.estado} />
        </View>

        {reservation.codigo_confirmacion ? (
          <View style={styles.rowCodeRow}>
            <MaterialCommunityIcons name="ticket-confirmation-outline" size={14} color={colors.primary} />
            <Text style={[styles.rowCodeText, (isCancelled || isFinished) && styles.rowTextCancelled]}>{reservation.codigo_confirmacion}</Text>
          </View>
        ) : null}

        <View style={styles.rowMetaRow}>
          <View style={styles.metaItem}>
            <MaterialCommunityIcons name="account-group-outline" size={14} color={colors.inkSecondary} />
            <Text style={[styles.metaText, (isCancelled || isFinished) && styles.rowTextCancelled]}>{reservation.personas} {reservation.personas === 1 ? 'persona' : 'personas'}</Text>
          </View>
          <Text style={styles.metaDot}>·</Text>
          <View style={styles.metaItem}>
            <MaterialCommunityIcons name="map-marker-outline" size={14} color={colors.inkSecondary} />
            <Text style={[styles.metaText, (isCancelled || isFinished) && styles.rowTextCancelled]}>{reservation.ubicacion?.nombre || 'Sala'}</Text>
          </View>
        </View>

        <View style={styles.metaItemFull}>
          <MaterialCommunityIcons name="silverware-fork-knife" size={14} color={colors.primary} />
          <Text style={[styles.metaTableText, (isCancelled || isFinished) && styles.rowTextCancelled]}>{tableDisplay}</Text>
        </View>

        <ObservationsNotice value={reservation.observaciones} compact />
        <View style={styles.rowPhoneRow}>
          <MaterialCommunityIcons name="phone-outline" size={13} color={colors.muted} />
          <Text style={[styles.rowPhoneText, (isCancelled || isFinished) && styles.rowTextCancelled]}>{formatPhone(reservation.telefono)}</Text>
        </View>
      </View>

      <View style={styles.rowChevron}><MaterialCommunityIcons name="chevron-right" size={22} color={colors.mutedLight} /></View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  pressed: { opacity: 0.75 },
  agendaPrimary: { padding: spacing.xs, borderWidth: 1, borderColor: colors.line, borderRadius: radius.lg, backgroundColor: colors.surface, marginBottom: spacing.sm, ...shadows.sm },
  weekSection: { marginBottom: spacing.xs, position: 'relative' },
  calendarRow: { position: 'absolute', top: -72.5, right: 0, zIndex: 10, alignItems: 'center', justifyContent: 'center' },
  weekBar: { flexDirection: 'row', alignItems: 'center', backgroundColor: colors.surface, borderRadius: radius.md, padding: 2, minHeight: 56, overflow: 'hidden' },
  weekNavArrow: { width: 40, height: 46, borderRadius: radius.sm, backgroundColor: colors.surfaceSubtle, alignItems: 'center', justifyContent: 'center', cursor: 'pointer' } as any,
  weekNavArrowCompact: { display: 'none' },
  daysRow: { flex: 1, flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: spacing.xs, gap: 4 },
  daysScrollWrapper: { flex: 1, overflow: 'hidden' },
  daysScroll: { flex: 1 },
  daysRowCompact: { flexDirection: 'row', flexGrow: 0, justifyContent: 'flex-start', alignItems: 'stretch', paddingHorizontal: spacing.xs, gap: 4 },
  dayTab: { flex: 1, minHeight: 46, borderRadius: radius.sm, backgroundColor: colors.surfaceSubtle, alignItems: 'center', justifyContent: 'center', paddingVertical: 4, cursor: 'pointer' } as any,
  dayTabCompact: { flexGrow: 0, flexShrink: 0, flexBasis: 54, width: 54, minHeight: 48 },
  dayTabToday: { borderWidth: 1.5, borderColor: colors.primaryBorder },
  dayTabSelected: { backgroundColor: colors.charcoal },
  dayShortText: { fontFamily: typography.fontFamily, fontSize: 10.5, fontWeight: '700', color: colors.muted, letterSpacing: 0.2 },
  dayNumberText: { fontFamily: typography.fontFamily, fontSize: 16, fontWeight: '800', color: colors.ink, fontVariant: ['tabular-nums'], marginTop: 1 },
  dayTextSelected: { color: colors.white },
  todayIndicatorDot: { width: 4, height: 4, borderRadius: 2, backgroundColor: colors.primary, marginTop: 2 },
  todayIndicatorDotSelected: { backgroundColor: colors.primary },
  dotPlaceholder: { width: 4, height: 4, marginTop: 2 },
  calendarTriggerWrapper: { position: 'relative', width: 60, height: 58, marginLeft: spacing.xs },
  calendarBtn: { width: 58, height: 58, borderRadius: radius.sm, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: colors.primaryBorder },
  calendarOverlayPressable: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 },
  hiddenNativeDateInput: { position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', opacity: 0, cursor: 'pointer', zIndex: 10, borderWidth: 0, padding: 0, margin: 0 },
  serviceFiltersRow: { flexDirection: 'column', alignItems: 'stretch', gap: spacing.sm, paddingTop: spacing.xs, borderTopWidth: 1, borderTopColor: colors.lineSubtle },
  shiftsContainer: { width: '100%', flexDirection: 'row', backgroundColor: colors.surfaceSubtle, borderRadius: radius.md, padding: 3, minHeight: 42 },
  shiftTab: { flex: 1, minHeight: 34, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', borderRadius: radius.sm, paddingHorizontal: spacing.sm },
  shiftTabActive: { backgroundColor: colors.primary, ...shadows.sm },
  shiftTabText: { fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '600', color: colors.inkSecondary },
  shiftTabTextActive: { color: colors.white, fontWeight: '700' },
  timeRangeSelect: { width: '100%', flexGrow: 0, flexBasis: 'auto' as any },
  secondaryFiltersPanel: { padding: spacing.sm, borderWidth: 1, borderColor: colors.line, borderRadius: radius.lg, backgroundColor: colors.surface, marginTop: spacing.xs, marginBottom: spacing.sm },
  searchContainer: { minHeight: 40, flexDirection: 'row', alignItems: 'center', backgroundColor: colors.surfaceSubtle, borderWidth: 1, borderColor: colors.lineSubtle, borderRadius: radius.md, paddingHorizontal: spacing.md, marginBottom: spacing.sm },
  searchIcon: { marginRight: spacing.sm },
  searchInput: { flex: 1, fontFamily: typography.fontFamily, fontSize: 14, color: colors.ink, minHeight: 40, outlineStyle: 'none' } as any,
  searchClearBtn: { padding: spacing.xs },
  agendaSelectRow: { flexDirection: 'row', alignItems: 'flex-start', justifyContent: 'flex-start', gap: spacing.sm },
  agendaSelect: { flexGrow: 1, flexBasis: 0, minWidth: 0, gap: 5 },
  agendaSelectLabelInside: { width: '100%' },
  secondaryAgendaSelect: { flexGrow: 1, flexBasis: 0, minWidth: 0 },
  secondaryAgendaSelectWide: { maxWidth: 230 },
  agendaSelectLabel: { fontFamily: typography.fontFamily, fontSize: 12, lineHeight: 16, fontWeight: '700', color: colors.inkSecondary },
  agendaSelectControl: { minHeight: 46, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', backgroundColor: colors.surfaceSubtle, borderWidth: 1, borderColor: colors.line, borderRadius: radius.sm, paddingLeft: spacing.xs, paddingRight: spacing.sm },
  agendaSelectControlOpen: { borderColor: colors.primary, backgroundColor: colors.primarySubtle },
  agendaSelectValue: { flex: 1, minWidth: 0, flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  agendaSelectIcon: { width: 20, height: 20, alignItems: 'center', justifyContent: 'center' },
  agendaSelectValueText: { flex: 1, fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '700', color: colors.ink },
  agendaSelectOverlay: { flex: 1 },
  agendaSelectOverlayDesktop: { backgroundColor: 'transparent' },
  agendaSelectOverlaySheet: { justifyContent: 'flex-end', padding: spacing.md, backgroundColor: 'rgba(23, 21, 19, 0.28)' },
  agendaSelectBackdrop: { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0 },
  agendaSelectDesktopMenu: { position: 'absolute', overflow: 'hidden', backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.primaryBorder, borderRadius: radius.sm, ...shadows.md },
  agendaSelectSheet: { width: '100%', maxHeight: '72%', overflow: 'hidden', backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.primaryBorder, borderRadius: radius.lg, ...shadows.md },
  agendaSelectSheetHeader: { minHeight: 56, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingLeft: spacing.lg, paddingRight: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.line },
  agendaSelectSheetTitle: { fontFamily: typography.fontFamily, fontSize: 16, fontWeight: '800', color: colors.ink },
  agendaSelectClose: { width: touchTarget, height: touchTarget, alignItems: 'center', justifyContent: 'center', borderRadius: radius.sm },
  agendaSelectOptions: { flexGrow: 0 },
  agendaSelectOptionsContent: { paddingVertical: spacing.xs },
  agendaSelectOption: { minHeight: 44, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.xs, paddingHorizontal: spacing.sm, backgroundColor: colors.surface, borderBottomWidth: 1, borderBottomColor: colors.lineSubtle },
  agendaSelectOptionSelected: { backgroundColor: colors.primarySubtle },
  agendaSelectOptionPressed: { backgroundColor: colors.surfaceHighlight },
  agendaSelectOptionText: { flex: 1, minWidth: 0, fontFamily: typography.fontFamily, fontSize: 13, color: colors.inkSecondary },
  agendaSelectOptionTextSelected: { fontWeight: '700', color: colors.ink },
  statsBar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: spacing.xs + 2, paddingHorizontal: spacing.xs, marginBottom: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.line },
  statsMetrics: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  statsNumber: { fontFamily: typography.fontFamily, fontSize: 14, fontWeight: '800', color: colors.ink, fontVariant: ['tabular-nums'] },
  statsLabel: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.muted },
  statsDot: { color: colors.primary, fontWeight: '900', marginHorizontal: 4 },
  reservationList: { backgroundColor: colors.surface, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.line, overflow: 'hidden', ...shadows.sm },
  rowItemObservations: { backgroundColor: '#FFFBEB', borderBottomColor: '#FCD34D' },
  rowItem: { flexDirection: 'row', alignItems: 'center', paddingVertical: spacing.md, paddingHorizontal: spacing.lg, borderBottomWidth: 1, borderBottomColor: colors.lineSubtle, backgroundColor: colors.surface, minHeight: 78, gap: spacing.sm, cursor: 'pointer' } as any,
  rowItemLast: { borderBottomWidth: 0 },
  rowItemCancelled: { backgroundColor: '#FAFAFA', opacity: 0.78 },
  rowItemFinished: { backgroundColor: colors.neutralBg },
  rowItemPressed: { backgroundColor: colors.surfaceHighlight },
  rowTimeCol: { width: 64, alignItems: 'flex-start', justifyContent: 'center', gap: 6 },
  rowTimeText: { fontFamily: typography.fontFamily, fontSize: 18, fontWeight: '800', color: colors.ink, fontVariant: ['tabular-nums'], },
  rowTimePill: { width: 28, height: 3.5, borderRadius: 2, backgroundColor: colors.line },
  rowTimePillActive: { backgroundColor: colors.primary },
  rowTimePillNeutral: { backgroundColor: colors.neutral },
  rowTimePillDanger: { backgroundColor: colors.danger },
  rowDetailsCol: { flex: 1, gap: 5, paddingLeft: spacing.xs },
  rowTopRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
  rowGuestName: { fontFamily: typography.fontFamily, fontSize: 17, fontWeight: '700', color: colors.ink, flex: 1 },
  rowMetaRow: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 },
  metaItem: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  metaItemFull: { flexDirection: 'row', alignItems: 'flex-start', gap: 4, flexWrap: 'wrap' },
  metaText: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.inkSecondary, fontWeight: '500' },
  metaTableText: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.primary, fontWeight: '600', flexShrink: 1, flexWrap: 'wrap' },
  metaDot: { color: colors.mutedLight, fontSize: 11 },
  rowPhoneRow: { flexDirection: 'row', alignItems: 'center', gap: 4, marginTop: 1 },
  rowPhoneText: { fontFamily: typography.fontFamily, fontSize: 12.5, color: colors.muted, fontVariant: ['tabular-nums'] },
  rowCodeRow: { flexDirection: 'row', alignItems: 'center', gap: 4, marginTop: 1 },
  rowCodeText: { fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '700', color: colors.primary },
  rowTextCancelled: { color: colors.muted },
  rowChevron: { paddingLeft: spacing.xs },
  fab: { minHeight: 50, backgroundColor: colors.primary, flexDirection: 'row', alignItems: 'center', paddingHorizontal: spacing.lg, borderRadius: radius.pill, gap: spacing.xs + 2, ...shadows.fab },
  fabInFlow: { width: '100%', justifyContent: 'center', marginBottom: spacing.md, minHeight: touchTarget },
  fabWide: { alignSelf: 'flex-end', justifyContent: 'center', marginTop: spacing.md, marginBottom: spacing.lg },
  fabPressed: { backgroundColor: colors.primaryActive, transform: [{ scale: 0.97 }] },
  fabDisabled: { backgroundColor: colors.mutedLight, opacity: 0.6, ...(Platform.OS === 'web' ? ({ cursor: 'not-allowed' } as any) : null) },
  newReservationBlockedText: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.inkSecondary, textAlign: 'center', marginBottom: spacing.md },
  fabText: { fontFamily: typography.fontFamily, color: colors.white, fontSize: 14, fontWeight: '700', letterSpacing: -0.2 },
});
