import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';

import { colors, radius, spacing, touchTarget } from '@/theme/tokens';

export function PrimaryButton({ label, onPress, disabled, tone = 'primary' }: {
  label: string; onPress: () => void; disabled?: boolean; tone?: 'primary' | 'danger' | 'quiet';
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: Boolean(disabled) }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        tone === 'quiet' && styles.buttonQuiet,
        tone === 'danger' && styles.buttonDanger,
        (pressed || disabled) && styles.buttonDim,
      ]}
    >
      <Text style={[styles.buttonText, tone === 'quiet' && styles.buttonQuietText]}>{label}</Text>
    </Pressable>
  );
}

export function Field({ label, error, ...props }: TextInputProps & { label: string; error?: string }) {
  return (
    <View style={styles.fieldWrap}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        placeholderTextColor={colors.muted}
        style={[styles.input, error && styles.inputError]}
        {...props}
      />
      {error ? <Text style={styles.errorText}>{error}</Text> : null}
    </View>
  );
}

export function ScreenState({ title, message, actionLabel, onAction, loading }: {
  title: string; message: string; actionLabel?: string; onAction?: () => void; loading?: boolean;
}) {
  return (
    <View style={styles.state} accessibilityRole={loading ? 'progressbar' : undefined}>
      {loading ? <ActivityIndicator color={colors.copper} size="large" /> : null}
      <Text style={styles.stateTitle}>{title}</Text>
      <Text style={styles.stateMessage}>{message}</Text>
      {actionLabel && onAction ? <PrimaryButton label={actionLabel} onPress={onAction} tone="quiet" /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  button: {
    minHeight: touchTarget,
    paddingHorizontal: spacing.xl,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.copper,
    borderRadius: radius.md,
  },
  buttonQuiet: { backgroundColor: 'transparent', borderWidth: 1, borderColor: colors.charcoal },
  buttonDanger: { backgroundColor: colors.danger },
  buttonDim: { opacity: 0.58 },
  buttonText: { color: colors.white, fontSize: 16, lineHeight: 21, fontWeight: '700' },
  buttonQuietText: { color: colors.charcoal },
  fieldWrap: { gap: spacing.sm },
  label: { color: colors.ink, fontSize: 14, fontWeight: '700' },
  input: {
    minHeight: touchTarget,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.paper,
    borderRadius: radius.md,
    paddingHorizontal: spacing.md,
    color: colors.ink,
    fontSize: 16,
  },
  inputError: { borderColor: colors.danger },
  errorText: { color: colors.danger, fontSize: 13 },
  state: { flex: 1, minHeight: 280, alignItems: 'center', justifyContent: 'center', gap: spacing.md, padding: spacing.xl },
  stateTitle: { color: colors.ink, fontSize: 20, fontWeight: '800', textAlign: 'center' },
  stateMessage: { color: colors.muted, fontSize: 15, lineHeight: 22, textAlign: 'center', maxWidth: 420 },
});
