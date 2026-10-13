import { useFocusEffect, useNavigation } from 'expo-router';
import { usePreventRemove } from 'expo-router/react-navigation';
import * as ImagePicker from 'expo-image-picker';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Alert, AppState, BackHandler, Image, Platform, ScrollView, StyleSheet, Text, TextInput, View, useWindowDimensions } from 'react-native';

import { CalloutBanner, PrimaryButton, ScreenState } from '@/components/ui';
import FloorPlanTable from '@/components/floor-plan-table';
import FloorImageImport from '@/components/floor-image-import';
import { FloorBackgroundControls } from '@/components/floor-background-controls';
import { api, ApiError } from '@/lib/api';
import { chairsFor, floorBackgroundSize, floorPlanChanged, hasFloorOverlap, MAX_FLOOR_IMAGE_BYTES, moveFloorChair, moveFloorTable, normalizeRotation, resetFloorChairs, resizeFloorBackground, rotateDelta, rotateFloorTable, scaleFloorBackground } from '@/lib/floor-plan';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { FloorPlan, TableAvailability } from '@/types/api';

export type FloorNavigationGuard = (onDiscard?: () => void) => boolean;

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
  renderTable: (table: TableAvailability, rotation: number) => ReactNode;
  editable?: boolean;
  onEditingChange?: (editing: boolean) => void;
  onGuardChange?: (guard: FloorNavigationGuard | null) => void;
}) {
  const navigation = useNavigation();
  const { width } = useWindowDimensions();
  const [expanded, setExpanded] = useState(false);
  const [saved, setSaved] = useState<FloorPlan | null>(null);
  const [draft, setDraft] = useState<FloorPlan | null>(null);
  const [editing, setEditing] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [selectedChair, setSelectedChair] = useState<number | null>(null);
  const [dragging, setDragging] = useState(false);
  const [angleInput, setAngleInput] = useState<string | null>(null);
  const [background, setBackground] = useState<string | null>(null);
  const [pending, setPending] = useState<{ blob: Blob; uri: string } | null>(null);
  const [removeBackground, setRemoveBackground] = useState(false);
  const [backgroundInput, setBackgroundInput] = useState<{ width: string; height: string } | null>(null);
  const [naturalBackground, setNaturalBackground] = useState<{ uri: string; width: number; height: number } | null>(null);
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
  const discardDialog = useRef(false);
  const loadSequence = useRef(0);
  const mounted = useRef(true);
  const draftSelection = draft?.posiciones.find((position) => position.pk === selected);
  const pendingAngle = Number(angleInput?.replace(',', '.'));
  const angleChanged = angleInput !== null && draftSelection && (!angleInput.trim() || !Number.isFinite(pendingAngle)
    || normalizeRotation(pendingAngle) !== (draftSelection.rotacion ?? 0));
  const plan = editing ? draft : saved;
  const displayedBackground = pending?.uri ?? (removeBackground ? null : background);
  const backgroundSize = plan ? floorBackgroundSize(plan, naturalBackground?.uri === displayedBackground ? naturalBackground : null) : null;
  const imageLeft = plan && backgroundSize ? (plan.ancho - backgroundSize.width) / 2 + (plan.fondo_x ?? 0) : 0;
  const imageTop = plan && backgroundSize ? (plan.alto - backgroundSize.height) / 2 + (plan.fondo_y ?? 0) : 0;
  const extentLeft = displayedBackground ? Math.min(0, imageLeft) : 0;
  const extentTop = displayedBackground ? Math.min(0, imageTop) : 0;
  const extentWidth = plan ? Math.max(plan.ancho, displayedBackground && backgroundSize ? imageLeft + backgroundSize.width : 0) - extentLeft : 0;
  const extentHeight = plan ? Math.max(plan.alto, displayedBackground && backgroundSize ? imageTop + backgroundSize.height : 0) - extentTop : 0;
  const fit = plan ? Math.min(1, (viewportWidth || width) / extentWidth) : 1;
  const scale = zoom ?? fit;
  const sizeInputChanged = backgroundInput && backgroundSize &&
    (!backgroundInput.width.trim() || !backgroundInput.height.trim()
      || Number(backgroundInput.width.replace(',', '.')) !== backgroundSize.width
      || Number(backgroundInput.height.replace(',', '.')) !== backgroundSize.height);
  const dirty = editing && (floorPlanChanged(saved, draft, Boolean(pending) || removeBackground) || Boolean(angleChanged) || Boolean(sizeInputChanged));
  const dirtyRef = useRef(false);
  useEffect(() => { dirtyRef.current = dirty; }, [dirty]);
  const tableById = useMemo(() => new Map(tables.filter((table) => table.activa).map((table) => [table.pk, table])), [tables]);
  const overlap = plan ? hasFloorOverlap(plan.posiciones, tables) : false;
  const selectedPosition = plan?.posiciones.find((position) => position.pk === selected);
  const selectedTable = selected == null ? undefined : tableById.get(selected);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; loadSequence.current += 1; };
  }, []);
  useEffect(() => () => revoke(background), [background]);
  useEffect(() => () => revoke(pending?.uri ?? null), [pending]);
  useEffect(() => {
    if (!displayedBackground) return;
    let active = true;
    Image.getSize(displayedBackground, (imageWidth, imageHeight) => {
      if (active && imageWidth > 0 && imageHeight > 0) {
        setNaturalBackground({ uri: displayedBackground, width: imageWidth, height: imageHeight });
      }
    }, () => { /* The rendered image reports loading failures. */ });
    return () => { active = false; };
  }, [displayedBackground]);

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
    setBackgroundInput(null);
    setSelected(null);
    setSelectedChair(null);
    setDragging(false);
    setError('');
  }, [saved]);

  const leave = useCallback((onDiscard?: () => void) => {
    if (busyRef.current) return false;
    if (dirtyRef.current) {
      if (Platform.OS === 'web') {
        if (!window.confirm('Hay cambios sin guardar en el plano. ¿Descartarlos y salir?')) return false;
      } else {
        if (!discardDialog.current) {
          discardDialog.current = true;
          Alert.alert('Cambios sin guardar', '¿Descartar los cambios del plano y salir?', [
            { text: 'Seguir editando', style: 'cancel', onPress: () => { discardDialog.current = false; } },
            { text: 'Descartar', style: 'destructive', onPress: () => {
              discardDialog.current = false; cancel(); onDiscard?.();
            } },
          ], { cancelable: true, onDismiss: () => { discardDialog.current = false; } });
        }
        return false;
      }
    }
    if (editingRef.current) cancel();
    return true;
  }, [cancel]);

  useFocusEffect(useCallback(() => {
    if (Platform.OS === 'web') return;
    const subscription = BackHandler.addEventListener('hardwareBackPress', () => {
      if (navigation.canGoBack() || (!dirtyRef.current && !busyRef.current)) return false;
      return !leave(() => BackHandler.exitApp());
    });
    return () => subscription.remove();
  }, [leave, navigation]));

  useEffect(() => {
    onEditingChange?.(editing);
    onGuardChange?.(leave);
    return () => onGuardChange?.(null);
  }, [editing, leave, onEditingChange, onGuardChange]);
  useEffect(() => () => onEditingChange?.(false), [onEditingChange]);

  useEffect(() => {
    const unload = (event: BeforeUnloadEvent) => {
      if (dirtyRef.current || busyRef.current) { event.preventDefault(); event.returnValue = ''; }
    };
    if (Platform.OS === 'web') window.addEventListener('beforeunload', unload);
    return () => { if (Platform.OS === 'web') window.removeEventListener('beforeunload', unload); };
  }, []);
  usePreventRemove(dirty || saving || importing, ({ data }) => {
    const resume = () => navigation.dispatch(data.action);
    if (leave(resume)) resume();
  });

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
      resetBackgroundSize();
    } catch (reason) {
      if (mounted.current) setError(reason instanceof Error ? reason.message : 'No se pudo importar la imagen.');
    } finally {
      busyRef.current = false;
      if (mounted.current) setImporting(false);
    }
  }

  function importFile(file: File) {
    if (busyRef.current) return;
    setError('');
    try {
      if (!file.size || file.size > MAX_FLOOR_IMAGE_BYTES) throw new Error('La imagen debe ocupar como máximo 5 MB.');
      if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) throw new Error('Importa una imagen PNG, JPEG o WebP.');
      // The selected File is already a Blob: no metadata decoder or fetch is needed.
      const uri = URL.createObjectURL(file);
      setPending({ blob: file, uri });
      setRemoveBackground(false);
      resetBackgroundSize();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo importar la imagen.');
    }
  }

  async function save() {
    if (!draft || busyRef.current) return;
    let planToSave = draft;
    if (backgroundInput && displayedBackground) {
      try {
        const w = backgroundInput.width.trim() ? Number(backgroundInput.width.replace(',', '.')) : NaN;
        const h = backgroundInput.height.trim() ? Number(backgroundInput.height.replace(',', '.')) : NaN;
        planToSave = resizeFloorBackground(planToSave, w, h);
      } catch (reason) {
        setError((reason as Error).message);
        return;
      }
    }
    if (angleInput !== null && selectedTable) {
      if (!angleInput.trim() || !Number.isFinite(pendingAngle)) {
        setError('Introduce un ángulo válido en grados.');
        return;
      }
      planToSave = rotateFloorTable(planToSave, selectedTable.pk, selectedTable.capacidad, pendingAngle);
      setDraft(planToSave);
      setAngleInput(null);
    }
    busyRef.current = true;
    setSaving(true);
    setError('');
    try {
      const next = await api.saveFloorPlan(locationId, {
        version: planToSave.version, ancho: planToSave.ancho, alto: planToSave.alto,
        posiciones: planToSave.posiciones, quitar_fondo: removeBackground,
        fondo_ancho: planToSave.fondo_ancho ?? null, fondo_alto: planToSave.fondo_alto ?? null,
        fondo_x: planToSave.fondo_x ?? 0, fondo_y: planToSave.fondo_y ?? 0,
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
      setBackgroundInput(null);
      setSelected(null);
      setSelectedChair(null);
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
    if (!leave(() => { void load(); })) return;
    void load();
  }

  function resetBackgroundSize() {
    setBackgroundInput(null);
    setDraft((current) => current ? { ...current, fondo_ancho: null, fondo_alto: null, fondo_x: 0, fondo_y: 0 } : current);
  }

  function changeBackgroundSize(axis: 'width' | 'height', value: string) {
    if (!draft || !backgroundSize || busyRef.current) return;
    const input = { width: String(backgroundSize.width), height: String(backgroundSize.height), ...backgroundInput, [axis]: value };
    setBackgroundInput(input);
    const w = input.width.trim() ? Number(input.width.replace(',', '.')) : NaN;
    const h = input.height.trim() ? Number(input.height.replace(',', '.')) : NaN;
    try {
      setDraft(resizeFloorBackground(draft, w, h));
      setError('');
    } catch { /* Keep incomplete text for correction; validate again on Save. */ }
  }

  function scaleBackground(factor: number) {
    if (!draft || !backgroundSize || busyRef.current) return;
    setDraft(scaleFloorBackground(draft, backgroundSize, factor));
    setBackgroundInput(null);
    setError('');
  }

  function rotateSelected(angle: number) {
    if (!selectedTable || saving || importing) return;
    setAngleInput(null);
    setDraft((current) => current ? rotateFloorTable(current, selectedTable.pk, selectedTable.capacidad, angle) : current);
  }

  function nudgeSelected(dx: number, dy: number) {
    if (!selectedTable || !selectedPosition || saving || importing) return;
    if (selectedChair == null) {
      setDraft((current) => current ? moveFloorTable(current, selectedTable.pk, selectedTable.capacidad, selectedPosition.x + dx, selectedPosition.y + dy) : current);
    } else {
      const chair = chairsFor(selectedPosition, selectedTable.capacidad).find((item) => item.id === selectedChair);
      if (!chair) return;
      const delta = rotateDelta(dx, dy, -(selectedPosition.rotacion ?? 0));
      setDraft((current) => current ? moveFloorChair(current, selectedTable.pk, selectedTable.capacidad, chair.id, chair.x + delta.x, chair.y + delta.y) : current);
    }
  }

  return (
    <ScrollView scrollEnabled={!dragging} contentContainerStyle={[styles.container, expanded && { flex: 1 }]} style={expanded ? {
      position: (Platform.OS === 'web' ? 'fixed' : 'absolute') as 'absolute', left: 8, right: 8, top: 8, bottom: 8,
      zIndex: 100, backgroundColor: colors.white, padding: 16, borderWidth: 1, borderColor: colors.line,
    } : undefined}>
      <View style={styles.toolbar}>
        <View style={styles.actions}>
          <PrimaryButton label={expanded ? 'Reducir vista del plano' : 'Ampliar vista del plano'} icon="arrow-expand" tone="secondary" size="sm" onPress={() => setExpanded(!expanded)} />
          {editing ? <>
            <FloorImageImport onNativeImport={importImage} onFile={importFile} loading={importing} disabled={saving} />
            {displayedBackground ? <PrimaryButton label="Quitar imagen" icon="image-remove" tone="quiet" size="sm" disabled={saving || importing} onPress={() => {
              setPending(null); setRemoveBackground(Boolean(saved?.tiene_fondo)); resetBackgroundSize();
            }} /> : null}
            <PrimaryButton label="Guardar" icon="content-save-outline" size="sm" onPress={save} loading={saving} disabled={importing || !dirty} />
            <PrimaryButton label="Cancelar" tone="quiet" size="sm" onPress={() => { leave(); }} disabled={saving || importing} />
          </> : editable ? <PrimaryButton label="Editar plano" icon="pencil-outline" tone="secondary" size="sm" disabled={!saved || loading} onPress={() => {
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
        Arrastra una mesa o una silla para colocarla y el control ↻ para girar. Arrastra el fondo para recorrer el plano. En ordenador, las flechas mueven la selección y Mayús mueve 10 pasos. Guarda para aplicar los cambios.
      </Text> : null}
      {editing && displayedBackground && backgroundSize ? <FloorBackgroundControls
        width={backgroundInput?.width ?? String(Math.round(backgroundSize.width * 100) / 100)}
        height={backgroundInput?.height ?? String(Math.round(backgroundSize.height * 100) / 100)}
        disabled={saving || importing}
        onWidth={(value) => changeBackgroundSize('width', value)} onHeight={(value) => changeBackgroundSize('height', value)}
        onScale={scaleBackground} onReset={resetBackgroundSize}
        onMove={(x, y) => setDraft((current) => current ? { ...current,
          fondo_x: Math.max(-10000, Math.min(10000, (current.fondo_x ?? 0) + x)),
          fondo_y: Math.max(-10000, Math.min(10000, (current.fondo_y ?? 0) + y)) } : current)}
        onCenter={() => setDraft((current) => current ? { ...current, fondo_x: 0, fondo_y: 0 } : current)} /> : null}
      {editing && selectedTable && selectedPosition ? <View style={styles.editorControls}>
        <Text style={styles.instructions}>Mesa {selectedTable.id}{selectedChair == null ? '' : ` · Silla ${selectedChair}`}</Text>
        <View style={styles.actions}>
          <PrimaryButton label="←" size="md" tone="secondary" disabled={saving || importing} onPress={() => nudgeSelected(-5, 0)} />
          <PrimaryButton label="↑" size="md" tone="secondary" disabled={saving || importing} onPress={() => nudgeSelected(0, -5)} />
          <PrimaryButton label="↓" size="md" tone="secondary" disabled={saving || importing} onPress={() => nudgeSelected(0, 5)} />
          <PrimaryButton label="→" size="md" tone="secondary" disabled={saving || importing} onPress={() => nudgeSelected(5, 0)} />
        </View>
        <View style={styles.actions}>
          <PrimaryButton label="−15°" size="md" tone="secondary" disabled={saving || importing} onPress={() => rotateSelected((selectedPosition.rotacion ?? 0) - 15)} />
          <TextInput accessibilityLabel="Ángulo de la mesa en grados" value={angleInput ?? String(Math.round((selectedPosition.rotacion ?? 0) * 100) / 100)} onChangeText={setAngleInput}
            editable={!saving && !importing} keyboardType="numbers-and-punctuation" style={styles.angleInput}
            onBlur={() => {
              const value = Number(angleInput?.replace(',', '.'));
              if (angleInput?.trim() && Number.isFinite(value)) rotateSelected(value);
              else setAngleInput(null);
            }}
            onSubmitEditing={() => {
              const value = Number(angleInput?.replace(',', '.'));
              if (angleInput?.trim() && Number.isFinite(value)) rotateSelected(value);
            }} />
          <Text style={styles.instructions}>°</Text>
          <PrimaryButton label="+15°" size="md" tone="secondary" disabled={saving || importing} onPress={() => rotateSelected((selectedPosition.rotacion ?? 0) + 15)} />
          <PrimaryButton label="Restablecer sillas" size="md" tone="secondary" disabled={saving || importing} onPress={() => {
            setDraft((current) => current ? resetFloorChairs(current, selectedTable.pk, selectedTable.capacidad) : current); setSelectedChair(null);
          }} />
        </View>
      </View> : null}
      {editing && overlap ? <CalloutBanner tone="warning" title="Hay mesas o sillas superpuestas" message="Puedes recolocarlas o guardar esta distribución igualmente." /> : null}
      {error ? <View style={styles.error}>
        <CalloutBanner tone="danger" title="No se pudo actualizar el plano" message={error} />
        <PrimaryButton label={editing ? 'Descartar y recargar' : 'Recargar plano'} tone="secondary" size="sm" onPress={reload} disabled={saving || importing} />
      </View> : null}
      {notice ? <Text accessibilityLiveRegion="polite" style={styles.notice}>{notice}</Text> : null}
      {!plan ? <ScreenState loading={loading} title={loading ? 'Cargando plano' : 'Plano no disponible'} message="Las posiciones y el fondo se comparten entre los dispositivos del restaurante." /> : null}
      <View testID="floor-plan-viewport" style={[styles.viewport, expanded && { flex: 1, minHeight: 160 }]} onLayout={(event) => setViewportWidth(event.nativeEvent.layout.width)}>
        {plan ? <ScrollView scrollEnabled={!dragging} style={expanded ? { flex: 1 } : { maxHeight: width < 720 ? 440 : 620 }} nestedScrollEnabled>
          <ScrollView horizontal scrollEnabled={!dragging} nestedScrollEnabled contentContainerStyle={{ minWidth: viewportWidth }}>
            <View testID="floor-plan-extent" style={{ width: extentWidth * scale, height: extentHeight * scale, backgroundColor: colors.white }}>
              {displayedBackground && backgroundSize ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { overflow: 'hidden' }]}><Image source={{ uri: displayedBackground }} resizeMode={plan.fondo_ancho == null ? 'contain' : 'stretch'}
                accessibilityIgnoresInvertColors accessible={false}
                onError={() => setError('No se pudo mostrar la imagen. Recarga el plano para volver a intentarlo.')}
                style={{ position: 'absolute', left: (imageLeft - extentLeft) * scale,
                  top: (imageTop - extentTop) * scale, width: backgroundSize.width * scale, height: backgroundSize.height * scale }} /></View> : null}
              <View style={{ position: 'absolute', left: -extentLeft * scale, top: -extentTop * scale, width: plan.ancho * scale, height: plan.alto * scale }}>
              {plan.posiciones.map((position) => {
                const table = tableById.get(position.pk);
                if (!table) return null;
                return <FloorPlanTable key={position.pk} position={position} capacity={table.capacidad} number={table.id} scale={scale}
                  canvasWidth={plan.ancho} canvasHeight={plan.alto}
                  editing={editing} selected={selected === position.pk} selectedChair={selected === position.pk ? selectedChair : null}
                  disabled={saving || importing} occupiedSeats={table.ocupada_en_hora_consultada ? table.sillas_ocupadas ?? 0 : 0}
                  onSelect={() => { setSelected(position.pk); setSelectedChair(null); setAngleInput(null); }}
                  onSelectChair={(id) => { setSelected(position.pk); setSelectedChair(id); setAngleInput(null); }}
                  onDraggingChange={setDragging}
                  onRotate={(angle) => { setAngleInput(null); setDraft((current) => current ? rotateFloorTable(current, position.pk, table.capacidad, angle) : current); }}
                  onMoveChair={(id, x, y) => setDraft((current) => current ? moveFloorChair(current, position.pk, table.capacidad, id, x, y) : current)}
                  onMove={(x, y) => setDraft((current) => current ? moveFloorTable(current, position.pk, table.capacidad, x, y) : current)}>
                  {renderTable(table, position.rotacion ?? 0)}
                </FloorPlanTable>;
              })}
              </View>
            </View>
          </ScrollView>
        </ScrollView> : null}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  editorControls: { gap: spacing.sm, padding: spacing.sm, borderWidth: 1, borderColor: colors.line, borderRadius: radius.md },
  angleInput: { minWidth: 70, minHeight: 44, paddingHorizontal: 10, borderWidth: 1, borderColor: colors.line, borderRadius: radius.sm, color: colors.ink },
  container: { gap: spacing.md },
  toolbar: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: spacing.sm },
  actions: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: spacing.xs },
  viewport: { borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, overflow: 'hidden', backgroundColor: colors.white },
  instructions: { fontFamily: typography.fontFamily, color: colors.inkSecondary, fontSize: 13, lineHeight: 19 },
  zoom: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 12, minWidth: 40, textAlign: 'center' },
  notice: { color: colors.success, fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '700' },
  error: { gap: spacing.sm, alignItems: 'flex-start' },
});
