import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';

import * as ImagePicker from 'expo-image-picker';
import { AvatarCropperModal } from '@/components/ui/avatar-cropper';
import { useAuth } from '@/auth/auth-context';
import { AppShell } from '@/components/app-shell';
import { CalloutBanner, Field, PrimaryButton, SectionCard } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { disablePush, enablePush, getPushDeviceState } from '@/lib/push';
import { colors, radius, shadows, spacing, typography } from '@/theme/tokens';

export default function AccountScreen() {
  const { user, restaurant, logout, updateUserAvatar } = useAuth();
  const [showPasswordForm, setShowPasswordForm] = useState(false);
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [repeat, setRepeat] = useState('');
  const [message, setMessage] = useState('');
  const [saving, setSaving] = useState(false);
  const avatarUri = user?.avatar_base64;
  const [cropImageUri, setCropImageUri] = useState<string | null>(null);
  const [cropImageDims, setCropImageDims] = useState({ width: 0, height: 0 });
  const [pushEnabled, setPushEnabled] = useState(false);
  const [pushBusy, setPushBusy] = useState(false);
  const [pushMessage, setPushMessage] = useState('');

  useEffect(() => {
    if (user?.service_mode !== 'complete') return;
    getPushDeviceState()
      .then((state) => setPushEnabled(state.enabled))
      .catch(() => setPushMessage('No se pudo consultar el estado de las notificaciones.'));
  }, [user?.service_mode]);

  async function togglePush() {
    setPushBusy(true);
    setPushMessage('');
    try {
      if (pushEnabled) {
        setPushMessage(await disablePush());
        setPushEnabled(false);
      } else {
        setPushMessage(await enablePush());
        setPushEnabled(true);
      }
    } catch (reason) {
      setPushMessage(reason instanceof Error ? reason.message : 'No se pudo actualizar la configuración.');
    } finally {
      setPushBusy(false);
    }
  }

  async function pickImage() {
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsEditing: false,
      quality: 1,
    });

    if (!result.canceled && result.assets[0]) {
      const asset = result.assets[0];
      setCropImageUri(asset.uri);
      setCropImageDims({ width: asset.width, height: asset.height });
    }
  }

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
    <AppShell title="Cuenta">
      <View style={styles.layout}>
        <SectionCard>
          <View style={styles.profileRow}>
            <Pressable
              onPress={pickImage}
              style={({ pressed }) => [styles.avatarWrap, pressed && styles.pressed]}
              accessibilityRole="button"
              accessibilityLabel="Cambiar foto de perfil"
            >
              {avatarUri ? (
                <Image source={{ uri: avatarUri }} style={styles.avatarImage} />
              ) : (
                <Text style={styles.avatarInitial}>{user?.username?.charAt(0).toUpperCase() || 'A'}</Text>
              )}
              <View style={styles.avatarEditOverlay}>
                <MaterialCommunityIcons name="camera-plus" size={14} color={colors.white} />
              </View>
            </Pressable>
            <View style={styles.profileInfo}>
              <Text style={styles.restaurantName}>
                {restaurant.name}{restaurant.location ? ` · ${restaurant.location}` : ''}
              </Text>
              <Text style={styles.profileUsername}>Usuario: @{user?.username || 'sin sesión'}</Text>
            </View>
          </View>
        </SectionCard>

        {user?.service_mode === 'complete' ? (
          <SectionCard title="Avisos de solicitudes">
            <View style={styles.pushRow}>
              <View style={styles.pushIcon}>
                <MaterialCommunityIcons name={pushEnabled ? 'bell-check' : 'bell-outline'} size={24} color={colors.primary} />
              </View>
              <View style={styles.pushCopy}>
                <Text style={styles.sessionTitle}>{pushEnabled ? 'Notificaciones activas' : 'Notificaciones pausadas'}</Text>
                <Text style={styles.sessionSubtitle}>Las solicitudes seguirán disponibles en la bandeja.</Text>
              </View>
              <PrimaryButton
                label={pushEnabled ? 'Pausar' : 'Activar'}
                tone={pushEnabled ? 'quiet' : 'primary'}
                onPress={togglePush}
                loading={pushBusy}
                size="sm"
              />
            </View>
            {pushMessage ? <CalloutBanner title={pushMessage} tone={pushEnabled ? 'success' : 'info'} /> : null}
          </SectionCard>
        ) : null}

        {user?.service_mode === 'integrated' ? (
          <CalloutBanner
            title="Reservas gestionadas en CoverManager"
            message="La disponibilidad, agenda, modificaciones y cancelaciones se administran en CoverManager. Alchify mantiene aquí la cuenta y la configuración del asistente."
            tone="info"
          />
        ) : null}

        <SectionCard title="Plan y consumo">
          <View style={styles.accountLinks}>
            <AccountLink
              icon="wallet-membership"
              title="Mi Plan"
              subtitle="Plan, servicios y restaurantes incluidos"
              onPress={() => router.push('/mi-plan' as any)}
            />
            <View style={styles.accountLinkDivider} />
            <AccountLink
              icon="chart-donut"
              title="Consumo"
              subtitle="Uso y estimación del ciclo actual"
              onPress={() => router.push('/consumo' as any)}
            />
          </View>
        </SectionCard>

        <View style={styles.accessGroup}>
          <View style={styles.accessRow}>
            <View style={styles.accessLabel}>
              <MaterialCommunityIcons name="shield-lock-outline" size={20} color={colors.primary} />
              <Text style={styles.accessTitle}>Seguridad</Text>
            </View>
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
          </View>
          {showPasswordForm ? (
            <View style={styles.passwordForm}>
              <CalloutBanner
                tone="warning"
                title="Aviso de seguridad"
                message="Al cambiar la contraseña se cerrarán las sesiones del equipo."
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
          ) : null}

          <View style={styles.accessDivider} />
          <View style={styles.accessRow}>
            <View style={styles.accessLabel}>
              <MaterialCommunityIcons name="logout" size={20} color={colors.inkSecondary} />
              <Text style={styles.accessTitle}>Sesión</Text>
            </View>
            <PrimaryButton
              label="Cerrar sesión"
              icon="logout"
              tone="quiet"
              onPress={logout}
              size="md"
            />
          </View>
        </View>
      </View>

      {cropImageUri ? (
        <AvatarCropperModal
          visible={!!cropImageUri}
          imageUri={cropImageUri}
          originalWidth={cropImageDims.width}
          originalHeight={cropImageDims.height}
          onCancel={() => setCropImageUri(null)}
          onSave={(uri) => {
            updateUserAvatar(uri);
            setCropImageUri(null);
          }}
        />
      ) : null}
    </AppShell>
  );
}

