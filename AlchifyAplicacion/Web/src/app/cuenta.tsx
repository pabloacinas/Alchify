import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useAuth } from '@/auth/auth-context';
import { AppShell } from '@/components/app-shell';
import { CalloutBanner, Field, PrimaryButton, SectionCard } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { colors, radius, shadows, spacing, touchTarget, typography } from '@/theme/tokens';

export default function AccountScreen() {
  const { user, logout } = useAuth();
  const [showPasswordForm, setShowPasswordForm] = useState(false);
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [repeat, setRepeat] = useState('');
  const [message, setMessage] = useState('');
  const [saving, setSaving] = useState(false);

  async function changePassword() {
    if (next.length < 10) {
      setMessage('La nueva contraseña debe tener al menos 10 caracteres.');
      return;
    }
    if (next !== repeat) {
      setMessage('Las contraseñas nuevas no coinciden.');
      return;
    }
    setSaving(true);
    setMessage('');
    try {
      await api.changePassword(current, next);
      await logout();
    } catch (reason) {
      setMessage(reason instanceof ApiError ? reason.message : 'No se pudo cambiar la contraseña.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <AppShell title="Cuenta" subtitle="Restaurante y seguridad de acceso">
      <View style={styles.layout}>
        {/* 1. Restaurant Profile Card */}
        <SectionCard>
          <View style={styles.profileRow}>
            <View style={styles.avatarWrap}>
              <Text style={styles.avatarInitial}>A</Text>
            </View>
            <View style={styles.profileInfo}>
              <Text style={styles.restaurantName}>Alchi Burger</Text>
              <Text style={styles.profileUsername}>Usuario: @{user?.username || 'alchiburger'}</Text>
            </View>
          </View>
        </SectionCard>

        {/* 2. Security / Change Password (Collapsible) */}
        <SectionCard
          title="Seguridad"
          subtitle="Contraseña de acceso compartido"
          action={
            <Pressable
              onPress={() => setShowPasswordForm(!showPasswordForm)}
              style={({ pressed }) => [styles.toggleFormBtn, pressed && styles.pressed]}
              accessibilityRole="button"
              accessibilityLabel={showPasswordForm ? 'Ocultar cambio de contraseña' : 'Abrir cambio de contraseña'}
            >
              <Text style={styles.toggleFormText}>
                {showPasswordForm ? 'Cancelar' : 'Cambiar contraseña'}
              </Text>
              <MaterialCommunityIcons
                name={showPasswordForm ? 'chevron-up' : 'chevron-down'}
                size={18}
                color={colors.primary}
              />
            </Pressable>
          }
        >
          {showPasswordForm ? (
            <View style={styles.passwordForm}>
              <CalloutBanner
                tone="warning"
                title="Aviso de seguridad"
                message="Al actualizar la contraseña se cerrarán las sesiones de todos los dispositivos del equipo."
                icon="shield-alert-outline"
              />

              <Field
                label="Contraseña actual"
                placeholder="Introduce la contraseña actual"
                value={current}
                onChangeText={setCurrent}
                secureTextEntry
                icon="lock-outline"
              />

              <Field
                label="Nueva contraseña (mínimo 10 caracteres)"
                placeholder="Introduce la nueva contraseña"
                value={next}
                onChangeText={setNext}
                secureTextEntry
                icon="lock-plus-outline"
              />

              <Field
                label="Repetir nueva contraseña"
                placeholder="Confirma la nueva contraseña"
                value={repeat}
                onChangeText={setRepeat}
                secureTextEntry
                icon="lock-check-outline"
              />

              {message ? <CalloutBanner tone="danger" title={message} /> : null}

              <PrimaryButton
                label={saving ? 'Actualizando contraseña…' : 'Actualizar contraseña'}
                icon="check"
                onPress={changePassword}
                disabled={saving || !current || !next || !repeat}
                loading={saving}
                style={{ marginTop: spacing.xs }}
              />
            </View>
          ) : (
            <Text style={styles.securitySummaryText}>
              Gestiona la clave de acceso de sala. Recuerda cambiarla si hay rotación de personal.
            </Text>
          )}
        </SectionCard>

        {/* 3. Session / Logout Card */}
        <SectionCard title="Sesión">
          <View style={styles.sessionRow}>
            <View style={{ flex: 1 }}>
              <Text style={styles.sessionTitle}>Cerrar sesión</Text>
              <Text style={styles.sessionSubtitle}>
                Cierra la sesión al terminar el turno de sala.
              </Text>
            </View>
            <PrimaryButton
              label="Cerrar sesión"
              icon="logout"
              tone="quiet"
              onPress={logout}
              size="md"
            />
          </View>
        </SectionCard>
      </View>
    </AppShell>
  );
}

// ==========================================
// STYLES
// ==========================================

const styles = StyleSheet.create({
  pressed: {
    opacity: 0.75,
  },
  layout: {
    gap: spacing.md,
    maxWidth: 880,
  },

  // 1. Profile Row
  profileRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.lg,
    paddingVertical: spacing.xs,
  },
  avatarWrap: {
    width: 56,
    height: 56,
    borderRadius: radius.md,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    ...shadows.sm,
  },
  avatarInitial: {
    fontFamily: typography.brandFontFamily,
    fontSize: 26,
    fontWeight: '900',
    color: colors.white,
  },
  profileInfo: {
    flex: 1,
    gap: 3,
  },
  restaurantName: {
    fontFamily: typography.fontFamily,
    fontSize: 18,
    fontWeight: '800',
    color: colors.ink,
  },
  profileUsername: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.muted,
  },

  // 2. Security Section
  toggleFormBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingVertical: spacing.xs,
    paddingHorizontal: spacing.sm,
    backgroundColor: colors.surfaceSubtle,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.line,
  },
  toggleFormText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '700',
    color: colors.primary,
  },
  passwordForm: {
    gap: spacing.md,
    paddingTop: spacing.xs,
  },
  securitySummaryText: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    lineHeight: 19,
    color: colors.muted,
  },

  // 3. Session Section
  sessionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.lg,
    flexWrap: 'wrap',
  },
  sessionTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '700',
    color: colors.ink,
  },
  sessionSubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.muted,
    marginTop: 2,
    lineHeight: 18,
  },
});
