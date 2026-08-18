import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { useAuth } from '@/auth/auth-context';
import { AppShell } from '@/components/app-shell';
import { Field, PrimaryButton } from '@/components/ui';
import { ApiError, api } from '@/lib/api';
import { colors, spacing } from '@/theme/tokens';

export default function AccountScreen() {
  const { user, logout } = useAuth();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [repeat, setRepeat] = useState('');
  const [message, setMessage] = useState('');
  const [saving, setSaving] = useState(false);

  async function changePassword() {
    if (next.length < 10) { setMessage('La nueva contraseña debe tener al menos 10 caracteres.'); return; }
    if (next !== repeat) { setMessage('Las contraseñas nuevas no coinciden.'); return; }
    setSaving(true); setMessage('');
    try {
      await api.changePassword(current, next);
      await logout();
    } catch (reason) {
      setMessage(reason instanceof ApiError ? reason.message : 'No se pudo cambiar la contraseña.');
    } finally { setSaving(false); }
  }

  return (
    <AppShell title="Cuenta" subtitle="Acceso compartido del restaurante">
      <View style={styles.identity}><Text style={styles.initial}>A</Text><View><Text style={styles.username}>{user?.username}</Text><Text style={styles.muted}>Cuenta operativa · sesión de 12 horas</Text></View></View>
      <View style={styles.grid}>
        <View style={styles.section}>
          <Text style={styles.title}>Cambiar contraseña</Text>
          <Text style={styles.muted}>Al guardarla se cerrarán todas las sesiones del equipo.</Text>
          <Field label="Contraseña actual" value={current} onChangeText={setCurrent} secureTextEntry />
          <Field label="Nueva contraseña" value={next} onChangeText={setNext} secureTextEntry />
          <Field label="Repetir contraseña" value={repeat} onChangeText={setRepeat} secureTextEntry />
          {message ? <Text accessibilityRole="alert" style={styles.message}>{message}</Text> : null}
          <PrimaryButton label={saving ? 'Guardando…' : 'Cambiar contraseña'} onPress={changePassword} disabled={saving || !current || !next || !repeat} />
        </View>
        <View style={styles.section}>
          <Text style={styles.title}>Sesión</Text>
          <Text style={styles.muted}>Cierra la sesión cuando este dispositivo deje de estar atendido.</Text>
          <PrimaryButton label="Cerrar sesión" onPress={logout} tone="quiet" />
        </View>
      </View>
    </AppShell>
  );
}

const styles = StyleSheet.create({
  identity: { flexDirection: 'row', alignItems: 'center', gap: spacing.lg, borderTopWidth: 2, borderBottomWidth: 1, borderColor: colors.charcoal, paddingVertical: spacing.lg }, initial: { width: 52, height: 52, borderRadius: 26, backgroundColor: colors.copper, color: colors.white, textAlign: 'center', textAlignVertical: 'center', fontSize: 24, fontWeight: '900', lineHeight: 52 }, username: { color: colors.ink, fontSize: 18, fontWeight: '900' }, muted: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  grid: { flexDirection: 'row', gap: 48, flexWrap: 'wrap', marginTop: spacing.xxl }, section: { flex: 1, minWidth: 280, maxWidth: 520, gap: spacing.lg }, title: { color: colors.ink, fontSize: 21, fontWeight: '900' }, message: { color: colors.danger, fontWeight: '700' },
});
