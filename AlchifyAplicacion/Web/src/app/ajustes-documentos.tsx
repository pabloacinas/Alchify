import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, PrimaryButton, ScreenState } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, spacing, typography } from '@/theme/tokens';
import type { ContextDocument } from '@/types/api';

export default function DocumentsScreen() {
  const [documents, setDocuments] = useState<ContextDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  useFocusEffect(useCallback(() => {
    let active = true;
    setLoading(true);
    api.documents().then((items) => { if (active) setDocuments(items); }).catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'No se pudieron cargar los documentos.'); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []));
  return <AppShell title="Documentos" backAction={() => router.navigate('/ajustes' as any)} headerRight={<PrimaryButton label="Nuevo documento" icon="plus" size="sm" onPress={() => router.push('/ajustes-documento?new=1' as any)} />}>
    {error ? <CalloutBanner tone="danger" title={error} /> : null}
    {loading ? <ScreenState loading title="Cargando documentos" message="Consultando los recursos del restaurante." /> : null}
    {!loading && !error && documents.length === 0 ? <ScreenState title="Aún no hay documentos" message="Crea un documento de texto para compartirlo con el asistente." /> : null}
    <View style={styles.list}>{documents.map((item) => <Pressable
      key={item.id} onPress={() => router.push((item.enabled && item.object_path === 'context/menu_del_dia.md'
        ? '/ajustes-menu?from=documentos' : `/ajustes-documento?id=${item.id}`) as any)}
      accessibilityRole="link" accessibilityLabel={`Abrir ${item.name}`}
      style={({ pressed }) => [styles.row, pressed && styles.pressed]}
    >
      <MaterialCommunityIcons name={item.editable ? 'file-document-outline' : 'file-pdf-box'} size={24} color={colors.primary} />
      <View style={styles.copy}><Text style={styles.name}>{item.name}</Text><Text style={styles.meta}>Contexto del restaurante · {item.content_type}{item.enabled ? '' : ' · Inactivo'}</Text><Text style={styles.path}>{item.object_path}</Text></View>
      <MaterialCommunityIcons name="chevron-right" size={20} color={colors.muted} />
    </Pressable>)}</View>
  </AppShell>;
}

const styles = StyleSheet.create({
  list: { maxWidth: 880, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: 12, overflow: 'hidden' },
  row: { minHeight: 66, flexDirection: 'row', alignItems: 'center', gap: spacing.md, padding: spacing.md, borderBottomWidth: 1, borderBottomColor: colors.lineSubtle },
  copy: { flex: 1, gap: 3 }, name: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, fontWeight: '700' },
  meta: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 12 }, pressed: { backgroundColor: colors.surfaceSubtle },
  path: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 11 },
});
