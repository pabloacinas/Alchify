import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, ScreenState, SectionCard } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, spacing, typography } from '@/theme/tokens';
import type { SettingsInfo } from '@/types/api';

function Value({ label, value }: { label: string; value: string }) {
  return <View style={styles.row}><Text style={styles.label}>{label}</Text><Text style={styles.value}>{value}</Text></View>;
}

export default function SettingsInformationScreen() {
  const { section } = useLocalSearchParams<{ section?: string }>();
  const assistant = section === 'assistant';
  const [data, setData] = useState<SettingsInfo | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    api.settings().then((result) => { if (active) setData(result); }).catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'No se pudieron cargar los ajustes.'); });
    return () => { active = false; };
  }, []);
  return <AppShell title={assistant ? 'Asistente' : 'Restaurante'} backAction={() => router.navigate('/ajustes' as any)}>
    {error ? <CalloutBanner tone="danger" title={error} /> : null}
    {!data && !error ? <ScreenState loading title="Cargando ajustes" message="Consultando la configuración actual." /> : null}
    {data ? <SectionCard title={assistant ? 'Configuración actual del asistente' : 'Configuración general'}>
      <View style={styles.list}>{assistant ? <>
        <Value label="Voz" value={data.assistant.voice} />
        <Value label="Saludo" value={data.assistant.greeting_mode === 'dynamic' ? 'Generado por voz' : 'Grabado'} />
        <Value label="Teléfono de transferencia" value={data.assistant.transfer_phone || 'Sin configurar'} />
        <Value label="Transferencia" value={data.assistant.transfer_enabled ? 'Activa' : 'Desactivada'} />
      </> : <>
        <Value label="Nombre" value={data.restaurant.name} />
        <Value label="Zona horaria" value={data.restaurant.timezone} />
        <Value label="Correo de contacto" value={data.restaurant.contact_email} />
        <Value label="Duración de reserva" value={`${data.restaurant.reservation_duration_minutes} min`} />
        <Value label="Máximo de personas" value={String(data.restaurant.max_party_size)} />
      </>}</View>
    </SectionCard> : null}
    <Text style={styles.note}>Estos datos se gestionan actualmente fuera de la aplicación.</Text>
  </AppShell>;
}

const styles = StyleSheet.create({
  list: { gap: spacing.md }, row: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.sm },
  label: { color: colors.muted, fontFamily: typography.fontFamily, fontSize: 14 },
  value: { color: colors.ink, fontFamily: typography.fontFamily, fontSize: 15, fontWeight: '700' },
  note: { marginTop: spacing.md, color: colors.muted, fontFamily: typography.fontFamily, fontSize: 13 },
});
