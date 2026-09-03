import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Alert,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
  useWindowDimensions,
} from 'react-native';

import { AppShell } from '@/components/app-shell';
import { TableTile } from '@/components/table-tile';
import {
  CalloutBanner,
  Field,
  NumberStepper,
  PrimaryButton,
  ScreenState,
  SectionCard,
  SegmentedControl,
  StatusBadge,
} from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import {
  addDays,
  formatPhone,
  formatStartEnd,
  friendlyDate,
  isToday,
  isTomorrow,
  isReservationTimeInPast,
  localIsoDate,
} from '@/lib/dates';
import { isScheduleServiceTime, scheduleSlots } from '@/lib/restaurant-schedule';
import { useRestaurantSchedule } from '@/lib/use-restaurant-schedule';
import { validateReservation } from '@/lib/reservation-validation';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { Location, Reservation, ReservationInput, TableAvailability } from '@/types/api';

type ReservationRouteParams = {
  id?: string;
  mode?: string;
  date?: string;
  time?: string;
  location?: string;
  tables?: string;
  people?: string;
  from?: string;
};

const initialInput = (params: ReservationRouteParams): ReservationInput => {
  const tableIds = (params.tables || '')
    .split(',')
    .map(Number)
    .filter((value) => Number.isInteger(value) && value > 0);
  const people = Number(params.people);
  return {
    fecha: params.date || localIsoDate(),
    hora: params.time || '',
    personas: Number.isInteger(people) && people > 0 ? people : 2,
    nombre: '',
    telefono: '',
    ubicacion_id: params.location || '1',
    modo_asignacion: tableIds.length ? 'manual' : 'automatica',
    mesa_ids: tableIds,
    notificar: false,
  };
};

