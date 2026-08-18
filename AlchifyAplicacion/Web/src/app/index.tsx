import { View } from 'react-native';

import { ScreenState } from '@/components/ui';
import { colors } from '@/theme/tokens';

export default function Index() {
  return <View style={{ flex: 1, backgroundColor: colors.ivory }}><ScreenState loading title="Abriendo Alchify" message="Comprobando la sesión del restaurante." /></View>;
}

