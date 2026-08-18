import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { Link, useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Platform, Pressable, StyleSheet, Switch, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { Field, PrimaryButton, ScreenState } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { localIsoDate } from '@/lib/dates';
import { validateReservation } from '@/lib/reservation-validation';
import { colors, radius, spacing, touchTarget } from '@/theme/tokens';
import type { Location, Reservation, ReservationInput, TableAvailability } from '@/types/api';

const initialInput = (date?: string): ReservationInput => ({
  fecha: date || localIsoDate(), hora: '14:00', personas: 2, nombre: '', telefono: '', ubicacion_id: '1',
  modo_asignacion: 'automatica', mesa_ids: [], notificar: false,
});

export default function ReservationScreen() {
  const params = useLocalSearchParams<{ id?: string; mode?: string; date?: string }>();
  const id = params.id ? Number(params.id) : undefined;
  const router = useRouter();
  const [reservation, setReservation] = useState<Reservation | null>(null);
  const [input, setInput] = useState<ReservationInput>(() => initialInput(params.date));
  const [locations, setLocations] = useState<Location[]>([]);
  const [tables, setTables] = useState<TableAvailability[]>([]);
  const [loading, setLoading] = useState(Boolean(id));
  const [saving, setSaving] = useState(false);
  const [availabilityLoading, setAvailabilityLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const [configured, detail] = await Promise.all([api.locations(), id ? api.reservation(id) : Promise.resolve(null)]);
      setLocations(configured);
      if (detail) {
        setReservation(detail);
        setInput({
          fecha: detail.fecha_local, hora: detail.hora_local, personas: detail.personas, nombre: detail.nombre,
          telefono: detail.telefono, ubicacion_id: detail.ubicacion.id, modo_asignacion: detail.modo_asignacion,
          mesa_ids: detail.mesas.map((table) => table.id), notificar: false,
        });
      }
    } catch (reason) { setError(messageOf(reason)); } finally { setLoading(false); }
  }, [id]);

  useEffect(() => { const timer = setTimeout(load, 0); return () => clearTimeout(timer); }, [load]);
  useEffect(() => {
    if (input.modo_asignacion !== 'manual' || !input.fecha || !input.hora || !input.ubicacion_id) return;
    let active = true;
    const timer = setTimeout(() => {
      setAvailabilityLoading(true);
      api.tableAvailability(input.fecha, input.hora, input.ubicacion_id, id)
        .then((result) => { if (active) setTables(result.mesas); })
        .catch((reason) => { if (active) setError(messageOf(reason)); })
        .finally(() => { if (active) setAvailabilityLoading(false); });
    }, 0);
    return () => { active = false; clearTimeout(timer); };
  }, [id, input.fecha, input.hora, input.modo_asignacion, input.ubicacion_id]);

  const capacity = useMemo(() => tables.filter((table) => input.mesa_ids.includes(table.id)).reduce((sum, table) => sum + table.capacidad, 0), [input.mesa_ids, tables]);
  const deficit = input.modo_asignacion === 'manual' ? capacity - input.personas : 0;
  const locked = reservation?.estado !== 'confirmada' && Boolean(reservation);

  async function persist(force = false) {
    setError(''); setSuccess('');
    const validation = validateReservation(input);
    if (validation) { setError(validation); return; }
    if (deficit < 0 && !force) {
      if (Platform.OS === 'web') {
        if (globalThis.confirm(`Faltan ${Math.abs(deficit)} plazas. ¿Guardar igualmente?`)) return persist(true);
        return;
      }
      Alert.alert('Capacidad insuficiente', `Faltan ${Math.abs(deficit)} plazas. La reserva puede guardarse igualmente.`, [
        { text: 'Revisar', style: 'cancel' }, { text: 'Guardar con déficit', onPress: () => persist(true) },
      ]);
      return;
    }
    setSaving(true);
    try {
      const saved = id ? await api.updateReservation(id, input) : await api.createReservation(input);
      setReservation(saved);
      setSuccess(saved.aviso_cliente?.solicitado && !saved.aviso_cliente.aceptado
        ? 'Reserva guardada. El aviso al cliente no pudo enviarse.'
        : 'Reserva guardada correctamente.');
      if (!id) router.replace({ pathname: '/reserva', params: { id: String(saved.id) } });
    } catch (reason) { setError(messageOf(reason)); } finally { setSaving(false); }
  }

  function cancel() {
    if (!id) return;
    const execute = async () => {
      setSaving(true);
      try { setReservation(await api.cancelReservation(id, input.notificar)); setSuccess('Reserva cancelada.'); }
      catch (reason) { setError(messageOf(reason)); } finally { setSaving(false); }
    };
    if (Platform.OS === 'web') { if (globalThis.confirm('¿Cancelar la reserva y liberar sus mesas?')) execute(); return; }
    Alert.alert('Cancelar reserva', 'La reserva dejará de ocupar sus mesas. Esta acción no la elimina del historial.', [
      { text: 'Volver', style: 'cancel' },
      { text: 'Cancelar reserva', style: 'destructive', onPress: execute },
    ]);
  }

  function finish() {
    if (!id) return;
    const execute = async () => {
      setSaving(true);
      try { setReservation(await api.finishReservation(id)); setSuccess('Reserva finalizada; mesas liberadas.'); }
      catch (reason) { setError(messageOf(reason)); } finally { setSaving(false); }
    };
    if (Platform.OS === 'web') { if (globalThis.confirm('¿Finalizar ahora y liberar las mesas?')) execute(); return; }
    Alert.alert('Finalizar ahora', 'Las mesas quedarán libres desde este momento.', [
      { text: 'Volver', style: 'cancel' },
      { text: 'Finalizar', onPress: execute },
    ]);
  }

  if (loading) return <AppShell title={id ? 'Reserva' : 'Nueva reserva'}><ScreenState loading title="Abriendo reserva" message="Consultando los datos y las mesas." /></AppShell>;
  if (error && id && !reservation) return <AppShell title="Reserva"><ScreenState title="No se puede abrir" message={error} actionLabel="Reintentar" onAction={load} /></AppShell>;

  return (
    <AppShell title={id ? reservation?.nombre || 'Reserva' : 'Nueva reserva'} subtitle={reservation ? `${reservation.fecha_local} · ${reservation.hora_local} · ${reservation.estado}` : 'Alta manual desde la aplicación'}>
      <Pressable onPress={() => router.navigate('/agenda')} style={styles.back} accessibilityRole="link"><MaterialCommunityIcons name="arrow-left" size={21} color={colors.ink} /><Text style={styles.backText}>Volver a agenda</Text></Pressable>
      {locked ? <View style={styles.notice}><Text style={styles.noticeTitle}>Reserva {reservation?.estado}</Text><Text style={styles.noticeText}>Se conserva como histórico y ya no admite cambios.</Text></View> : null}
      {error ? <Text accessibilityRole="alert" style={styles.error}>{error}</Text> : null}
      {success ? <Text accessibilityLiveRegion="polite" style={styles.success}>{success}</Text> : null}

      <View style={styles.formGrid}>
        <View style={styles.formColumn}>
          <Section title="Cliente">
            <Field label="Nombre" value={input.nombre} onChangeText={(nombre) => setInput({ ...input, nombre })} editable={!locked} />
            <Field label="Teléfono" value={input.telefono} onChangeText={(telefono) => setInput({ ...input, telefono })} keyboardType="phone-pad" editable={!locked} />
          </Section>
          <Section title="Servicio">
            <View style={styles.fieldRow}>
              <View style={styles.flex}><Field label="Fecha (AAAA-MM-DD)" value={input.fecha} onChangeText={(fecha) => setInput({ ...input, fecha })} editable={!locked} /></View>
              <View style={styles.flex}><Field label="Hora (HH:MM)" value={input.hora} onChangeText={(hora) => setInput({ ...input, hora })} editable={!locked} /></View>
            </View>
            <Field label="Comensales" value={String(input.personas)} onChangeText={(value) => setInput({ ...input, personas: Math.max(1, Number(value.replace(/\D/g, '')) || 1) })} keyboardType="number-pad" editable={!locked} />
            <Text style={styles.label}>Ubicación</Text>
            <View style={styles.options}>{locations.map((location) => <Choice key={location.id} label={location.nombre} active={input.ubicacion_id === location.id} disabled={locked} onPress={() => setInput({ ...input, ubicacion_id: location.id, mesa_ids: [] })} />)}</View>
          </Section>
        </View>

        <View style={styles.formColumn}>
          <Section title="Mesas">
            <View style={styles.options}>
              <Choice label="Automática" active={input.modo_asignacion === 'automatica'} disabled={locked} onPress={() => { setTables([]); setInput({ ...input, modo_asignacion: 'automatica', mesa_ids: [] }); }} />
              <Choice label="Manual" active={input.modo_asignacion === 'manual'} disabled={locked} onPress={() => setInput({ ...input, modo_asignacion: 'manual' })} />
            </View>
            {input.modo_asignacion === 'manual' ? (
              availabilityLoading ? <Text style={styles.muted}>Comprobando mesas…</Text> : (
                <>
                  <View style={styles.tableGrid}>{tables.map((table) => (
                    <TableChoice key={table.id} table={table} selected={input.mesa_ids.includes(table.id)} disabled={locked} onPress={() => setInput({ ...input, mesa_ids: toggle(input.mesa_ids, table.id) })} />
                  ))}</View>
                  <View style={[styles.capacity, deficit < 0 && styles.capacityWarning]}>
                    <Text style={styles.capacityStrong}>{capacity} plazas asignadas</Text>
                    <Text style={deficit < 0 ? styles.warningText : styles.muted}>{deficit >= 0 ? `${deficit} libres` : `Faltan ${Math.abs(deficit)}`}</Text>
                  </View>
                </>
              )
            ) : <Text style={styles.muted}>Alchify elegirá la combinación disponible con menor exceso de capacidad.</Text>}
          </Section>
          <Section title="Aviso al cliente">
            <View style={styles.switchRow}><View style={styles.flex}><Text style={styles.switchTitle}>Enviar confirmación</Text><Text style={styles.muted}>WhatsApp o SMS según la configuración del backend.</Text></View><Switch value={input.notificar} onValueChange={(notificar) => setInput({ ...input, notificar })} disabled={locked} trackColor={{ true: colors.copper }} /></View>
          </Section>
        </View>
      </View>

      {!locked ? <View style={styles.actions}><PrimaryButton label={saving ? 'Guardando…' : 'Guardar reserva'} onPress={() => persist()} disabled={saving} />{id ? <><PrimaryButton label="Finalizar ahora" onPress={finish} tone="quiet" disabled={saving} /><PrimaryButton label="Cancelar reserva" onPress={cancel} tone="danger" disabled={saving} /></> : null}</View> : null}
    </AppShell>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <View style={styles.section}><Text style={styles.sectionTitle}>{title}</Text>{children}</View>;
}
function Choice({ label, active, disabled, onPress }: { label: string; active: boolean; disabled?: boolean; onPress: () => void }) {
  return <Pressable disabled={disabled} onPress={onPress} accessibilityRole="radio" accessibilityState={{ checked: active, disabled: Boolean(disabled) }} aria-checked={active} style={[styles.choice, active && styles.choiceActive, disabled && styles.disabled]}><Text style={[styles.choiceText, active && styles.choiceTextActive]}>{label}</Text></Pressable>;
}
function TableChoice({ table, selected, disabled, onPress }: { table: TableAvailability; selected: boolean; disabled?: boolean; onPress: () => void }) {
  const unavailable = !table.disponible && !selected;
  return <Pressable disabled={disabled || unavailable} onPress={onPress} accessibilityRole="checkbox" accessibilityLabel={`Mesa ${table.id}, ${table.capacidad} plazas`} accessibilityState={{ checked: selected, disabled: Boolean(disabled || unavailable) }} aria-checked={selected} style={[styles.table, selected && styles.tableSelected, unavailable && styles.tableUnavailable]}>
    <Text style={[styles.tableName, selected && styles.choiceTextActive]}>Mesa {table.id}</Text><Text style={[styles.tableMeta, selected && styles.choiceTextActive]}>{table.capacidad} plazas</Text>
    {table.conflicto ? <Link href={{ pathname: '/reserva', params: { id: String(table.conflicto.reserva_id) } }}><Text style={styles.conflict}>Ocupada · abrir</Text></Link> : <Text style={[styles.available, selected && styles.choiceTextActive]}>Disponible</Text>}
  </Pressable>;
}
function toggle(values: number[], id: number) { return values.includes(id) ? values.filter((value) => value !== id) : [...values, id]; }
function messageOf(reason: unknown) { return reason instanceof ApiError ? reason.message : 'No se pudo completar la operación.'; }

