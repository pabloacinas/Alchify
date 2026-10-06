import { useFocusEffect, useNavigation } from 'expo-router';
import * as ImagePicker from 'expo-image-picker';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { AppState, Image, Platform, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';

import { CalloutBanner, PrimaryButton, ScreenState } from '@/components/ui';
import FloorPlanTable from '@/components/floor-plan-table';
import { api, ApiError } from '@/lib/api';
import { floorPlanChanged, hasFloorOverlap, MAX_FLOOR_IMAGE_BYTES, moveFloorTable } from '@/lib/floor-plan';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { FloorPlan, TableAvailability } from '@/types/api';

function imageUri(blob: Blob): Promise<string> {
  if (Platform.OS === 'web') return Promise.resolve(URL.createObjectURL(blob));
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

function revoke(uri: string | null) {
  if (Platform.OS === 'web' && uri?.startsWith('blob:')) URL.revokeObjectURL(uri);
}

export function FloorPlanCanvas({ locationId, tables, renderTable, editable = true, onEditingChange, onGuardChange }: {
  locationId: string;
  tables: TableAvailability[];
  renderTable: (table: TableAvailability) => ReactNode;
  editable?: boolean;
  onEditingChange?: (editing: boolean) => void;
  onGuardChange?: (guard: (() => boolean) | null) => void;
}) {
  const navigation = useNavigation();
  const { width } = useWindowDimensions();
  const [desktop, setDesktop] = useState(false);
  const [saved, setSaved] = useState<FloorPlan | null>(null);
  const [draft, setDraft] = useState<FloorPlan | null>(null);
  const [editing, setEditing] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [background, setBackground] = useState<string | null>(null);
  const [pending, setPending] = useState<{ blob: Blob; uri: string } | null>(null);
  const [removeBackground, setRemoveBackground] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [viewportWidth, setViewportWidth] = useState(0);
  // On phones, start at a readable size; Ajustar remains the full-plan overview.
  const [zoom, setZoom] = useState<number | null>(width < 720 ? 1 : null);
  const editingRef = useRef(false);
  const busyRef = useRef(false);
  const loadSequence = useRef(0);
  const mounted = useRef(true);
  const dirty = editing && floorPlanChanged(saved, draft, Boolean(pending) || removeBackground);
  const dirtyRef = useRef(false);
  useEffect(() => { dirtyRef.current = dirty; }, [dirty]);
  const plan = editing ? draft : saved;
  const fit = plan ? Math.min(1, (viewportWidth || width) / plan.ancho) : 1;
  const scale = zoom ?? fit;
  const displayedBackground = pending?.uri ?? (removeBackground ? null : background);
  const tableById = useMemo(() => new Map(tables.filter((table) => table.activa).map((table) => [table.pk, table])), [tables]);
  const overlap = plan ? hasFloorOverlap(plan.posiciones, tables) : false;

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; loadSequence.current += 1; };
  }, []);
  useEffect(() => () => revoke(background), [background]);
  useEffect(() => () => revoke(pending?.uri ?? null), [pending]);

  useEffect(() => {
    if (Platform.OS !== 'web') return;
    const media = window.matchMedia('(min-width: 1024px) and (hover: hover) and (pointer: fine)');
    const update = () => setDesktop(media.matches);
    update();
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);

  const load = useCallback(async () => {
    if (editingRef.current) return;
    const sequence = ++loadSequence.current;
    setLoading(true);
    setError('');
    try {
      const next = await api.floorPlan(locationId);
      const blob = next.tiene_fondo ? await api.floorBackground(locationId, next.version) : null;
      const uri = blob ? await imageUri(blob) : null;
      if (!mounted.current || sequence !== loadSequence.current || editingRef.current) { revoke(uri); return; }
      setSaved(next);
      setDraft(next);
      setBackground(uri);
    } catch (reason) {
      if (mounted.current && sequence === loadSequence.current) {
        setError(reason instanceof ApiError ? reason.message : 'No se pudo cargar el plano. Intenta recargarlo.');
      }
    } finally {
      if (mounted.current && sequence === loadSequence.current) setLoading(false);
    }
  }, [locationId]);

  useFocusEffect(useCallback(() => { void load(); }, [load]));
  useEffect(() => {
    const subscription = AppState.addEventListener('change', (state) => { if (state === 'active') void load(); });
    if (Platform.OS === 'web') window.addEventListener('focus', load);
    return () => {
      subscription.remove();
      if (Platform.OS === 'web') window.removeEventListener('focus', load);
    };
  }, [load]);

  const cancel = useCallback(() => {
    editingRef.current = false;
    dirtyRef.current = false;
    setEditing(false);
    setDraft(saved);
    setPending(null);
    setRemoveBackground(false);
    setSelected(null);
    setError('');
  }, [saved]);

  const leave = useCallback(() => {
    if (busyRef.current) return false;
    if (dirtyRef.current && Platform.OS === 'web' && !window.confirm('Hay cambios sin guardar en el plano. ¿Descartarlos y salir?')) return false;
    if (editingRef.current) cancel();
    return true;
  }, [cancel]);

  useEffect(() => {
    onEditingChange?.(editing);
    onGuardChange?.(leave);
    return () => onGuardChange?.(null);
  }, [editing, leave, onEditingChange, onGuardChange]);
  useEffect(() => () => onEditingChange?.(false), [onEditingChange]);

  useEffect(() => {
    if (Platform.OS !== 'web') return;
    const unload = (event: BeforeUnloadEvent) => {
      if (dirtyRef.current || busyRef.current) { event.preventDefault(); event.returnValue = ''; }
    };
    window.addEventListener('beforeunload', unload);
    const unsubscribe = navigation.addListener('beforeRemove', (event) => {
      if (!leave()) event.preventDefault();
    });
    return () => { window.removeEventListener('beforeunload', unload); unsubscribe(); };
  }, [leave, navigation]);

  async function importImage() {
    if (busyRef.current) return;
    busyRef.current = true;
    setImporting(true);
    setError('');
    try {
      const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], allowsEditing: false, quality: 1 });
      if (result.canceled) return;
      const asset = result.assets[0];
      if (asset.fileSize && asset.fileSize > MAX_FLOOR_IMAGE_BYTES) throw new Error('La imagen debe ocupar como máximo 5 MB.');
      const blob = await (await fetch(asset.uri)).blob();
      if (blob.size > MAX_FLOOR_IMAGE_BYTES) throw new Error('La imagen debe ocupar como máximo 5 MB.');
      if (!['image/png', 'image/jpeg', 'image/webp'].includes(blob.type)) throw new Error('Importa una imagen PNG, JPEG o WebP.');
      const uri = await imageUri(blob);
      if (!mounted.current) { revoke(uri); return; }
      setPending({ blob, uri });
      setRemoveBackground(false);
    } catch (reason) {
      if (mounted.current) setError(reason instanceof Error ? reason.message : 'No se pudo importar la imagen.');
    } finally {
      busyRef.current = false;
      if (mounted.current) setImporting(false);
    }
  }

  async function save() {
    if (!draft || busyRef.current) return;
    busyRef.current = true;
    setSaving(true);
    setError('');
    try {
      const next = await api.saveFloorPlan(locationId, {
        version: draft.version, ancho: draft.ancho, alto: draft.alto,
        posiciones: draft.posiciones, quitar_fondo: removeBackground,
      }, pending?.blob);
      if (!mounted.current) return;
      // The commit has succeeded even if reloading the background later fails.
      setSaved(next);
      setDraft(next);
      editingRef.current = false;
      dirtyRef.current = false;
      setEditing(false);
      setPending(null);
      setRemoveBackground(false);
      setSelected(null);
      setNotice('Plano guardado.');
      await load();
    } catch (reason) {
      if (mounted.current) setError(reason instanceof ApiError ? reason.message : 'No se pudo guardar el plano. Tus cambios siguen en el editor.');
    } finally {
      busyRef.current = false;
      if (mounted.current) setSaving(false);
    }
  }

  function reload() {
    if (!leave()) return;
    void load();
  }

  return (
    <View style={styles.container}>
      <View style={styles.toolbar}>
        <View style={styles.actions}>
          {editing ? <>
            <PrimaryButton label="Importar imagen" icon="image-plus" tone="secondary" size="sm" onPress={importImage} loading={importing} disabled={saving || !desktop} />
            {displayedBackground ? <PrimaryButton label="Quitar imagen" icon="image-remove" tone="quiet" size="sm" disabled={saving || importing || !desktop} onPress={() => {
              setPending(null); setRemoveBackground(Boolean(saved?.tiene_fondo));
            }} /> : null}
            <PrimaryButton label="Guardar" icon="content-save-outline" size="sm" onPress={save} loading={saving} disabled={importing || !desktop || !dirty} />
            <PrimaryButton label="Cancelar" tone="quiet" size="sm" onPress={cancel} disabled={saving || importing} />
          </> : desktop && editable ? <PrimaryButton label="Editar plano" icon="pencil-outline" tone="secondary" size="sm" disabled={!saved || loading} onPress={() => {
            editingRef.current = true; setDraft(saved); setEditing(true); setNotice(''); setError('');
          }} /> : null}
        </View>
        {plan ? <View style={styles.actions}>
          <PrimaryButton label="Reducir" icon="minus" tone="quiet" size="sm" disabled={saving || importing || scale <= 0.1} onPress={() => setZoom(Math.max(0.1, scale / 1.25))} />
          <Text style={styles.zoom}>{Math.round(scale * 100)}%</Text>
          <PrimaryButton label="Ampliar" icon="plus" tone="quiet" size="sm" disabled={saving || importing || scale >= 2} onPress={() => setZoom(Math.min(2, scale * 1.25))} />
          <PrimaryButton label="Ajustar" icon="fit-to-screen-outline" tone="quiet" size="sm" disabled={saving || importing} onPress={() => setZoom(null)} />
        </View> : null}
      </View>
      {editing ? <Text style={styles.instructions}>
        {desktop ? 'Arrastra una mesa para colocarla. También puedes seleccionarla y usar las flechas; Mayús mueve 10 pasos. Guarda para aplicar los cambios.' : 'La edición requiere un ordenador. Puedes cancelar para volver a consultar el plano.'}
      </Text> : null}
      {editing && overlap ? <CalloutBanner tone="warning" title="Hay mesas superpuestas" message="Puedes recolocarlas o guardar esta distribución igualmente." /> : null}
      {error ? <View style={styles.error}>
        <CalloutBanner tone="danger" title="No se pudo actualizar el plano" message={error} />
        <PrimaryButton label={editing ? 'Descartar y recargar' : 'Recargar plano'} tone="secondary" size="sm" onPress={reload} disabled={saving || importing} />
      </View> : null}
      {notice ? <Text accessibilityLiveRegion="polite" style={styles.notice}>{notice}</Text> : null}
      {!plan ? <ScreenState loading={loading} title={loading ? 'Cargando plano' : 'Plano no disponible'} message="Las posiciones y el fondo se comparten entre los dispositivos del restaurante." /> : null}
      <View style={styles.viewport} onLayout={(event) => setViewportWidth(event.nativeEvent.layout.width)}>
        {plan ? <ScrollView style={{ maxHeight: width < 720 ? 440 : 620 }} nestedScrollEnabled>
          <ScrollView horizontal nestedScrollEnabled contentContainerStyle={{ minWidth: viewportWidth }}>
            <View style={{ width: plan.ancho * scale, height: plan.alto * scale, backgroundColor: colors.white }}>
              {displayedBackground ? <Image source={{ uri: displayedBackground }} resizeMode="contain"
                accessibilityIgnoresInvertColors accessible={false}
                onError={() => setError('No se pudo mostrar la imagen. Recarga el plano para volver a intentarlo.')}
                style={StyleSheet.absoluteFill} /> : null}
              {plan.posiciones.map((position) => {
                const table = tableById.get(position.pk);
                if (!table) return null;
                return <FloorPlanTable key={position.pk} position={position} capacity={table.capacidad} number={table.id} scale={scale}
                  editing={editing} selected={selected === position.pk} disabled={saving || importing || (editing && !desktop)}
                  onSelect={() => setSelected(position.pk)}
                  onMove={(x, y) => setDraft((current) => current ? moveFloorTable(current, position.pk, table.capacidad, x, y) : current)}>
                  {renderTable(table)}
                </FloorPlanTable>;
              })}
            </View>
          </ScrollView>
        </ScrollView> : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { gap: spacing.md },
  toolbar: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: spacing.sm },
  actions: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: spacing.xs },
  viewport: { borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, overflow: 'hidden', backgroundColor: colors.white },
  instructions: { fontFamily: typography.fontFamily, color: colors.inkSecondary, fontSize: 13, lineHeight: 19 },
  zoom: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 12, minWidth: 40, textAlign: 'center' },
  notice: { color: colors.success, fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '700' },
  error: { gap: spacing.sm, alignItems: 'flex-start' },
});
