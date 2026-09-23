import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useAuth } from '@/auth/auth-context';
import { AppShell } from '@/components/app-shell';
import { colors, spacing, typography } from '@/theme/tokens';

function LinkRow({ label, icon, href }: { label: string; icon: keyof typeof MaterialCommunityIcons.glyphMap; href: string }) {
  return <Pressable
    onPress={() => router.push(href as any)} accessibilityRole="link" accessibilityLabel={label}
    style={({ pressed }) => [styles.row, pressed && styles.pressed]}
  >
    <MaterialCommunityIcons name={icon} size={21} color={colors.primary} />
    <Text style={styles.rowLabel}>{label}</Text>
    <MaterialCommunityIcons name="chevron-right" size={20} color={colors.muted} />
  </Pressable>;
}

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return <View style={styles.group}><Text style={styles.groupTitle}>{title}</Text>{children}</View>;
}

export default function SettingsScreen() {
  const { user } = useAuth();
  return <AppShell title="Ajustes" subtitle="Información y herramientas de tu restaurante.">
    <View style={styles.layout}>
      <Group title="Restaurante"><LinkRow label="Configuración general" icon="storefront-outline" href="/ajustes-informacion?section=restaurant" /></Group>
      <Group title="Asistente"><LinkRow label="Teléfono de transferencia, voz y saludo" icon="phone-in-talk-outline" href="/ajustes-informacion?section=assistant" /></Group>
      {user?.service_mode !== 'basic' ? <Group title="Mesas"><LinkRow label="Gestionar mesas" icon="table-chair" href="/mesas-configuracion" /></Group> : null}
      <Group title="Documentos">
        <LinkRow label="Menú del día" icon="food-outline" href="/ajustes-menu" />
        <LinkRow label="Explorar documentos" icon="file-document-multiple-outline" href="/ajustes-documentos" />
        <LinkRow label="Añadir documento" icon="file-plus-outline" href="/ajustes-documento?new=1" />
      </Group>
      <Group title="Aplicación"><LinkRow label="Notificaciones" icon="bell-outline" href="/ajustes-notificaciones" /></Group>
    </View>
  </AppShell>;
}

const styles = StyleSheet.create({
  layout: { gap: spacing.xl, maxWidth: 880 },
  group: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: 12, overflow: 'hidden' },
  groupTitle: { paddingHorizontal: spacing.lg, paddingTop: spacing.md, paddingBottom: spacing.xs, fontFamily: typography.fontFamily, fontSize: 14, fontWeight: '800', color: colors.muted },
  row: { minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingHorizontal: spacing.lg, borderTopWidth: 1, borderTopColor: colors.lineSubtle },
  rowLabel: { flex: 1, fontFamily: typography.fontFamily, fontSize: 15, fontWeight: '700', color: colors.ink },
  pressed: { backgroundColor: colors.surfaceSubtle },
});
