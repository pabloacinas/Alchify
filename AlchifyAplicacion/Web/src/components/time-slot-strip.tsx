import { useEffect, useRef, useState, type ReactNode } from 'react';
import { AppState, Platform, Pressable, ScrollView, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { isReservationTimeInPast } from '@/lib/dates';
import { colors } from '@/theme/tokens';

export function useFutureTimeSlots(slots: string[], date: string, timezone?: string) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const refresh = () => setNow(Date.now());
    const timer = setInterval(refresh, 30_000);
    const subscription = AppState.addEventListener('change', (state) => { if (state === 'active') refresh(); });
    if (Platform.OS === 'web') window.addEventListener('focus', refresh);
    return () => {
      clearInterval(timer); subscription.remove();
      if (Platform.OS === 'web') window.removeEventListener('focus', refresh);
    };
  }, []);
  return slots.filter((slot) => !isReservationTimeInPast(date, slot, new Date(now), timezone));
}

export function TimeSlotStrip({ children, resetKey, contentContainerStyle }: {
  children: ReactNode; resetKey: string; contentContainerStyle?: StyleProp<ViewStyle>;
}) {
  const scroll = useRef<ScrollView>(null);
  const metrics = useRef({ x: 0, width: 0, content: 0 });
  const [edges, setEdges] = useState({ left: false, right: false });
  const update = () => {
    const { x, width, content } = metrics.current;
    setEdges({ left: x > 1, right: x + width < content - 1 });
  };
  useEffect(() => {
    metrics.current.x = 0;
    scroll.current?.scrollTo({ x: 0, animated: false });
    setEdges({ left: false, right: metrics.current.content > metrics.current.width + 1 });
  }, [resetKey]);
  const move = (direction: number) => {
    const data = metrics.current;
    data.x = Math.max(0, Math.min(Math.max(0, data.content - data.width), data.x + direction * Math.max(100, data.width * 0.75)));
    scroll.current?.scrollTo({ x: data.x, animated: true }); update();
  };
  return <View style={styles.row}>
    <Pressable accessibilityRole="button" accessibilityLabel="Ver horarios anteriores" disabled={!edges.left}
      onPress={() => move(-1)} style={[styles.arrow, !edges.left && styles.disabled]}><Text style={styles.symbol}>‹</Text></Pressable>
    <ScrollView ref={scroll} horizontal showsHorizontalScrollIndicator={false} style={styles.scroll} contentContainerStyle={contentContainerStyle}
      onLayout={(event) => { metrics.current.width = event.nativeEvent.layout.width; update(); }}
      onContentSizeChange={(width) => { metrics.current.content = width; update(); }} scrollEventThrottle={16}
      onScroll={(event) => { metrics.current.x = event.nativeEvent.contentOffset.x; update(); }}>
      {children}
    </ScrollView>
    <Pressable accessibilityRole="button" accessibilityLabel="Ver horarios siguientes" disabled={!edges.right}
      onPress={() => move(1)} style={[styles.arrow, !edges.right && styles.disabled]}><Text style={styles.symbol}>›</Text></Pressable>
  </View>;
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 4, minWidth: 0 },
  scroll: { flex: 1, minWidth: 0 },
  arrow: { width: 30, minHeight: 44, justifyContent: 'center', alignItems: 'center' },
  symbol: { fontSize: 24, color: colors.ink },
  disabled: { opacity: 0.3 },
});
