import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { ObservationsNotice } from '@/components/observations-notice';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback, useMemo, useState } from 'react';
import { Alert, Platform, StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, Field, NumberStepper, PrimaryButton, ScreenState, SectionCard, SegmentedControl, StatusBadge } from '@/components/ui';
import { useRestaurantSchedule } from '@/lib/use-restaurant-schedule';
import { ApiError, api } from '@/lib/api';
import { formatPhone, friendlyDate, deviceDate, formatReservationTime } from '@/lib/dates';
import { colors, spacing, typography } from '@/theme/tokens';
import type { Reservation, RequestUpdate } from '@/types/api';

type Draft = {
  fecha: string;
  hora: string;
  personas: number;
  nombre: string;
  telefono: string;
  ubicacion_id: string;
  observaciones: string;
};

function draftFrom(item: Reservation): Draft {
  return {
    fecha: item.fecha_local,
    hora: item.hora_local,
    personas: item.personas,
    nombre: item.nombre,
    telefono: item.telefono,
    ubicacion_id: item.ubicacion.id,
    observaciones: item.observaciones || '',
  };
}

export default function RequestDetailScreen() {
  const { schedule } = useRestaurantSchedule();
  const params = useLocalSearchParams<{ id?: string }>();
  const id = Number(params.id);
  const router = useRouter();
  const [request, setRequest] = useState<Reservation | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [locations, setLocations] = useState<{ id: string; nombre: string }[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [deciding, setDeciding] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [rejectReason, setRejectReason] = useState('');

  const load = useCallback(async () => {
    if (!Number.isFinite(id) || id <= 0) {
      setError('La solicitud indicada no es válida.');
      setLoading(false);
      return;
    }
    try {
      const [detail, configuredLocations] = await Promise.all([api.requestDetail(id), api.requestLocations()]);
      setRequest(detail);
      setDraft(draftFrom(detail));
      setLocations(configuredLocations.items);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudo abrir la solicitud.');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const dirty = useMemo(() => {
    if (!request || !draft) return false;
    return JSON.stringify(draft) !== JSON.stringify(draftFrom(request));
  }, [draft, request]);

  async function saveDraft(): Promise<Reservation | null> {
    if (!draft || !request) return null;
    if (!dirty) return request;
    setSaving(true);
    setError('');
    try {
      const payload: RequestUpdate = { ...draft, observaciones: draft.observaciones || null };
      const updated = await api.updateRequest(request.id, payload);
      setRequest(updated);
      setDraft(draftFrom(updated));
      setSuccess('Cambios guardados.');
      return updated;
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudieron guardar los cambios.');
      return null;
    } finally {
      setSaving(false);
    }
  }

  function messageResult(item: Reservation, accepted: boolean) {
    const channel = item.aviso_cliente?.canal;
    if (channel) return `Solicitud ${accepted ? 'aceptada' : 'rechazada'}. Aviso programado por ${channel === 'whatsapp' ? 'WhatsApp' : 'SMS'}.`;
    return `Solicitud ${accepted ? 'aceptada' : 'rechazada'}. La mensajería al cliente está desactivada.`;
  }

  async function accept() {
    setDeciding(true);
    setError('');
    setSuccess('');
    try {
      const current = await saveDraft();
      if (!current) return;
      const updated = await api.acceptRequest(current.id);
      setRequest(updated);
      setDraft(draftFrom(updated));
      setSuccess(messageResult(updated, true));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudo aceptar la solicitud.');
    } finally {
      setDeciding(false);
    }
  }

  async function reject() {
    setDeciding(true);
    setError('');
    setSuccess('');
    try {
      const current = await saveDraft();
      if (!current) return;
      const updated = await api.rejectRequest(current.id, rejectReason);
      setRequest(updated);
      setDraft(draftFrom(updated));
      setSuccess(messageResult(updated, false));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudo rechazar la solicitud.');
    } finally {
      setDeciding(false);
    }
  }

  function confirmAccept() {
    const message = 'Al aceptar se comprobará disponibilidad y se asignarán mesas. Si no hay capacidad, la solicitud seguirá pendiente.';
    if (Platform.OS === 'web') {
      if (globalThis.confirm(message)) accept();
      return;
    }
    Alert.alert('Aceptar solicitud', message, [
      { text: 'Volver', style: 'cancel' },
      { text: 'Aceptar', onPress: accept },
    ]);
  }

  function confirmReject() {
    if (Platform.OS === 'web') {
      if (globalThis.confirm('¿Rechazar esta solicitud? La decisión se comunicará solo si hay un canal configurado.')) reject();
      return;
    }
    Alert.alert('Rechazar solicitud', 'La decisión se comunicará solo si hay un canal configurado.', [
      { text: 'Volver', style: 'cancel' },
      { text: 'Rechazar', style: 'destructive', onPress: reject },
    ]);
  }

  if (loading) {
    return <AppShell title="Solicitud" backAction={() => router.replace('/solicitudes')}><ScreenState loading title="Abriendo solicitud" message="Recuperando los datos enviados por el cliente…" /></AppShell>;
  }
  if (!request || !draft) {
    return <AppShell title="Solicitud" backAction={() => router.replace('/solicitudes')}><ScreenState title="No se puede abrir" message={error || 'La solicitud no existe.'} actionLabel="Volver" onAction={() => router.replace('/solicitudes')} /></AppShell>;
  }

  const pending = request.estado === 'pendiente';

  return (
    <AppShell
      title={pending ? 'Revisar solicitud' : request.nombre}
      subtitle={`Recibida desde ${request.origen === 'voz' ? 'una llamada' : request.origen === 'whatsapp' ? 'WhatsApp' : 'el asistente'}`}
      backAction={() => router.replace('/solicitudes')}
      headerRight={<StatusBadge status={request.estado} />}
    >
      {error ? <CalloutBanner tone="danger" title={error} message="La solicitud no se ha modificado." /> : null}
      {success ? <CalloutBanner tone="success" title={success} icon="check-circle-outline" /> : null}

      <ObservationsNotice value={request.observaciones} />
      {pending ? (
        <>
          <CalloutBanner
            tone="warning"
            title="Pendiente de confirmación"
            message="Al aceptar se comprobará la disponibilidad y se asignarán mesas. Si no hay capacidad, la solicitud seguirá pendiente."
            icon="table-alert"
          />

          <SectionCard title="Datos solicitados" subtitle={`Hora del restaurante · ${schedule?.timezone || ""}`}>
            <View style={styles.formGrid}>
              <Field label="Nombre" value={draft.nombre} onChangeText={(nombre) => setDraft({ ...draft, nombre })} icon="account-outline" />
              <Field label="Teléfono" value={draft.telefono} onChangeText={(telefono) => setDraft({ ...draft, telefono })} keyboardType="phone-pad" icon="phone-outline" />
              <Field label="Fecha" value={draft.fecha} onChangeText={(fecha) => setDraft({ ...draft, fecha })} placeholder="AAAA-MM-DD" icon="calendar-outline" />
              <Field label="Hora" value={draft.hora} onChangeText={(hora) => setDraft({ ...draft, hora })} placeholder="HH:MM" icon="clock-outline" />
              <NumberStepper label="Comensales" value={draft.personas} onChange={(personas: number) => setDraft({ ...draft, personas })} min={1} max={100} valueSingular="persona" valuePlural="personas" />
            </View>

            <View style={styles.sectionGap}>
              <Text style={styles.fieldLabel}>Zona preferida</Text>
              <SegmentedControl
                selected={draft.ubicacion_id}
                onSelect={(ubicacion_id) => setDraft({ ...draft, ubicacion_id })}
                options={locations.map((location) => ({ value: location.id, label: location.nombre, icon: 'map-marker-outline' }))}
              />
            </View>

            <Field
              label="Observaciones"
              maxLength={1000}
              value={draft.observaciones}
              onChangeText={(observaciones) => setDraft({ ...draft, observaciones })}
              multiline
              numberOfLines={3}
              inputStyle={styles.notesInput}
              icon="text-box-outline"
              style={styles.sectionGap}
            />

            <View style={styles.saveRow}>
              <Text style={styles.unsaved}>{dirty ? 'Hay cambios sin guardar' : 'Datos guardados'}</Text>
              {dirty ? (
                <PrimaryButton
                  label="Guardar cambios"
                  icon="content-save-outline"
                  tone="quiet"
                  size="sm"
                  onPress={saveDraft}
                  disabled={deciding}
                  loading={saving}
                />
              ) : null}
            </View>
          </SectionCard>

          <SectionCard title="Decisión del restaurante" subtitle="La respuesta quedará registrada y no se podrá deshacer desde esta bandeja">
            <Field label="Motivo del rechazo (opcional)" value={rejectReason} onChangeText={setRejectReason} placeholder="Por ejemplo: aforo completo" icon="message-text-outline" />
            <View style={styles.actions}>
              <PrimaryButton label="Rechazar solicitud" icon="close-circle-outline" tone="danger" onPress={confirmReject} disabled={saving || deciding} />
              <PrimaryButton label="Aceptar solicitud" icon="check-circle-outline" onPress={confirmAccept} disabled={saving || deciding} loading={deciding} />
            </View>
          </SectionCard>
        </>
      ) : (
        <SectionCard title="Decisión registrada" subtitle={request.decidida_en ? new Date(request.decidida_en).toLocaleString('es-ES') : undefined}>
          <View style={styles.summary}>
            <Summary icon="calendar-outline" label="Fecha" value={friendlyDate(deviceDate(request.inicio) || request.fecha_local)} />
            <Summary icon="clock-outline" label="Hora" value={formatReservationTime(request.inicio) || request.hora_local} />
            <Summary icon="account-group-outline" label="Comensales" value={String(request.personas)} />
            <Summary icon="map-marker-outline" label="Zona solicitada" value={request.ubicacion.nombre} />
            <Summary icon="phone-outline" label="Teléfono" value={formatPhone(request.telefono)} />
            <Summary icon="text-box-outline" label="Observaciones" value={request.observaciones || 'Sin observaciones'} />
          </View>
          {request.estado === 'confirmada' ? <PrimaryButton label="Ver reserva y mesas" onPress={() => router.push({ pathname: '/reserva', params: { id: String(request.id) } })} /> : null}
          {request.motivo_decision ? <CalloutBanner tone="info" title="Motivo registrado" message={request.motivo_decision} /> : null}
        </SectionCard>
      )}
    </AppShell>
  );
}

function Summary({ icon, label, value }: { icon: keyof typeof MaterialCommunityIcons.glyphMap; label: string; value: string }) {
  return (
    <View style={styles.summaryItem}>
      <MaterialCommunityIcons name={icon} size={20} color={colors.primary} />
      <View style={styles.summaryCopy}><Text style={styles.summaryLabel}>{label}</Text><Text style={styles.summaryValue}>{value}</Text></View>
    </View>
  );
}

const styles = StyleSheet.create({
  formGrid: {
    flexDirection: Platform.OS === 'web' ? 'row' : 'column',
    flexWrap: Platform.OS === 'web' ? 'wrap' : 'nowrap',
    gap: spacing.lg,
  },
  sectionGap: { marginTop: spacing.lg },
  fieldLabel: { ...typography.label, color: colors.ink, marginBottom: spacing.sm },
  notesInput: { minHeight: 88, textAlignVertical: 'top' },
  saveRow: { marginTop: spacing.lg, paddingTop: spacing.lg, borderTopWidth: 1, borderTopColor: colors.line, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.md },
  unsaved: { ...typography.caption, color: colors.muted },
  actions: { marginTop: spacing.lg, flexDirection: 'row', justifyContent: 'flex-end', flexWrap: 'wrap', gap: spacing.md },
  summary: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xl, marginBottom: spacing.lg },
  summaryItem: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.sm, minWidth: 210, flexGrow: 1, flexBasis: 260 },
  summaryCopy: { flex: 1, gap: spacing.xs },
  summaryLabel: { ...typography.caption, color: colors.muted },
  summaryValue: { ...typography.bodyMedium, color: colors.ink },
});
