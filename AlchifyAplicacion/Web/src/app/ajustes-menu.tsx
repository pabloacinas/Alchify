import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import * as ImagePicker from 'expo-image-picker';
import { useCallback, useRef, useState } from 'react';
import { Image, Platform, StyleSheet, Text, View } from 'react-native';
import Markdown from 'react-native-markdown-display';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, Field, PrimaryButton, ScreenState } from '@/components/ui';
import { api } from '@/lib/api';
import { prepareMenuPhoto, type MenuPhoto } from '@/lib/menu-photo';
import { colors, spacing, typography } from '@/theme/tokens';
import type { ContextDocumentDetail, MenuTranscription } from '@/types/api';

type Operation = '' | 'photo' | 'transcribe' | 'save';

export default function DailyMenuScreen() {
  const { from } = useLocalSearchParams<{ from?: string }>();
  const [document, setDocument] = useState<ContextDocumentDetail | null>(null);
  const [content, setContent] = useState('');
  const [photo, setPhoto] = useState<MenuPhoto | null>(null);
  const [transcription, setTranscription] = useState<MenuTranscription | null>(null);
  const [loading, setLoading] = useState(true);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState<Operation>('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const focused = useRef(false);
  const epoch = useRef(0);
  const busyRef = useRef(false);
  const loaded = useRef(false);
  const draft = useRef<string | null>(null);

  const load = useCallback(async () => {
    const current = epoch.current;
    setLoading(true); setError('');
    try {
      const item = await api.dailyMenu();
      if (!focused.current || epoch.current !== current) return;
      setDocument(item);
      setContent(draft.current ?? item?.content ?? '');
      loaded.current = true;
      setReady(true);
    } catch (reason) {
      if (focused.current && epoch.current === current) setError(reason instanceof Error ? reason.message : 'No se pudo abrir el menú del día.');
    } finally {
      if (focused.current && epoch.current === current) setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => {
    focused.current = true;
    epoch.current += 1;
    // Releer el documento al volver, sin sustituir un borrador pendiente ni su versión.
    if (!loaded.current || draft.current === null) void load();
    return () => { focused.current = false; epoch.current += 1; };
  }, [load]));

  async function perform(operation: Operation, action: (isCurrent: () => boolean) => Promise<void>) {
    if (busyRef.current) return;
    busyRef.current = true;
    const current = epoch.current;
    const isCurrent = () => focused.current && epoch.current === current;
    setBusy(operation); setError(''); setSuccess('');
    try { await action(isCurrent); }
    catch (reason) { if (isCurrent()) setError(reason instanceof Error ? reason.message : 'No se pudo completar la operación.'); }
    finally {
      busyRef.current = false;
      if (focused.current) {
        setBusy('');
        if (!loaded.current) void load();
      }
    }
  }

  function changeContent(value: string) {
    draft.current = value;
    setContent(value);
    setSuccess('');
  }

  async function pickPhoto(camera: boolean) {
    await perform('photo', async (isCurrent) => {
      if (camera && Platform.OS !== 'web') {
        const permission = await ImagePicker.requestCameraPermissionsAsync();
        if (!isCurrent()) return;
        if (!permission.granted) throw new Error('Permite el acceso a la cámara o utiliza Subir foto.');
      }
      // En web, el selector debe abrirse directamente desde la pulsación.
      const options: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], allowsEditing: false, quality: 1 };
      const result = await (camera ? ImagePicker.launchCameraAsync(options) : ImagePicker.launchImageLibraryAsync(options));
      if (!isCurrent() || result.canceled || !result.assets[0]) return;
      const prepared = await prepareMenuPhoto(result.assets[0]);
      if (isCurrent()) { setPhoto(prepared); setTranscription(null); }
    });
  }

  async function transcribe() {
    if (!photo) return;
    await perform('transcribe', async (isCurrent) => {
      const result = await api.transcribeDailyMenu(photo);
      if (isCurrent()) setTranscription(result);
    });
  }

  async function save() {
    if (!content.trim()) { setError('Escribe el menú antes de guardar.'); return; }
    await perform('save', async (isCurrent) => {
      const result = await api.saveDailyMenu(content, document?.version ?? null);
      if (!isCurrent()) { loaded.current = false; return; }
      setDocument(result);
      draft.current = null;
      setSuccess('Menú guardado. El asistente lo usará en las nuevas conversaciones.');
    });
  }

  const disabled = Boolean(busy) || loading;
  return <AppShell title="Menú del día" backAction={() => router.navigate((from === 'documentos' ? '/ajustes-documentos' : '/ajustes') as any)} subtitle="Revisa el menú actual o transcribe una foto y guarda los cambios.">
    {loading ? <ScreenState loading title="Cargando menú" message="Consultando el documento actual." /> : null}
    {error ? <CalloutBanner tone="danger" title={error} /> : null}
    {success ? <CalloutBanner tone="success" title={success} /> : null}
    {!loading && !ready ? <PrimaryButton label="Reintentar" onPress={() => { void load(); }} /> : null}
    {!loading && ready ? <View style={styles.layout}>
      <Text style={styles.help}>context/menu_del_dia.md</Text>
      <Field label="Contenido del menú" placeholder={'## Primeros\n- Fabada\n- Ensalada\n\nPrecio: 18 €'} value={content} onChangeText={changeContent} multiline editable={!busy} textAlignVertical="top" inputStyle={styles.multiline} maxLength={100_000} />
      <View style={styles.preview}>
        <Text style={styles.previewTitle}>Vista previa de Markdown</Text>
        <Markdown style={markdownStyles} onLinkPress={() => false}>{content || 'El menú aparecerá aquí.'}</Markdown>
      </View>
      <View style={styles.preview}>
        <Text style={styles.previewTitle}>Transcribir desde una foto</Text>
        <Text style={styles.help}>Fotografía el menú completo, con buena luz. Revisa los platos y precios antes de guardar.</Text>
        <View style={styles.actions}>
          <PrimaryButton label="Subir foto" icon="image-outline" onPress={() => { void pickPhoto(false); }} disabled={disabled} />
          <PrimaryButton label="Hacer foto" icon="camera-outline" onPress={() => { void pickPhoto(true); }} disabled={disabled} />
        </View>
        {busy === 'photo' ? <Text style={styles.help}>Preparando foto…</Text> : null}
        {photo ? <>
          <Image source={{ uri: photo.uri }} style={styles.photo} resizeMode="contain" accessibilityLabel="Foto del menú seleccionada" />
          <PrimaryButton label="Transcribir menú" icon="text-recognition" onPress={transcribe} loading={busy === 'transcribe'} disabled={disabled} />
        </> : null}
      </View>
      {transcription ? <View style={styles.preview}>
        <Text style={styles.previewTitle}>Texto extraído</Text>
        {transcription.warnings.map((warning, index) => <CalloutBanner key={index} tone="warning" title={warning} />)}
        <Markdown style={markdownStyles} onLinkPress={() => false}>{transcription.content}</Markdown>
        <PrimaryButton label="Usar este texto" onPress={() => { changeContent(transcription.content); setTranscription(null); }} disabled={disabled} />
        <Text style={styles.help}>Sustituye el texto del editor. El menú se publica al pulsar Guardar.</Text>
      </View> : null}
      <PrimaryButton label="Guardar" icon="content-save-outline" onPress={save} loading={busy === 'save'} disabled={disabled || !content.trim()} />
      {error ? <PrimaryButton label="Recargar menú conservando el borrador" onPress={() => { void load(); }} disabled={disabled} /> : null}
    </View> : null}
  </AppShell>;
}

const styles = StyleSheet.create({
  layout: { maxWidth: 880, gap: spacing.lg },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  multiline: { minHeight: 220, textAlignVertical: 'top' },
  photo: { width: '100%', height: 320 },
  preview: { padding: spacing.lg, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: 10, gap: spacing.sm },
  previewTitle: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '800' },
  help: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 14, lineHeight: 21 },
});

const markdownStyles = StyleSheet.create({
  body: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 23 },
  heading1: { fontSize: 24, lineHeight: 30 },
  heading2: { fontSize: 20, lineHeight: 26 },
});
