import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, Field, PrimaryButton, ScreenState } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, spacing, typography } from '@/theme/tokens';
import type { ContextDocumentDetail } from '@/types/api';

const MENU_PATH = 'context/menu_del_dia.txt';

export default function DailyMenuScreen() {
  const [document, setDocument] = useState<ContextDocumentDetail | null>(null);
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  useFocusEffect(useCallback(() => {
    let active = true;
    setLoading(true); setError('');
    api.documents().then(async (items) => {
      const menu = items.find((item) => item.object_path === MENU_PATH);
      return menu ? api.document(menu.id) : null;
    }).then((item) => { if (active) { setDocument(item); setContent(item?.content || ''); } })
      .catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'No se pudo abrir el menú del día.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []));

  async function save() {
    if (!content.trim()) { setError('Escribe el menú antes de guardar.'); return; }
    setSaving(true); setError(''); setSuccess('');
    try {
      const result = document
        ? await api.updateDocument(document.id, content, document.version)
        : await api.createDocument('menu_del_dia.txt', content);
      setDocument(result);
      setSuccess('Menú guardado. El asistente lo usará en las nuevas conversaciones.');
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo guardar el menú.'); }
    finally { setSaving(false); }
  }

  return <AppShell title="Menú del día" backAction={() => router.navigate('/ajustes' as any)} subtitle="Se guarda como documento del restaurante.">
    {loading ? <ScreenState loading title="Cargando menú" message="Consultando el documento actual." /> : null}
    {error ? <CalloutBanner tone="danger" title={error} /> : null}
    {success ? <CalloutBanner tone="success" title={success} /> : null}
    {!loading ? <View style={styles.layout}>
      <Field label="Contenido" placeholder={'Primeros:\nFabada\nEnsalada\n\nPrecio: 18 €'} value={content} onChangeText={setContent} multiline textAlignVertical="top" inputStyle={styles.multiline} />
      <View style={styles.preview}><Text style={styles.previewTitle}>Vista previa</Text><Text style={styles.previewText}>{content || 'El menú aparecerá aquí.'}</Text></View>
      <PrimaryButton label="Guardar" icon="content-save-outline" onPress={save} loading={saving} disabled={saving || !content.trim()} />
    </View> : null}
  </AppShell>;
}

const styles = StyleSheet.create({
  layout: { maxWidth: 880, gap: spacing.lg }, multiline: { minHeight: 220, textAlignVertical: 'top' },
  preview: { padding: spacing.lg, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: 10, gap: spacing.sm },
  previewTitle: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '800' },
  previewText: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 23 },
});
