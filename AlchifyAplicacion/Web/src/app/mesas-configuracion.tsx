import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useRouter } from 'expo-router';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Modal, Platform, Pressable, StyleSheet, Switch, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import {
  CalloutBanner,
  Field,
  NumberStepper,
  PrimaryButton,
  ScreenState,
  SegmentedControl,
} from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { Location, Table } from '@/types/api';

type EditorState = {
  originalPk?: number;
  id: string;
  capacity: number;
  count: number;
  locationId: string;
};

export default function TableConfigurationScreen() {
  const router = useRouter();
  const [locations, setLocations] = useState<Location[]>([]);
  const [byZone, setByZone] = useState(false);
  const [tables, setTables] = useState<Table[]>([]);
  const [editor, setEditor] = useState<EditorState | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [blockingReservationIds, setBlockingReservationIds] = useState<number[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [configuredLocations, configuredTables, mode] = await Promise.all([api.locations(), api.tables(), api.tableSettings()]);
      setByZone(mode.numeracion_por_zona);
      setLocations(configuredLocations);
      setTables(configuredTables);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudo cargar el inventario de mesas.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => load(), 0);
    return () => clearTimeout(timer);
  }, [load]);

  const groupedTables = useMemo(
    () => locations.map((location) => ({
      location,
      tables: tables.filter((table) => table.ubicacion_id === location.id),
    })),
    [locations, tables],
  );

  function startCreate() {
    const initialLocation = locations[0]?.id || '1';
    const highestId = tables.filter((table) => !byZone || table.ubicacion_id === initialLocation).reduce((highest, table) => Math.max(highest, table.id), 0);
    setEditor({ id: String(highestId + 1), capacity: 2, count: 1, locationId: locations[0]?.id || '1' });
    setError('');
    setSuccess('');
    setBlockingReservationIds([]);
  }

  function startEdit(table: Table) {
    setEditor({
      originalPk: table.pk,
      id: String(table.id),
      capacity: table.capacidad,
      count: 1,
      locationId: table.ubicacion_id || locations[0]?.id || '1',
    });
    setError('');
    setSuccess('');
    setBlockingReservationIds([]);
  }

  async function saveTable() {
    if (!editor) return;
    const tableId = Number(editor.id);
    if (!Number.isInteger(tableId) || tableId < 1) {
      setError('El número de mesa debe ser un entero mayor que cero.');
      return;
    }
    setSaving(true);
    setError('');
    setSuccess('');
    setBlockingReservationIds([]);
    try {
      if (editor.originalPk) {
        await api.updateTable(editor.originalPk, { id: tableId, capacidad: editor.capacity, ubicacion_id: editor.locationId });
        setSuccess(`Mesa ${tableId} actualizada correctamente.`);
      } else {
        const requestedIds = Array.from({ length: editor.count }, (_, index) => tableId + index);
        const configuredIds = new Set(tables.filter((table) => !byZone || table.ubicacion_id === editor.locationId).map((table) => table.id));
        const existingId = requestedIds.find((id) => configuredIds.has(id));
        if (existingId) {
          setError(`La mesa ${existingId} ya existe. Elige un número inicial o una cantidad distinta.`);
          return;
        }
        await Promise.all(requestedIds.map((id) => api.createTable({
          id,
          capacidad: editor.capacity,
          ubicacion_id: editor.locationId,
        })));
        setSuccess(`${editor.count} ${editor.count === 1 ? 'mesa añadida' : 'mesas añadidas'} al inventario.`);
      }
      setEditor(null);
      await load();
    } catch (reason) {
      const apiError = reason instanceof ApiError ? reason : null;
      const reservationIds = (apiError?.details as { reserva_ids?: number[] } | undefined)?.reserva_ids || [];
      setBlockingReservationIds(reservationIds);
      setError(apiError?.message || 'No se pudo guardar la mesa.');
    } finally {
      setSaving(false);
    }
  }

  async function changeNumbering(value: boolean) {
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      const result = await api.updateTableSettings(value);
      setByZone(result.numeracion_por_zona);
      setEditor(null);
      setSuccess('Numeración de mesas actualizada.');
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se pudo cambiar la numeración.');
    } finally { setSaving(false); }
  }

  function askDelete(table: Table) {
    const execute = async () => {
      setSaving(true);
      setError('');
      setSuccess('');
      setBlockingReservationIds([]);
      try {
        await api.deleteTable(table.pk);
        setSuccess(`Mesa ${table.id} eliminada del inventario.`);
        await load();
      } catch (reason) {
        const apiError = reason instanceof ApiError ? reason : null;
        const reservationIds = (apiError?.details as { reserva_ids?: number[] } | undefined)?.reserva_ids || [];
        setBlockingReservationIds(reservationIds);
        setError(apiError?.message || 'No se pudo eliminar la mesa.');
      } finally {
        setSaving(false);
      }
    };

    const message = `La mesa ${table.id} se eliminará del inventario y del plano, junto con sus asignaciones a reservas.`;
    if (Platform.OS === 'web') {
      if (globalThis.confirm(`¿Eliminar la mesa ${table.id}?\n\n${message}`)) execute();
      return;
    }
    Alert.alert(`Eliminar mesa ${table.id}`, message, [
      { text: 'Volver', style: 'cancel' },
      { text: 'Eliminar mesa', style: 'destructive', onPress: execute },
    ]);
  }

  if (loading && !tables.length) {
    return (
      <AppShell title="Configurar mesas" backAction={() => router.navigate('/ajustes' as any)}>
        <ScreenState loading title="Cargando inventario" message="Consultando las mesas configuradas en el local." />
      </AppShell>
    );
  }

  const locationOptions = locations.map((location) => ({
    value: location.id,
    label: location.nombre,
    icon: (location.nombre.toLowerCase().includes('terraza') ? 'umbrella-beach-outline' : 'table-chair') as any,
  }));

  return (
    <AppShell
      title="Configurar mesas"
      subtitle="Gestiona el número, la capacidad y la zona de cada mesa."
      backAction={() => router.navigate('/ajustes' as any)}
      headerRight={<PrimaryButton label="Añadir mesas" icon="plus" onPress={startCreate} size="sm" />}
    >
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: spacing.md }}>
        <Switch value={byZone} onValueChange={changeNumbering} disabled={saving || loading || Boolean(editor)} accessibilityLabel="Numeración independiente por zona" />
        <View style={{ flex: 1 }}>
          <Text style={styles.tableName}>Numeración independiente por zona</Text>
          <Text style={styles.modalSubtitle}>{byZone ? 'El mismo número puede existir en zonas distintas.' : 'Cada número es único en todo el restaurante.'}</Text>
        </View>
      </View>
      {error ? (
        <View>
          <CalloutBanner
            tone="danger"
            title={blockingReservationIds.length ? 'La mesa sigue en uso' : 'No se pudo completar el cambio'}
            message={
              blockingReservationIds.length
                ? `${error} Cancela, finaliza o cambia de mesa esas reservas antes de moverla de zona.`
                : error
            }
          />
          {blockingReservationIds.length ? (
            <View style={styles.blockingActions}>
              {blockingReservationIds.map((reservationId) => (
                <Pressable
                  key={reservationId}
                  onPress={() => router.push({ pathname: '/reserva', params: { id: String(reservationId) } })}
                  accessibilityRole="button"
                  style={({ pressed }) => [styles.reservationLink, pressed && styles.pressed]}
                >
                  <MaterialCommunityIcons name="open-in-new" size={17} color={colors.danger} />
                  <Text style={styles.reservationLinkText}>Abrir reserva #{reservationId}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}
        </View>
      ) : null}
      {success ? <CalloutBanner tone="success" title={success} /> : null}

      <Modal
        visible={Boolean(editor)}
        transparent
        animationType="fade"
        onRequestClose={() => !saving && setEditor(null)}
      >
        <View style={styles.modalBackdrop}>
          <View style={styles.modalSheet} accessibilityViewIsModal>
            <View style={styles.modalHeader}>
              <View style={styles.modalTitleWrap}>
                <Text style={styles.modalTitle}>{editor?.originalPk ? `Editar mesa ${editor.id}` : 'Añadir mesas'}</Text>
                <Text style={styles.modalSubtitle}>
                  {editor?.originalPk ? 'Actualiza los datos de esta mesa.' : 'Se crearán mesas consecutivas con la misma capacidad y zona.'}
                </Text>
              </View>
              <Pressable
                onPress={() => setEditor(null)}
                disabled={saving}
                accessibilityRole="button"
                accessibilityLabel="Cerrar"
                style={({ pressed }) => [styles.modalClose, pressed && styles.pressed]}
              >
                <MaterialCommunityIcons name="close" size={22} color={colors.ink} />
              </Pressable>
            </View>
            {error ? <CalloutBanner tone="danger" title={error} /> : null}
            {editor ? (
              <>
          <View style={styles.editorGrid}>
            <Field
              label={editor.originalPk ? 'Número de mesa' : 'Primera mesa'}
              value={editor.id}
              keyboardType="number-pad"
              onChangeText={(id) => setEditor({ ...editor, id: id.replace(/\D/g, '') })}
              placeholder="Ej. 12"
              icon="numeric"
              style={styles.editorField}
            />
            {!editor.originalPk ? (
              <View style={styles.editorField}>
                <NumberStepper
                  label="Número de mesas"
                  valueSingular="mesa"
                  valuePlural="mesas"
                  value={editor.count}
                  onChange={(count) => setEditor({ ...editor, count })}
                  min={1}
                  max={20}
                />
              </View>
            ) : null}
            <View style={styles.editorField}>
              <NumberStepper
                label="Número de comensales"
                value={editor.capacity}
                onChange={(capacity) => setEditor({ ...editor, capacity })}
                min={1}
                max={50}
              />
            </View>
          </View>
          <View>
            <Text style={styles.fieldLabel}>Zona del local</Text>
            <SegmentedControl
              options={locationOptions}
              selected={editor.locationId}
              onSelect={(locationId) => {
                const nextId = !editor.originalPk && byZone
                  ? String(tables.filter((table) => table.ubicacion_id === locationId).reduce((max, table) => Math.max(max, table.id), 0) + 1)
                  : editor.id;
                setEditor({ ...editor, locationId, id: nextId });
              }}
            />
          </View>
          <View style={styles.editorActions}>
            <PrimaryButton label="Cancelar" tone="quiet" onPress={() => setEditor(null)} disabled={saving} />
            <PrimaryButton
              label={editor.originalPk ? 'Guardar cambios' : `Añadir ${editor.count} ${editor.count === 1 ? 'mesa' : 'mesas'}`}
              icon="check"
              onPress={saveTable}
              loading={saving}
            />
          </View>
              </>
            ) : null}
          </View>
        </View>
      </Modal>

      <View style={styles.inventoryHeader}>
        <View>
          <Text style={styles.inventoryTitle}>Inventario activo</Text>
          <Text style={styles.inventorySubtitle}>{tables.length} {tables.length === 1 ? 'mesa configurada' : 'mesas configuradas'}</Text>
        </View>
        <View style={styles.inventoryCapacity}>
          <MaterialCommunityIcons name="account-group-outline" size={18} color={colors.primary} />
          <Text style={styles.inventoryCapacityText}>{tables.reduce((sum, table) => sum + table.capacidad, 0)} plazas</Text>
        </View>
      </View>

      {tables.length === 0 ? (
        <ScreenState
          title="Aún no hay mesas"
          message="Añade la primera mesa e indica en qué zona del local se encuentra."
          actionLabel="Añadir mesa"
          onAction={startCreate}
          icon="table-chair"
        />
      ) : (
        groupedTables.map(({ location, tables: locationTables }) => (
          <View key={location.id} style={styles.locationSection}>
            <View style={styles.locationHeader}>
              <Text style={styles.locationTitle}>{location.nombre}</Text>
              <Text style={styles.locationCount}>{locationTables.length} {locationTables.length === 1 ? 'mesa' : 'mesas'}</Text>
            </View>
            {locationTables.length ? (
              <View style={styles.inventoryList}>
                {locationTables.map((table, index) => (
                  <View key={table.pk} style={[styles.inventoryRow, index === locationTables.length - 1 && styles.inventoryRowLast]}>
                    <View style={[styles.tableNumberShape, table.capacidad >= 6 && styles.tableNumberShapeWide]}>
                      <Text style={styles.tableNumberText}>{table.capacidad}</Text>
                    </View>
                    <View style={styles.tableInfo}>
                      <Text style={styles.tableName}>Mesa {table.id}</Text>
                      <Text style={styles.tableMeta}>{table.capacidad} {table.capacidad === 1 ? 'plaza' : 'plazas'} · {location.nombre}</Text>
                    </View>
                    <View style={styles.rowActions}>
                      <Pressable
                        onPress={() => startEdit(table)}
                        accessibilityRole="button"
                        accessibilityLabel={`Editar mesa ${table.id}`}
                        style={({ pressed }) => [styles.iconAction, pressed && styles.pressed]}
                      >
                        <MaterialCommunityIcons name="pencil-outline" size={20} color={colors.ink} />
                      </Pressable>
                      <Pressable
                        onPress={() => askDelete(table)}
                        disabled={saving}
                        accessibilityRole="button"
                        accessibilityLabel={`Retirar mesa ${table.id}`}
                        style={({ pressed }) => [styles.iconAction, styles.deleteAction, pressed && styles.pressed]}
                      >
                        <MaterialCommunityIcons name="trash-can-outline" size={20} color={colors.danger} />
                      </Pressable>
                    </View>
                  </View>
                ))}
              </View>
            ) : (
              <Text style={styles.emptyLocation}>No hay mesas configuradas en esta zona.</Text>
            )}
          </View>
        ))
      )}
    </AppShell>
  );
}

const styles = StyleSheet.create({
  pressed: { opacity: 0.7 },
  modalBackdrop: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: spacing.lg,
    backgroundColor: 'rgba(23, 21, 19, 0.48)',
  },
  modalSheet: {
    width: '100%',
    maxWidth: 640,
    maxHeight: '90%',
    gap: spacing.md,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.lg,
    backgroundColor: colors.background,
  },
  modalHeader: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    gap: spacing.md,
  },
  modalTitleWrap: { flex: 1, gap: 2 },
  modalTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 20,
    fontWeight: '900',
    color: colors.ink,
  },
  modalSubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    lineHeight: 18,
    color: colors.muted,
  },
  modalClose: {
    width: 44,
    height: 44,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    backgroundColor: colors.surface,
  },
  blockingActions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
    marginTop: -spacing.xs,
    marginBottom: spacing.md,
  },
  reservationLink: {
    minHeight: 44,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    paddingHorizontal: spacing.md,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.dangerBorder,
    backgroundColor: colors.dangerBg,
  },
  reservationLinkText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '700',
    color: colors.danger,
  },
  editorGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.md,
  },
  editorField: {
    flexGrow: 1,
    flexBasis: 260,
  },
  fieldLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.inkSecondary,
    marginBottom: spacing.xs + 2,
  },
  editorActions: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    gap: spacing.sm,
    flexWrap: 'wrap',
    marginTop: spacing.xs,
  },
  inventoryHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    paddingTop: spacing.md,
    paddingBottom: spacing.md,
    borderBottomWidth: 2,
    borderBottomColor: colors.charcoal,
  },
  inventoryTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 18,
    fontWeight: '900',
    color: colors.ink,
  },
  inventorySubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
    marginTop: 2,
  },
  inventoryCapacity: {
    minHeight: 40,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    paddingHorizontal: spacing.md,
    borderRadius: radius.pill,
    backgroundColor: colors.primarySubtle,
    borderWidth: 1,
    borderColor: colors.primaryBorder,
  },
  inventoryCapacityText: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '800',
    color: colors.primaryActive,
  },
  locationSection: {
    marginTop: spacing.xl,
  },
  locationHeader: {
    flexDirection: 'row',
    alignItems: 'baseline',
    justifyContent: 'space-between',
    marginBottom: spacing.sm,
  },
  locationTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '800',
    color: colors.ink,
  },
  locationCount: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
  },
  inventoryList: {
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    backgroundColor: colors.surface,
  },
  inventoryRow: {
    minHeight: 76,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: colors.lineSubtle,
  },
  inventoryRowLast: { borderBottomWidth: 0 },
  tableNumberShape: {
    width: 48,
    height: 48,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.surfaceSubtle,
    borderWidth: 1,
    borderColor: colors.line,
  },
  tableNumberShapeWide: { width: 62 },
  tableNumberText: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '900',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  tableInfo: { flex: 1, minWidth: 0 },
  tableName: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '800',
    color: colors.ink,
  },
  tableMeta: {
    fontFamily: typography.fontFamily,
    fontSize: 12.5,
    color: colors.muted,
    marginTop: 2,
  },
  rowActions: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  iconAction: {
    width: 44,
    height: 44,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.surface,
  },
  deleteAction: {
    borderColor: colors.dangerBorder,
    backgroundColor: colors.dangerBg,
  },
  emptyLocation: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.muted,
    paddingVertical: spacing.md,
  },
});
