import { StyleSheet, Text, View } from 'react-native';
import { colors, radius, spacing, typography } from '@/theme/tokens';

export function ObservationsNotice({ value, compact = false }: { value: unknown; compact?: boolean }) {
  if (typeof value !== 'string' || !value.trim()) return null;
  return (
    <View style={styles.notice}>
      <Text style={styles.title}>⚠️ CON OBSERVACIONES</Text>
      <Text style={styles.body} numberOfLines={compact ? 2 : undefined}>{value.trim()}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  notice: { backgroundColor: colors.warningBg, borderColor: colors.warningBorder, borderWidth: 1, borderRadius: radius.sm, padding: spacing.sm, marginVertical: spacing.sm },
  title: { ...typography.badge, color: colors.warning },
  body: { ...typography.caption, color: colors.ink, marginTop: spacing.xs },
});
