import { Redirect, useLocalSearchParams } from 'expo-router';

export default function LegacyRequestRoute() {
  const { id } = useLocalSearchParams<{ id?: string }>();
  return <Redirect href={{ pathname: '/reserva', params: { id, from: 'notificaciones' } }} />;
}