export default function ReservationScreen() {
  const { schedule } = useRestaurantSchedule();
  const params = useLocalSearchParams<ReservationRouteParams>();
  const id = params.id ? Number(params.id) : undefined;
  const router = useRouter();
  const { width } = useWindowDimensions();
  const isCompact = width < 840;
  const dateInputRef = useRef<any>(null);

  const [reservation, setReservation] = useState<Reservation | null>(null);
  const [isEditing, setIsEditing] = useState(Boolean(params.mode === 'edit' || !id));
  const [input, setInput] = useState<ReservationInput>(() => initialInput(params));
  const [customTime, setCustomTime] = useState(params.time || '');
  const [timeError, setTimeError] = useState('');
  const [locations, setLocations] = useState<Location[]>([]);
  const [tables, setTables] = useState<TableAvailability[]>([]);
  const [loading, setLoading] = useState(Boolean(id));
  const [saving, setSaving] = useState(false);
  const [availabilityLoading, setAvailabilityLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Load reservation & locations
  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [configured, detail] = await Promise.all([
        api.locations(),
        id ? api.reservation(id) : Promise.resolve(null),
      ]);
      setLocations(configured);
      if (detail) {
        setReservation(detail);
        setInput({
          fecha: detail.fecha_local,
          hora: detail.hora_local,
          personas: detail.personas,
          nombre: detail.nombre,
          telefono: detail.telefono,
          ubicacion_id: detail.ubicacion.id,
          modo_asignacion: detail.modo_asignacion,
          mesa_ids: detail.mesas.map((table) => table.id),
          // Al guardar una modificación, se reenvía el comprobante actualizado
          // mediante la misma plantilla de WhatsApp que la reserva inicial.
          notificar: true,
        });
        setCustomTime(detail.hora_local);
        setTimeError('');
        if (!params.mode && detail.estado !== 'confirmada') {
          setIsEditing(false);
        }
      }
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudo cargar la reserva.');
    } finally {
      setLoading(false);
    }
  }, [id, params.mode]);

  useEffect(() => {
    const timer = setTimeout(() => load(), 0);
    return () => clearTimeout(timer);
  }, [load]);

  // Load availability when manual assignment is active
  useEffect(() => {
    if (input.modo_asignacion !== 'manual' || !input.fecha || !input.hora || !input.ubicacion_id) return;
    let active = true;
    const timer = setTimeout(() => {
      setAvailabilityLoading(true);
      api
        .tableAvailability(input.fecha, input.hora, input.ubicacion_id, id)
        .then((result) => {
          if (!active) return;
          setTables(result.mesas);
          // Si al cambiar de hora alguna mesa previamente seleccionada ya no
          // está disponible, se descarta para que el plano refleje el estado
          // real de ocupación en el nuevo horario.
          const availableIds = new Set(result.mesas.filter((mesa) => mesa.disponible).map((mesa) => mesa.id));
          setInput((current) => {
            const prunedIds = current.mesa_ids.filter((mesaId) => availableIds.has(mesaId));
            if (prunedIds.length === current.mesa_ids.length) return current;
            return { ...current, mesa_ids: prunedIds };
          });
        })
        .catch((reason) => {
          if (active) setError(reason instanceof ApiError ? reason.message : 'Error al consultar mesas.');
        })
        .finally(() => {
          if (active) setAvailabilityLoading(false);
        });
    }, 200);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id, input.fecha, input.hora, input.modo_asignacion, input.ubicacion_id]);

  // Al cambiar de fecha, una hora ya elegida puede quedar en el pasado.
  useEffect(() => {
    if (!input.hora || !isReservationTimeInPast(input.fecha, input.hora)) return;
    const timer = setTimeout(() => {
      setInput((current) => ({ ...current, hora: '' }));
      setCustomTime('');
      setTimeError('');
    }, 0);
    return () => clearTimeout(timer);
  }, [input.fecha, input.hora]);

  const assignedCapacity = useMemo(    () =>
      tables
        .filter((table) => input.mesa_ids.includes(table.id))
        .reduce((sum, table) => sum + table.capacidad, 0),
    [input.mesa_ids, tables]
  );
  const capacityDeficit = input.modo_asignacion === 'manual' ? assignedCapacity - input.personas : 0;

  function selectTime(hora: string) {
    setInput((current) => ({ ...current, hora }));
    setCustomTime(hora);
    setTimeError('');
  }

  function handleCustomTimeChange(value: string) {
    setCustomTime(value);
    if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(value)) {
      setTimeError('Escribe la hora con formato HH:MM.');
      return;
    }
    if (!isScheduleServiceTime(schedule, input.fecha, value)) {
      setTimeError('La hora debe estar dentro del horario del restaurante.');
      return;
    }
    if (isReservationTimeInPast(input.fecha, value)) {
      setTimeError('Esa hora ya ha pasado, elige una posterior.');
      return;
    }
    setInput((current) => ({ ...current, hora: value }));
    setTimeError('');
  }

  // Persist / Save reservation
  async function persist(force = false) {
    setError('');
    setSuccess('');
    if (timeError || customTime !== input.hora) {
      setError('Elige una hora dentro del horario de comida o cena.');
      return;
    }
    const validation = validateReservation(input, schedule);
    if (validation) {
      setError(validation);
      return;
    }

    if (capacityDeficit < 0 && !force) {
      if (Platform.OS === 'web') {
        if (globalThis.confirm(`Faltan ${Math.abs(capacityDeficit)} plazas según las mesas elegidas. ¿Guardar igualmente?`)) {
          return persist(true);
        }
        return;
      }
      Alert.alert(
        'Capacidad inferior',
        `Faltan ${Math.abs(capacityDeficit)} plazas. Puedes guardar la asignación igualmente.`,
        [
          { text: 'Revisar', style: 'cancel' },
          { text: 'Guardar con déficit', onPress: () => persist(true) },
        ]
      );
      return;
    }

    setSaving(true);
    try {
      const saved = id ? await api.updateReservation(id, input) : await api.createReservation(input);
      setReservation(saved);
      // Sincroniza el input con lo que realmente quedó asignado en el
      // backend (p.ej. tras asignación automática), para que si se vuelve
      // a editar se refleje en el plano de asignación manual.
      setInput((current) => ({
        ...current,
        modo_asignacion: saved.modo_asignacion,
        mesa_ids: saved.mesas.map((mesa) => mesa.id),
      }));
      setSuccess(
        saved.aviso_cliente?.solicitado && !saved.aviso_cliente.aceptado
          ? 'Reserva guardada. El aviso al cliente no pudo entregarse.'
          : 'Reserva guardada correctamente.'
      );
      setIsEditing(false);
      if (!id) {
        router.replace({ pathname: '/reserva', params: { id: String(saved.id) } });
      }
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudo guardar la reserva.');
    } finally {
      setSaving(false);
    }
  }

  // Cancel reservation
  function handleCancel() {
    if (!id) return;
    const execute = async () => {
      setSaving(true);
      try {
        const updated = await api.cancelReservation(id, true);
        setReservation(updated);
        const channel = updated.aviso_cliente?.canal === 'sms' ? 'SMS' : 'WhatsApp';
        setSuccess(
          updated.aviso_cliente?.aceptado
            ? `Reserva cancelada correctamente. Confirmación enviada por ${channel}.`
            : 'Reserva cancelada correctamente. No se pudo enviar la confirmación al cliente.'
        );
        setIsEditing(false);
      } catch (reason) {
        setError(reason instanceof ApiError ? reason.message : 'No se pudo cancelar la reserva.');
      } finally {
        setSaving(false);
      }
    };

    if (Platform.OS === 'web') {
      if (globalThis.confirm('¿Cancelar la reserva y liberar sus mesas?')) execute();
      return;
    }
    Alert.alert('Cancelar reserva', 'La reserva dejará de ocupar mesas y pasará al historial.', [
      { text: 'Volver', style: 'cancel' },
      { text: 'Cancelar reserva', style: 'destructive', onPress: execute },
    ]);
  }

  // Finish reservation (liberar mesas)
  function handleFinish() {
    if (!id) return;
    const execute = async () => {
      setSaving(true);
      try {
        const updated = await api.finishReservation(id);
        setReservation(updated);
        setSuccess('Reserva finalizada y mesas liberadas.');
        setIsEditing(false);
      } catch (reason) {
        setError(reason instanceof ApiError ? reason.message : 'No se pudo finalizar la reserva.');
      } finally {
        setSaving(false);
      }
    };

    if (Platform.OS === 'web') {
      if (globalThis.confirm('¿Finalizar servicio ahora y liberar las mesas?')) execute();
      return;
    }
    Alert.alert('Finalizar reserva', 'Las mesas quedarán libres inmediatamente.', [
      { text: 'Volver', style: 'cancel' },
      { text: 'Finalizar', onPress: execute },
    ]);
  }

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

  if (loading) {
    return (
      <AppShell title={id ? 'Reserva' : 'Nueva reserva'} backAction={() => router.navigate('/agenda')}>
        <ScreenState
          loading
          title="Abriendo reserva"
          message="Consultando los detalles y la disponibilidad de mesas..."
        />
      </AppShell>
    );
  }

  if (error && id && !reservation) {
    return (
      <AppShell title="Reserva" backAction={() => router.navigate('/agenda')}>
        <ScreenState
          title="No se puede abrir la reserva"
          message={error}
          actionLabel="Reintentar"
          onAction={load}
          icon="alert-circle-outline"
        />
      </AppShell>
    );
  }

  // -------------------------------------------------------------
  // VIEW 1: READ-ONLY DETAIL CARD (FICHA DE RESERVA)
  // -------------------------------------------------------------
  if (reservation && !isEditing) {
    const tableText =
      reservation.mesas && reservation.mesas.length > 0
        ? reservation.mesas.map((m) => `Mesa ${m.id} (${m.capacidad}p)`).join(' + ')
        : 'Sin mesa asignada';

    const timeRangeDisplay = formatStartEnd(
      reservation.inicio,
      reservation.fin,
      reservation.hora_local,
      schedule?.timezone,
    );

    return (
      <AppShell
        title={reservation.nombre}
        subtitle={`${friendlyDate(reservation.fecha_local)} · ${timeRangeDisplay}`}
        backAction={() => router.navigate('/agenda')}
        headerRight={<StatusBadge status={reservation.estado} />}
      >
        {/* Status Callout for Cancelled/Finished */}
        {reservation.estado === 'cancelada' ? (
          <CalloutBanner
            tone="danger"
            title="Reserva cancelada"
            message="Esta reserva está en el historial y sus mesas han sido liberadas."
            icon="close-circle-outline"
          />
        ) : reservation.estado === 'finalizada' ? (
          <CalloutBanner
            tone="info"
            title="Reserva finalizada"
            message="El servicio de esta reserva ha concluido."
            icon="clock-check-outline"
          />
        ) : null}

        {error ? <CalloutBanner tone="danger" title={error} /> : null}
        {success ? <CalloutBanner tone="success" title={success} /> : null}

        {/* Ficha Card */}
        <SectionCard title="Datos de la reserva">
          <View style={styles.fichaGrid}>
            <View style={styles.fichaItem}>
              <View style={styles.fichaIconWrap}>
                <MaterialCommunityIcons name="calendar-month-outline" size={19} color={colors.primary} />
              </View>
              <View style={styles.fichaTextWrap}>
                <Text style={styles.fichaLabel}>Fecha</Text>
                <Text style={styles.fichaValue}>{friendlyDate(reservation.fecha_local)}</Text>
              </View>
            </View>

            {/* Horario inicio y fin desde la API */}
            <View style={styles.fichaItem}>
              <View style={styles.fichaIconWrap}>
                <MaterialCommunityIcons name="clock-outline" size={20} color={colors.primary} />
              </View>
              <View style={styles.fichaTextWrap}>
                <Text style={styles.fichaLabel}>Horario de reserva</Text>
                <Text style={styles.fichaValue}>{timeRangeDisplay}</Text>
              </View>
            </View>

            {/* Código privado visible para el equipo dentro de la aplicación */}
            <View style={styles.fichaItem}>
              <View style={styles.fichaIconWrap}>
                <MaterialCommunityIcons name="ticket-confirmation-outline" size={20} color={colors.primary} />
              </View>
              <View style={styles.fichaTextWrap}>
                <Text style={styles.fichaLabel}>Código de reserva</Text>
                <Text style={styles.fichaCode}>{reservation.codigo_confirmacion}</Text>
              </View>
            </View>

            {/* Personas */}
            <View style={styles.fichaItem}>
              <View style={styles.fichaIconWrap}>
                <MaterialCommunityIcons name="account-group-outline" size={20} color={colors.primary} />
              </View>
              <View style={styles.fichaTextWrap}>
                <Text style={styles.fichaLabel}>Comensales</Text>
                <Text style={styles.fichaValue}>
                  {reservation.personas} {reservation.personas === 1 ? 'persona' : 'personas'}
                </Text>
              </View>
            </View>

            {/* Zona */}
            <View style={styles.fichaItem}>
              <View style={styles.fichaIconWrap}>
                <MaterialCommunityIcons name="map-marker-outline" size={20} color={colors.primary} />
              </View>
              <View style={styles.fichaTextWrap}>
                <Text style={styles.fichaLabel}>Ubicación</Text>
                <Text style={styles.fichaValue}>{reservation.ubicacion?.nombre || 'Comedor'}</Text>
              </View>
            </View>

            {/* Mesas Reales */}
            <View style={styles.fichaItem}>
              <View style={styles.fichaIconWrap}>
                <MaterialCommunityIcons name="silverware-fork-knife" size={20} color={colors.primary} />
              </View>
              <View style={styles.fichaTextWrap}>
                <Text style={styles.fichaLabel}>Mesas asignadas</Text>
                <Text style={styles.fichaValue}>{tableText}</Text>
              </View>
            </View>

            {/* Teléfono de contacto */}
            <View style={styles.fichaItem}>
              <View style={styles.fichaIconWrap}>
                <MaterialCommunityIcons name="phone-outline" size={19} color={colors.primary} />
              </View>
              <View style={styles.fichaTextWrap}>
                <Text style={styles.fichaLabel}>Teléfono</Text>
                <Text style={styles.fichaPhone}>{formatPhone(reservation.telefono)}</Text>
              </View>
            </View>

            {reservation.observaciones ? (
              <View style={[styles.fichaItem, styles.fichaItemWide]}>
                <View style={styles.fichaIconWrap}>
                  <MaterialCommunityIcons name="text-box-outline" size={19} color={colors.primary} />
                </View>
                <View style={styles.fichaTextWrap}>
                  <Text style={styles.fichaLabel}>Observaciones</Text>
                  <Text style={styles.fichaValue}>{reservation.observaciones}</Text>
                </View>
              </View>
            ) : null}
          </View>
        </SectionCard>

        {/* Operational Actions for active bookings */}
        {reservation.estado === 'confirmada' ? (
          <View style={styles.actionsBar}>
            <PrimaryButton
              label="Editar"
              icon="pencil-outline"
              tone="quiet"
              onPress={() => setIsEditing(true)}
            />
            <PrimaryButton
              label="Finalizar ahora"
              icon="clock-check-outline"
              tone="secondary"
              onPress={handleFinish}
              disabled={saving}
            />
            <PrimaryButton
              label="Cancelar"
              icon="close"
              tone="danger"
              onPress={handleCancel}
              disabled={saving}
            />
          </View>
        ) : null}
      </AppShell>
    );
  }

  // -------------------------------------------------------------
  // VIEW 2: FAST CREATION & EDITING FORM
  // -------------------------------------------------------------
  return (
    <AppShell
      title={id ? 'Editar reserva' : 'Nueva reserva'}
      subtitle={id ? input.nombre || 'Actualiza los datos de la reserva' : 'Completa los datos de la reserva'}
      backAction={() => {
        if (id) {
          setIsEditing(false);
        } else {
          router.navigate((params.from === 'mesas' ? '/mesas' : '/agenda') as any);
        }
      }}
    >
      {error ? <CalloutBanner tone="danger" title={error} /> : null}
      {success ? <CalloutBanner tone="success" title={success} /> : null}

      <View style={styles.formLayout}>
        {/* Columna 1: Cliente & Comensales */}
        <View style={styles.formCol}>
          <SectionCard title="Cliente">
            <Field
              label="Nombre del cliente"
              value={input.nombre}
              onChangeText={(nombre) => setInput({ ...input, nombre })}
              autoCapitalize="words"
              autoComplete="name"
              icon="account-outline"
              onClear={() => setInput({ ...input, nombre: '' })}
            />

            <Field
              label="Teléfono de contacto"
              value={input.telefono}
              onChangeText={(telefono) => setInput({ ...input, telefono })}
              keyboardType="phone-pad"
              autoComplete="tel"
              icon="phone-outline"
              onClear={() => setInput({ ...input, telefono: '' })}
            />

            <NumberStepper
              label="Número de comensales"
              value={input.personas}
              onChange={(personas) => setInput({ ...input, personas })}
            />
          </SectionCard>

          <SectionCard title="Ubicación">
            <SegmentedControl
              options={locations.map((loc) => ({
                value: loc.id,
                label: loc.nombre,
                icon: (loc.nombre.toLowerCase().includes('terraza') ? 'umbrella-beach-outline' : 'table-chair') as any,
              }))}
              selected={input.ubicacion_id}
              onSelect={(ubicacion_id) => setInput({ ...input, ubicacion_id, mesa_ids: [] })}
            />
          </SectionCard>
        </View>

        {/* Columna 2: Fecha, Hora y Mesas */}
        <View style={styles.formCol}>
          <SectionCard title="Fecha y hora">
            {/* Labels */}
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <Text style={styles.fieldLabel}>Fecha de la reserva</Text>
              <Text style={styles.fieldLabel}>Hora de llegada</Text>
            </View>

            {/* Controls */}
            <View style={styles.dateTimeControls}>
              <View style={styles.quickDateRow}>
                <Pressable
                  onPress={() => setInput({ ...input, fecha: localIsoDate() })}
                  style={[styles.quickDateBtn, isToday(input.fecha) && styles.quickDateBtnActive]}
                  accessibilityRole="button"
                >
                  <Text style={[styles.quickDateBtnText, isToday(input.fecha) && styles.quickDateBtnTextActive]}>
                    Hoy
                  </Text>
                </Pressable>

                <Pressable
                  onPress={() => setInput({ ...input, fecha: addDays(localIsoDate(), 1) })}
                  style={[styles.quickDateBtn, isTomorrow(input.fecha) && styles.quickDateBtnActive]}
                  accessibilityRole="button"
                >
                  <Text style={[styles.quickDateBtnText, isTomorrow(input.fecha) && styles.quickDateBtnTextActive]}>
                    Mañana
                  </Text>
                </Pressable>

                <View style={styles.calendarTriggerWrapper}>
                  <View
                    style={[
                      styles.calendarTriggerBtn,
                      !isToday(input.fecha) && !isTomorrow(input.fecha) && styles.quickDateBtnActive,
                      { paddingHorizontal: !isToday(input.fecha) && !isTomorrow(input.fecha) ? spacing.md : spacing.sm }
                    ]}
                    pointerEvents="none"
                  >
                    <MaterialCommunityIcons
                      name="calendar-month-outline"
                      size={18}
                      color={!isToday(input.fecha) && !isTomorrow(input.fecha) ? colors.white : colors.inkSecondary}
                    />
                    {!isToday(input.fecha) && !isTomorrow(input.fecha) ? (
                      <Text
                        style={[
                          styles.quickDateBtnText,
                          styles.quickDateBtnTextActive,
                          { marginLeft: 6 }
                        ]}
                      >
                        {input.fecha}
                      </Text>
                    ) : null}
                  </View>

                  {Platform.OS === 'web' ? (
                    <input
                      ref={dateInputRef}
                      type="date"
                      value={input.fecha}
                      min={localIsoDate()}
                      onChange={(e) => {
                        if (e.target.value) setInput({ ...input, fecha: e.target.value });
                      }}
                      onClick={(e) => {
                        try {
                          (e.currentTarget as any).showPicker?.();
                        } catch { }
                      }}
                      tabIndex={0}
                      aria-label="Abrir calendario"
                      style={styles.hiddenNativeInput as any}
                    />
                  ) : (
                    <Pressable
                      onPress={handleOpenCalendar}
                      style={styles.calendarOverlayPressable}
                      accessibilityRole="button"
                      accessibilityLabel="Abrir calendario"
                    />
                  )}
                </View>
              </View>

              <View
                style={[
                  styles.customTimeField,
                  isCompact && styles.customTimeFieldCompact,
                  timeError && styles.customTimeFieldError,
                ]}
              >
                <MaterialCommunityIcons name="clock-edit-outline" size={18} color={timeError ? colors.danger : colors.primary} />
                {Platform.OS === 'web' ? (
                  <input
                    type="time"
                    value={customTime}
                    step="60"
                    onChange={(event) => handleCustomTimeChange(event.target.value)}
                    aria-label="Hora personalizada de llegada"
                    style={styles.customTimeInput as any}
                  />
                ) : (
                  <TextInput
                    value={customTime}
                    onChangeText={handleCustomTimeChange}
                    keyboardType="numbers-and-punctuation"
                    maxLength={5}
                    accessibilityLabel="Hora personalizada de llegada"
                    style={styles.customTimeInput}
                  />
                )}
              </View>
            </View>
            {timeError ? <Text style={styles.timeErrorText}>{timeError}</Text> : null}

            {[{ label: 'Horario disponible', range: '', slots: scheduleSlots(schedule, input.fecha) }].map((section) => (
              <View key={section.label} style={styles.timeSection}>
                <View style={styles.timeSectionHeader}>
                  <Text style={styles.timeSectionLabel}>{section.label}</Text>
                  <Text style={styles.timeSectionRange}>{section.range}</Text>
                </View>
                <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.timeSlotRow}>
                  {section.slots.map((slot) => {
                    const isSelected = input.hora === slot;
                    const isPast = isReservationTimeInPast(input.fecha, slot);
                    return (
                      <Pressable
                        key={slot}
                        onPress={() => selectTime(slot)}
                        disabled={isPast}
                        style={[
                          styles.timeSlotChip,
                          isSelected && styles.timeSlotChipActive,
                          isPast && styles.timeSlotChipDisabled,
                        ]}
                        accessibilityRole="button"
                        accessibilityState={{ selected: isSelected, disabled: isPast }}
                      >
                        <Text
                          style={[
                            styles.timeSlotText,
                            isSelected && styles.timeSlotTextActive,
                            isPast && styles.timeSlotTextDisabled,
                          ]}
                        >
                          {slot}
                        </Text>
                      </Pressable>
                    );
                  })}
                </ScrollView>
              </View>
            ))}
          </SectionCard>

          <SectionCard title="Asignación de mesas">
            <View style={styles.assignmentModes}>
              {/* Option 1: Automática (Recomendada) */}
              <Pressable
                onPress={() => {
                  setTables([]);
                  setInput({ ...input, modo_asignacion: 'automatica', mesa_ids: [] });
                }}
                style={[
                  styles.assignmentCard,
                  input.modo_asignacion === 'automatica' && styles.assignmentCardActive,
                ]}
                accessibilityRole="radio"
                accessibilityState={{ checked: input.modo_asignacion === 'automatica' }}
              >
                <View style={styles.assignmentHead}>
                  <MaterialCommunityIcons
                    name="magic-staff"
                    size={20}
                    color={input.modo_asignacion === 'automatica' ? colors.primary : colors.inkSecondary}
                  />
                  <Text style={styles.assignmentTitle}>Asignación automática</Text>
                  <View style={styles.recommendedBadge}>
                    <Text style={styles.recommendedBadgeText}>Recomendado</Text>
                  </View>
                </View>
                <Text style={styles.assignmentDesc}>
                  Alchify asignará las mesas disponibles.
                </Text>
              </Pressable>

              {/* Option 2: Manual */}
              <Pressable
                onPress={() => setInput({ ...input, modo_asignacion: 'manual' })}
                style={[
                  styles.assignmentCard,
                  input.modo_asignacion === 'manual' && styles.assignmentCardActive,
                ]}
                accessibilityRole="radio"
                accessibilityState={{ checked: input.modo_asignacion === 'manual' }}
              >
                <View style={styles.assignmentHead}>
                  <MaterialCommunityIcons
                    name="hand-pointing-right"
                    size={20}
                    color={input.modo_asignacion === 'manual' ? colors.primary : colors.inkSecondary}
                  />
                  <Text style={styles.assignmentTitle}>Elegir manualmente</Text>
                </View>
                <Text style={styles.assignmentDesc}>
                  Selecciona las mesas de esta reserva.
                </Text>
              </Pressable>

              {input.modo_asignacion === 'manual' ? (
                <View style={styles.manualTableGrid} accessibilityRole="list" accessibilityLabel="Mesas disponibles">
                  {availabilityLoading ? (
                    <Text style={styles.availabilityLoadingText}>Comprobando disponibilidad de mesas…</Text>
                  ) : tables.length === 0 ? (
                    <Text style={styles.availabilityLoadingText}>No hay mesas configuradas en esta zona.</Text>
                  ) : (
                    <>
                      <View style={styles.tablesWrap}>
                        {tables.map((table) => {
                          const isSelected = input.mesa_ids.includes(table.id);
                          const isUnavailable = !table.disponible && !isSelected;

                          return (
                            <TableTile
                              key={table.id}
                              id={table.id}
                              capacity={table.capacidad}
                              status={isSelected ? 'selected' : isUnavailable ? 'occupied' : 'free'}
                              detail={table.conflicto
                                ? formatStartEnd(table.conflicto.inicio, table.conflicto.fin, undefined, schedule?.timezone)
                                : undefined}
                              disabled={isUnavailable}
                              compact
                              onPress={() =>
                                setInput({
                                  ...input,
                                  mesa_ids: isSelected
                                    ? input.mesa_ids.filter((id) => id !== table.id)
                                    : [...input.mesa_ids, table.id],
                                })
                              }
                            />
                          );
                        })}
                      </View>

                      {/* Capacity balance */}
                      <View style={[styles.capacityBar, capacityDeficit < 0 && styles.capacityBarWarning]}>
                        <Text style={styles.capacityBarText}>
                          {assignedCapacity} plazas para {input.personas} comensales
                        </Text>
                        <Text
                          style={[
                            styles.capacityBarSub,
                            capacityDeficit < 0 ? styles.capacityDeficitText : styles.capacityOkText,
                          ]}
                        >
                          {capacityDeficit >= 0
                            ? `${capacityDeficit} plazas libres`
                            : `Faltan ${Math.abs(capacityDeficit)} plazas`}
                        </Text>
                      </View>
                    </>
                  )}
                </View>
              ) : null}
            </View>
          </SectionCard>

          {/* Notificación al cliente */}
          <SectionCard>
            <View style={styles.switchRow}>
              <View style={{ flex: 1, paddingRight: spacing.md }}>
                <Text style={styles.switchTitle}>Enviar confirmación al cliente</Text>
                <Text style={styles.switchSubtitle}>
                  Envía al cliente los datos de la reserva.
                </Text>
              </View>
              <Switch
                value={input.notificar}
                onValueChange={(notificar) => setInput({ ...input, notificar })}
                trackColor={{ false: colors.lineStrong, true: colors.primary }}
                thumbColor={colors.white}
              />
            </View>
          </SectionCard>
        </View>
      </View>

      <View style={styles.footerActionWrap}>
        {id ? (
          <PrimaryButton
            label="Descartar"
            tone="quiet"
            size="md"
            onPress={() => setIsEditing(false)}
            disabled={saving}
            style={styles.discardBtn}
          />
        ) : null}
        <PrimaryButton
          label={saving ? 'Guardando…' : id ? 'Guardar cambios' : 'Guardar reserva'}
          icon="check"
          size="md"
          onPress={() => persist()}
          disabled={saving || !input.nombre.trim() || !input.telefono.trim()}
          loading={saving}
          style={styles.saveMainBtn}
        />
      </View>
    </AppShell>
  );
}