const styles = StyleSheet.create({
  back: { minHeight: touchTarget, alignSelf: 'flex-start', flexDirection: 'row', alignItems: 'center', gap: spacing.sm, marginBottom: spacing.lg }, backText: { color: colors.ink, fontWeight: '800' },
  notice: { borderLeftWidth: 4, borderLeftColor: colors.muted, paddingLeft: spacing.md, gap: spacing.xs, marginBottom: spacing.lg }, noticeTitle: { color: colors.ink, fontWeight: '900', textTransform: 'capitalize' }, noticeText: { color: colors.muted },
  error: { backgroundColor: '#F0DAD7', color: colors.danger, padding: spacing.md, borderRadius: radius.md, marginBottom: spacing.lg }, success: { backgroundColor: '#DCEBDD', color: colors.success, padding: spacing.md, borderRadius: radius.md, marginBottom: spacing.lg },
  formGrid: { flexDirection: 'row', gap: spacing.xl, alignItems: 'flex-start', flexWrap: 'wrap' }, formColumn: { flexGrow: 1, flexShrink: 1, flexBasis: 290, minWidth: 0, gap: spacing.xl },
  section: { gap: spacing.md, borderTopWidth: 2, borderTopColor: colors.charcoal, paddingTop: spacing.md }, sectionTitle: { color: colors.ink, fontSize: 20, fontWeight: '900' },
  fieldRow: { flexDirection: 'row', gap: spacing.md, flexWrap: 'wrap' }, flex: { flexGrow: 1, flexShrink: 1, flexBasis: 140, minWidth: 120 }, label: { color: colors.ink, fontSize: 14, fontWeight: '700' },
  options: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm }, choice: { minHeight: touchTarget, justifyContent: 'center', paddingHorizontal: spacing.lg, borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, backgroundColor: colors.paper }, choiceActive: { backgroundColor: colors.charcoal, borderColor: colors.charcoal }, choiceText: { color: colors.ink, fontWeight: '800' }, choiceTextActive: { color: colors.ivory }, disabled: { opacity: 0.55 },
  tableGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm }, table: { width: 132, minHeight: 106, justifyContent: 'center', borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, padding: spacing.md, backgroundColor: colors.paper, gap: spacing.xs }, tableSelected: { backgroundColor: colors.charcoal, borderColor: colors.charcoal }, tableUnavailable: { opacity: 0.58, backgroundColor: colors.ivoryDeep }, tableName: { color: colors.ink, fontWeight: '900' }, tableMeta: { color: colors.muted, fontSize: 12 }, available: { color: colors.success, fontSize: 12, fontWeight: '700' }, conflict: { color: colors.danger, fontSize: 12, fontWeight: '800', textDecorationLine: 'underline' },
  capacity: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', borderTopWidth: 1, borderTopColor: colors.line, paddingTop: spacing.md }, capacityWarning: { borderTopColor: colors.warning }, capacityStrong: { color: colors.ink, fontWeight: '900' }, warningText: { color: colors.warning, fontWeight: '900' }, muted: { color: colors.muted, fontSize: 13, lineHeight: 19 },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.lg }, switchTitle: { color: colors.ink, fontWeight: '800', marginBottom: spacing.xs },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md, marginTop: spacing.xxl },
});