function AccountLink({
  icon,
  title,
  subtitle,
  onPress,
}: {
  icon: keyof typeof MaterialCommunityIcons.glyphMap;
  title: string;
  subtitle: string;
  onPress: () => void;
}) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="link"
      accessibilityLabel={`${title}. ${subtitle}`}
      style={({ pressed }) => [styles.accountLink, pressed && styles.accountLinkPressed]}
    >
      <View style={styles.accountLinkIcon}>
        <MaterialCommunityIcons name={icon} size={22} color={colors.primary} />
      </View>
      <View style={styles.accountLinkCopy}>
        <Text style={styles.accountLinkTitle}>{title}</Text>
        <Text style={styles.accountLinkSubtitle}>{subtitle}</Text>
      </View>
      <MaterialCommunityIcons name="chevron-right" size={22} color={colors.muted} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  pressed: { opacity: 0.75 },
  layout: { gap: spacing.md, maxWidth: 880 },
  pushRow: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: spacing.md },
  pushIcon: { width: 48, height: 48, borderRadius: radius.md, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center' },
  pushCopy: { flex: 1, minWidth: 220, gap: spacing.xs },
  accountLinks: { marginHorizontal: -spacing.lg, marginVertical: -spacing.sm },
  accountLink: { minHeight: 72, flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingHorizontal: spacing.lg, paddingVertical: spacing.md },
  accountLinkPressed: { backgroundColor: colors.surfaceSubtle },
  accountLinkIcon: { width: 44, height: 44, borderRadius: radius.md, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center' },
  accountLinkCopy: { flex: 1, gap: 2 },
  accountLinkTitle: { fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 21, fontWeight: '800', color: colors.ink },
  accountLinkSubtitle: { fontFamily: typography.fontFamily, fontSize: 13, lineHeight: 18, color: colors.muted },
  accountLinkDivider: { height: 1, backgroundColor: colors.lineSubtle, marginLeft: spacing.lg + 44 + spacing.md },
  profileRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.lg, paddingVertical: spacing.xs },
  avatarWrap: { width: 56, height: 56, borderRadius: 28, backgroundColor: colors.primary, alignItems: 'center', justifyContent: 'center', ...shadows.sm },
  avatarInitial: { fontFamily: typography.brandFontFamily, fontSize: 26, fontWeight: '900', color: colors.white },
  avatarImage: { width: '100%', height: '100%', borderRadius: 28 },
  avatarEditOverlay: { position: 'absolute', bottom: -4, right: -4, backgroundColor: colors.ink, borderRadius: 12, width: 24, height: 24, alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: colors.surface },
  profileInfo: { flex: 1, gap: 3 },
  restaurantName: { fontFamily: typography.fontFamily, fontSize: 18, fontWeight: '800', color: colors.ink },
  profileUsername: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.muted },
  toggleFormBtn: { flexDirection: 'row', alignItems: 'center', gap: 4, paddingVertical: spacing.xs, paddingHorizontal: spacing.sm, backgroundColor: colors.surfaceSubtle, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.line },
  toggleFormText: { fontFamily: typography.fontFamily, fontSize: 13, fontWeight: '700', color: colors.primary },
  passwordForm: { gap: spacing.md, padding: spacing.lg, borderTopWidth: 1, borderTopColor: colors.lineSubtle },
  accessGroup: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: radius.lg, overflow: 'hidden' },
  accessRow: { minHeight: 68, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.md, paddingHorizontal: spacing.lg, paddingVertical: spacing.sm },
  accessLabel: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  accessTitle: { fontFamily: typography.fontFamily, fontSize: 16, fontWeight: '800', color: colors.ink },
  accessDivider: { height: 1, backgroundColor: colors.lineSubtle, marginLeft: spacing.lg },
  sessionTitle: { fontFamily: typography.fontFamily, fontSize: 14, fontWeight: '700', color: colors.ink },
  sessionSubtitle: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.muted, marginTop: 2, lineHeight: 18 },
});
