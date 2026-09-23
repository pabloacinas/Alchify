import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, PrimaryButton, ScreenState, SectionCard } from '@/components/ui';
import { disablePush, enablePush, getPushDeviceState } from '@/lib/push';

export default function NotificationSettingsScreen() {
  const [enabled, setEnabled] = useState(false);
  const [supported, setSupported] = useState(true);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  useFocusEffect(useCallback(() => {
    let active = true;
    getPushDeviceState().then((state) => { if (active) { setEnabled(state.enabled); setSupported(state.supported); } })
      .catch((reason) => { if (active) { setSupported(false); setMessage(reason instanceof Error ? reason.message : 'No se pudo consultar el estado.'); } })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []));
  async function toggle() {
    setBusy(true); setMessage('');
    try { setMessage(enabled ? await disablePush() : await enablePush()); setEnabled(!enabled); }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : 'No se pudo actualizar la configuración.'); }
    finally { setBusy(false); }
  }
  return <AppShell title="Notificaciones" backAction={() => router.navigate('/ajustes' as any)}>
    {loading ? <ScreenState loading title="Cargando notificaciones" message="Consultando este dispositivo." /> : null}
    {!loading ? <SectionCard title="Avisos en este dispositivo"><View style={{ gap: 16 }}>
      {message ? <CalloutBanner tone={enabled ? 'success' : 'info'} title={message} /> : null}
      <PrimaryButton label={!supported ? 'No disponible' : enabled ? 'Pausar notificaciones' : 'Activar notificaciones'} onPress={toggle} disabled={!supported || busy} loading={busy} icon="bell-outline" />
    </View></SectionCard> : null}
  </AppShell>;
}