// ==========================================
// STYLES
// ==========================================

const styles = StyleSheet.create({
  pressed: {
    opacity: 0.75,
  },
  fieldLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.inkSecondary,
    marginBottom: 4,
  },

  // 1. Ficha Read-Only View
  fichaGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
  },
  fichaItem: {
    flexGrow: 1,
    flexShrink: 1,
    flexBasis: 260,
    minWidth: 240,
    minHeight: 74,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    padding: spacing.sm + 2,
    borderWidth: 1,
    borderColor: colors.lineSubtle,
    borderRadius: radius.md,
    backgroundColor: colors.surfaceSubtle,
  },
  fichaItemWide: {
    flexBasis: '100%',
  },
  fichaIconWrap: {
    width: 36,
    height: 36,
    borderRadius: radius.sm,
    backgroundColor: colors.primarySubtle,
    alignItems: 'center',
    justifyContent: 'center',
    flexShrink: 0,
  },
  fichaTextWrap: {
    flex: 1,
    minWidth: 0,
  },
  fichaLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
    fontWeight: '500',
  },
  fichaValue: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '700',
    color: colors.ink,
    flexWrap: 'wrap',
  },
  fichaCode: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '800',
    color: colors.primary,
  },
  fichaPhone: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '800',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  actionsBar: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    gap: spacing.sm,
    marginTop: spacing.sm,
    flexWrap: 'wrap',
  },

  // 2. Fast Editing Form
  formLayout: {
    flexDirection: 'row',
    gap: spacing.md,
    flexWrap: 'wrap',
    marginBottom: spacing.md,
  },
  formCol: {
    flexGrow: 1,
    flexShrink: 1,
    flexBasis: 380,
    minWidth: 300,
    gap: spacing.sm,
  },

  // Quick Date Presets
  quickDateRow: {
    flexDirection: 'row',
    gap: spacing.xs + 2,
    alignItems: 'center',
    flexWrap: 'wrap',
  },
  quickDateBtn: {
    minHeight: 40,
    paddingHorizontal: spacing.lg,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSubtle,
    borderWidth: 1,
    borderColor: colors.line,
    alignItems: 'center',
    justifyContent: 'center',
  },
  quickDateBtnActive: {
    backgroundColor: colors.charcoal,
    borderColor: colors.charcoal,
  },
  quickDateBtnText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.inkSecondary,
  },
  quickDateBtnTextActive: {
    color: colors.white,
    fontWeight: '700',
  },
  calendarTriggerWrapper: {
    position: 'relative',
  },
  calendarTriggerBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: 40,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSubtle,
    borderWidth: 1,
    borderColor: colors.line,
  },
  calendarOverlayPressable: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
  },
  hiddenNativeInput: {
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

  // Time Slots
  timeSlotRow: {
    flexDirection: 'row',
    gap: spacing.xs + 2,
    paddingVertical: 2,
  },
  timeFieldHeader: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
    gap: spacing.md,
  },
  customTimeField: {
    minHeight: 40,
    minWidth: 118,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    paddingHorizontal: spacing.sm,
    borderWidth: 1,
    borderColor: colors.primaryBorder,
    borderRadius: radius.sm,
    backgroundColor: colors.primarySubtle,
  },
  customTimeFieldCompact: {
    minWidth: 132,
    width: 132,
  },
  customTimeFieldError: {
    borderColor: colors.danger,
    backgroundColor: colors.dangerBg,
  },
  dateTimeControls: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    marginTop: spacing.xs,
  },
  customTimeInput: {
    minHeight: 36,
    flex: 1,
    padding: 0,
    borderWidth: 0,
    outlineStyle: 'none',
    fontFamily: typography.fontFamily,
    fontSize: 16,
    fontWeight: '800',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  } as any,
  timeHelperText: {
    display: 'none',
  },
  timeErrorText: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.danger,
    fontWeight: '600',
    marginTop: spacing.xs,
  },
  timeSection: {
    gap: spacing.xs,
    marginTop: spacing.sm,
  },
  timeSectionHeader: {
    flexDirection: 'row',
    alignItems: 'baseline',
    justifyContent: 'space-between',
    gap: spacing.sm,
  },
  timeSectionLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '800',
    color: colors.ink,
  },
  timeSectionRange: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
    fontVariant: ['tabular-nums'],
  },
  timeSlotChip: {
    minHeight: 38,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSubtle,
    borderWidth: 1,
    borderColor: colors.line,
    alignItems: 'center',
    justifyContent: 'center',
  },
  timeSlotChipActive: {
    backgroundColor: colors.primary,
    borderColor: colors.primary,
  },
  timeSlotChipDisabled: {
    backgroundColor: colors.surfaceSubtle,
    borderColor: colors.line,
    opacity: 0.45,
    ...(Platform.OS === 'web' ? ({ cursor: 'not-allowed' } as any) : null),
  },
  timeSlotText: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '700',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  timeSlotTextActive: {
    color: colors.white,
  },
  timeSlotTextDisabled: {
    color: colors.muted,
    textDecorationLine: 'line-through',
  },

  // Assignment Modes
  assignmentModes: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.xs,
  },
  assignmentCard: {
    flexGrow: 1,
    flexShrink: 1,
    flexBasis: 240,
    minWidth: 220,
    backgroundColor: colors.surfaceSubtle,
    borderWidth: 1.5,
    borderColor: colors.line,
    borderRadius: radius.md,
    padding: spacing.sm + 2,
    gap: 3,
  },
  assignmentCardActive: {
    borderColor: colors.primary,
    backgroundColor: colors.surface,
  },
  assignmentHead: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs + 2,
  },
  assignmentTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '700',
    color: colors.ink,
    flex: 1,
  },
  recommendedBadge: {
    backgroundColor: colors.primarySubtle,
    paddingHorizontal: spacing.xs + 4,
    paddingVertical: 2,
    borderRadius: radius.pill,
  },
  recommendedBadgeText: {
    fontFamily: typography.fontFamily,
    fontSize: 10,
    fontWeight: '800',
    color: colors.primary,
  },
  assignmentDesc: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
    lineHeight: 16,
  },

  // Manual Tables
  manualTableGrid: {
    marginTop: spacing.sm,
    paddingTop: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    gap: spacing.sm,
  },
  availabilityLoadingText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.muted,
    fontStyle: 'italic',
  },
  tablesWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
  },
  tableItem: {
    width: 100,
    minHeight: 84,
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.line,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  },
  tableItemSelected: {
    backgroundColor: colors.charcoal,
    borderColor: colors.charcoal,
  },
  tableItemUnavailable: {
    backgroundColor: colors.surfaceSubtle,
    opacity: 0.5,
  },
  tableName: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '700',
    color: colors.ink,
  },
  tableNameSelected: {
    color: colors.white,
  },
  tableCapacity: {
    fontFamily: typography.fontFamily,
    fontSize: 11,
    color: colors.muted,
  },
  tableStatus: {
    fontFamily: typography.fontFamily,
    fontSize: 10,
    fontWeight: '700',
    marginTop: 2,
  },
  tableStatusSelected: {
    color: colors.primarySubtle,
  },
  tableStatusAvailable: {
    color: colors.success,
  },
  tableStatusUnavailable: {
    color: colors.danger,
  },
  capacityBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: spacing.xs,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    marginTop: spacing.xs,
  },
  capacityBarWarning: {
    borderTopColor: colors.warning,
  },
  capacityBarText: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '700',
    color: colors.ink,
  },
  capacityBarSub: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '700',
  },
  capacityOkText: {
    color: colors.success,
  },
  capacityDeficitText: {
    color: colors.warning,
  },

  // Switch Row
  switchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  switchTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '700',
    color: colors.ink,
  },
  switchSubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
    marginTop: 2,
    lineHeight: 16,
  },

  // Footer Action
  footerActionWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: spacing.sm,
    flexWrap: 'wrap',
    marginTop: spacing.sm,
  },
  discardBtn: {
    minWidth: 132,
  },
  saveMainBtn: {
    minWidth: 190,
  },
});
