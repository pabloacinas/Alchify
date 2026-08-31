import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import {
  Image,
  KeyboardAvoidingView,
  Platform,
  StyleSheet,
  Text,
  View,
  useWindowDimensions,
} from 'react-native';

import { useAuth } from '@/auth/auth-context';
import { BrandLogo } from '@/components/app-shell';
import { CalloutBanner, Field, PrimaryButton } from '@/components/ui';
import { ApiError } from '@/lib/api';
import { colors, radius, shadows, spacing, typography } from '@/theme/tokens';

export default function LoginScreen() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const { login } = useAuth();
  const router = useRouter();
  const params = useLocalSearchParams<{ next?: string }>();
  const { width } = useWindowDimensions();
  const isWide = width >= 860;

  async function submit() {
    setError('');
    setSubmitting(true);
    try {
      const user = await login(username, password);
      router.replace((user.service_mode === 'basic' ? '/solicitudes' : params.next || '/agenda') as '/agenda');
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'No se puede conectar con el servidor de Alchify.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <KeyboardAvoidingView
      style={styles.root}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <View style={[styles.container, isWide && styles.containerWide]}>
        {/* Left / Brand Editorial Panel (Desktop only) */}
        {isWide ? (
          <View style={styles.brandSide}>
            <Image
              source={require('@/../assets/images/alchify_login_ambiance.jpg')}
              style={styles.brandImage}
              resizeMode="cover"
            />
            <View style={styles.brandOverlay} />
            <View style={styles.brandContent}>
              <View style={styles.brandLogoWrap}>
                <BrandLogo size={42} textVariant="light" />
                <Text style={styles.brandTagline}>La sala, en orden.</Text>
              </View>
              <View style={styles.brandFooter}>
                <Text style={styles.brandQuote}>
                  Gestión operativa de reservas, disponibilidad y mesas en tiempo real.
                </Text>
              </View>
            </View>
          </View>
        ) : null}

        {/* Right / Form Panel */}
        <View style={[styles.formSide, isWide && styles.formSideWide]}>
          <View style={styles.formCard}>
            {/* Header / Logo for Mobile only */}
            {!isWide ? (
              <View style={styles.mobileBrandHeader}>
                <BrandLogo size={36} textVariant="dark" />
                <Text style={styles.formTagline}>La sala, en orden.</Text>
              </View>
            ) : null}

            <View style={styles.formHeader}>
              <Text style={styles.formTitle}>Acceso de sala</Text>
              <Text style={styles.formSubtitle}>
                Introduce las credenciales de tu restaurante para comenzar el servicio.
              </Text>
            </View>

            {error ? (
              <CalloutBanner
                tone="danger"
                title={error}
                icon="alert-circle-outline"
              />
            ) : null}

            <View style={styles.fields}>
              <Field
                label="Usuario"
                placeholder="Nombre de usuario"
                value={username}
                onChangeText={setUsername}
                autoCapitalize="none"
                autoComplete="username"
                icon="account-outline"
                onClear={() => setUsername('')}
              />

              <Field
                label="Contraseña"
                placeholder="Contraseña del restaurante"
                value={password}
                onChangeText={setPassword}
                secureTextEntry
                autoComplete="current-password"
                icon="lock-outline"
                onSubmitEditing={submit}
              />

              <PrimaryButton
                label={submitting ? 'Iniciando sesión…' : 'Acceder a la sala'}
                icon="arrow-right"
                size="lg"
                onPress={submit}
                disabled={submitting || !username.trim() || !password.trim()}
                loading={submitting}
                style={styles.submitBtn}
              />
            </View>

            <View style={styles.formFooter}>
              <MaterialCommunityIcons name="shield-check-outline" size={16} color={colors.muted} />
              <Text style={styles.footerHelpText}>Acceso seguro para el personal de sala</Text>
            </View>
          </View>
        </View>
      </View>
    </KeyboardAvoidingView>
  );
}

// ==========================================
// STYLES
// ==========================================

const styles = StyleSheet.create({
  root: {
    flex: 1,
    minHeight: '100%',
    backgroundColor: colors.backgroundDark,
    alignItems: 'center',
    justifyContent: 'center',
  },
  container: {
    width: '100%',
    flex: 1,
    flexDirection: 'row',
  },
  containerWide: {
    maxWidth: 1080,
    maxHeight: 680,
    borderRadius: radius.xl,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: colors.borderDark,
    ...shadows.lg,
    margin: spacing.xl,
  },

  // Brand Left Side (Desktop)
  brandSide: {
    flex: 1.1,
    position: 'relative',
    backgroundColor: colors.charcoal,
    overflow: 'hidden',
  },
  brandImage: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    width: '100%',
    height: '100%',
  },
  brandOverlay: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: 'rgba(23, 21, 19, 0.65)',
  },
  brandContent: {
    flex: 1,
    padding: spacing.xxl,
    justifyContent: 'space-between',
    zIndex: 1,
  },
  brandLogoWrap: {
    gap: spacing.xs,
  },
  brandTagline: {
    fontFamily: typography.fontFamily,
    color: colors.primary,
    fontSize: 16,
    fontWeight: '700',
    marginTop: 4,
  },
  brandFooter: {
    gap: spacing.sm,
  },
  brandQuote: {
    fontFamily: typography.fontFamily,
    color: '#E0D8CE',
    fontSize: 15,
    lineHeight: 22,
    maxWidth: 380,
  },

  // Form Right Side
  formSide: {
    flex: 1,
    backgroundColor: colors.background,
    justifyContent: 'center',
    alignItems: 'center',
    padding: spacing.xl,
  },
  formSideWide: {
    padding: spacing.xxxl,
  },
  formCard: {
    width: '100%',
    maxWidth: 400,
    gap: spacing.lg,
  },
  mobileBrandHeader: {
    alignItems: 'center',
    gap: 4,
    marginBottom: spacing.xs,
  },
  formTagline: {
    fontFamily: typography.fontFamily,
    color: colors.primary,
    fontSize: 14,
    fontWeight: '700',
  },
  formHeader: {
    gap: 4,
  },
  formTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 22,
    fontWeight: '800',
    color: colors.ink,
    letterSpacing: -0.4,
  },
  formSubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    lineHeight: 20,
    color: colors.muted,
  },
  fields: {
    gap: spacing.md,
  },
  submitBtn: {
    marginTop: spacing.xs,
  },
  formFooter: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    marginTop: spacing.sm,
  },
  footerHelpText: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
  },
});
