import { useState } from 'react';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { KeyboardAvoidingView, Platform, StyleSheet, Text, View } from 'react-native';

import { useAuth } from '@/auth/auth-context';
import { Field, PrimaryButton } from '@/components/ui';
import { ApiError } from '@/lib/api';
import { colors, radius, spacing } from '@/theme/tokens';

export default function LoginScreen() {
  const [username, setUsername] = useState('alchiburger');
  const [password, setPassword] = useState('alchiburger');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const { login } = useAuth();
  const router = useRouter();
  const params = useLocalSearchParams<{ next?: string }>();

  async function submit() {
    setError('');
    setSubmitting(true);
    try {
      await login(username, password);
      router.replace((params.next || '/agenda') as '/agenda');
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se puede conectar con Alchify.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <KeyboardAvoidingView style={styles.root} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={styles.brand}>
        <Text style={styles.wordmark}>ALCHIFY</Text>
        <Text style={styles.brandCopy}>La sala, en orden.</Text>
      </View>
      <View style={styles.panel}>
        <Text style={styles.title}>Acceso del equipo</Text>
        <Text style={styles.subtitle}>Consulta y gestiona las reservas del restaurante.</Text>
        <View style={styles.form}>
          <Field label="Usuario" value={username} onChangeText={setUsername} autoCapitalize="none" autoComplete="username" />
          <Field label="Contraseña" value={password} onChangeText={setPassword} secureTextEntry autoComplete="current-password" onSubmitEditing={submit} />
          {error ? <Text accessibilityRole="alert" style={styles.error}>{error}</Text> : null}
          <PrimaryButton label={submitting ? 'Entrando…' : 'Entrar'} onPress={submit} disabled={submitting || !username || !password} />
        </View>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, minHeight: '100%', backgroundColor: colors.charcoal, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', padding: spacing.xl, gap: 72, flexWrap: 'wrap' },
  brand: { width: '100%', maxWidth: 360, gap: spacing.md },
  wordmark: { color: colors.ivory, fontSize: 42, fontWeight: '900', letterSpacing: 2 },
  brandCopy: { color: colors.copper, fontSize: 24, fontWeight: '700' },
  panel: { width: '100%', maxWidth: 440, backgroundColor: colors.ivory, borderRadius: radius.lg, padding: spacing.xxl },
  title: { color: colors.ink, fontSize: 28, fontWeight: '900' },
  subtitle: { color: colors.muted, fontSize: 15, lineHeight: 21, marginTop: spacing.sm },
  form: { gap: spacing.lg, marginTop: spacing.xl },
  error: { color: colors.danger, fontSize: 14, lineHeight: 20 },
});
