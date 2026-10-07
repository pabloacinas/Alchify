import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Alert, Platform, StyleSheet, Text, View } from 'react-native';
import Markdown from 'react-native-markdown-display';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, Field, PrimaryButton, ScreenState } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, spacing, typography } from '@/theme/tokens';
import type { ContextDocumentDetail } from '@/types/api';

export function documentFilename(name: string) {
  const stem = name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim()
    .replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 80);
  return stem ? `${stem}.txt` : '';
}

export default function DocumentEditorScreen() {
  const { id } = useLocalSearchParams<{ id?: string; new?: string }>();
  const documentId = id ? Number(id) : null;
  const [document, setDocument] = useState<ContextDocumentDetail | null>(null);
  const [name, setName] = useState('');
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(Boolean(documentId));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  useEffect(() => {
    if (!documentId) return;
    let active = true;
    api.document(documentId).then((item) => {
      if (!active) return;
      if (item.enabled && item.object_path === 'context/menu_del_dia.md') {
        router.replace('/ajustes-menu?from=documentos' as any);
        return;
      }
      setDocument(item); setName(item.name); setContent(item.content);
    }).catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'No se pudo abrir el documento.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [documentId]);

  async function save() {
    if (!content.trim() || (!document && !documentFilename(name))) {
      setError('Introduce un nombre y contenido para el documento.'); return;
    }
    setBusy(true); setError(''); setSuccess('');
    try {
      const result = document
        ? await api.updateDocument(document.id, content, document.version)
        : await api.createDocument(documentFilename(name), content);
      setDocument(result); setSuccess('Documento guardado. Se usará en las nuevas conversaciones.');
      if (!document) router.replace(`/ajustes-documento?id=${result.id}` as any);
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo guardar el documento.'); }
    finally { setBusy(false); }
  }

  function confirmDelete() {
    if (!document) return;
    const perform = async () => {
      setBusy(true); setError('');
      try { await api.deleteDocument(document.id, document.version); router.replace('/ajustes-documentos' as any); }
      catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo eliminar el documento.'); }
      finally { setBusy(false); }
    };
    if (Platform.OS === 'web') { if (globalThis.confirm(`¿Eliminar ${document.name}? Dejará de estar disponible para el asistente.`)) void perform(); }
    else Alert.alert('Eliminar documento', `¿Eliminar ${document.name}? Dejará de estar disponible para el asistente.`, [
      { text: 'Cancelar', style: 'cancel' }, { text: 'Eliminar', style: 'destructive', onPress: () => { void perform(); } },
    ]);
  }

  return <AppShell title={document ? document.name : 'Nuevo documento'} backAction={() => router.navigate('/ajustes-documentos' as any)}>
    {loading ? <ScreenState loading title="Abriendo documento" message="Leyendo su contenido." /> : null}
    {error ? <CalloutBanner tone="danger" title={error} /> : null}
    {success ? <CalloutBanner tone="success" title={success} /> : null}
    {!loading && (!documentId || document) ? <View style={styles.form}>
      {!document ? <Field label="Nombre" placeholder="Información sobre grupos" value={name} onChangeText={setName} /> : <Text style={styles.meta}>{document.object_path} · {document.content_type}</Text>}
      {document?.editable === false ? <View style={styles.preview}><Text style={styles.previewText}>{content || 'Este PDF no contiene texto extraíble.'}</Text></View>
        : <Field label="Contenido" placeholder="Escribe aquí la información…" value={content} onChangeText={setContent} multiline textAlignVertical="top" inputStyle={styles.multiline} />}
      {document?.object_path.toLowerCase().endsWith('.md') ? <View style={styles.preview}>
        <Text style={styles.previewTitle}>Vista previa de Markdown</Text>
        <Markdown style={markdownStyles}>{content || 'El documento aparecerá aquí mientras escribes.'}</Markdown>
      </View> : null}
      {document?.editable !== false ? <PrimaryButton label="Guardar" icon="content-save-outline" onPress={save} loading={busy} disabled={busy || !content.trim() || (!document && !documentFilename(name))} /> : null}
      {document ? <PrimaryButton label="Eliminar documento" icon="delete-outline" tone="danger" onPress={confirmDelete} disabled={busy} /> : null}
    </View> : null}
  </AppShell>;
}

const styles = StyleSheet.create({
  form: { maxWidth: 880, gap: spacing.lg }, meta: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 13 },
  multiline: { minHeight: 220, textAlignVertical: 'top' }, preview: { padding: spacing.lg, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: 10 },
  previewText: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 23 },
  previewTitle: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '800', marginBottom: spacing.md },
});

const markdownStyles = StyleSheet.create({
  body: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 23 },
  heading1: { color: colors.ink, fontSize: 26, fontWeight: '800', lineHeight: 32, marginTop: spacing.lg, marginBottom: spacing.sm },
  heading2: { color: colors.ink, fontSize: 21, fontWeight: '700', lineHeight: 28, marginTop: spacing.lg, marginBottom: spacing.sm },
  heading3: { color: colors.ink, fontSize: 18, fontWeight: '700', lineHeight: 24, marginTop: spacing.md, marginBottom: spacing.xs },
  paragraph: { marginBottom: spacing.md },
  bullet_list: { marginBottom: spacing.md },
  ordered_list: { marginBottom: spacing.md },
  blockquote: { backgroundColor: colors.surfaceSubtle, borderLeftWidth: 3, borderLeftColor: colors.primary, padding: spacing.md, marginVertical: spacing.md },
  code_inline: { backgroundColor: colors.surfaceSubtle, color: colors.ink },
  fence: { backgroundColor: colors.surfaceSubtle, padding: spacing.md, borderRadius: 8 },
  link: { color: colors.primary },
});
