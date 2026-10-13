// @vitest-environment jsdom
import React from 'react';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ scrollTo: vi.fn() }));
vi.mock('react-native', async () => {
  const React = await import('react');
  return {
    Platform: { OS: 'web' }, AppState: { addEventListener: () => ({ remove: () => {} }) },
    StyleSheet: { create: (style: unknown) => style },
    View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
    Text: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
    Pressable: ({ accessibilityLabel, disabled, onPress, children }: { accessibilityLabel: string; disabled: boolean; onPress: () => void; children: React.ReactNode }) =>
      <button aria-label={accessibilityLabel} disabled={disabled} onClick={onPress}>{children}</button>,
    ScrollView: React.forwardRef(function TestScroll({ children, onLayout, onContentSizeChange }: {
      children: React.ReactNode; onLayout: (event: unknown) => void; onContentSizeChange: (width: number) => void;
    }, ref) {
      React.useImperativeHandle(ref, () => ({ scrollTo: mocks.scrollTo }));
      React.useEffect(() => {
        onLayout({ nativeEvent: { layout: { width: 180 } } }); onContentSizeChange(720);
      // Only simulate the initial measured layout.
      // eslint-disable-next-line react-hooks/exhaustive-deps
      }, []);
      return <div>{children}</div>;
    }),
  };
});
import { TimeSlotStrip, useFutureTimeSlots } from '../src/components/time-slot-strip';

function Slots({ date }: { date: string }) {
  const slots = useFutureTimeSlots(['13:45', '14:00', '14:15', '14:30', '15:00'], date, 'Europe/Madrid');
  return <div>{slots.map((slot) => <span key={slot}>{slot}</span>)}</div>;
}

afterEach(() => { cleanup(); vi.useRealTimers(); vi.clearAllMocks(); });
describe('available time navigation', () => {
  it('hides elapsed times in restaurant timezone, refreshes while open and retains future days', () => {
    vi.useFakeTimers(); vi.setSystemTime(new Date('2026-10-13T12:17:00Z'));
    const { rerender } = render(<Slots date="2026-10-13" />);
    expect(screen.queryByText('14:15')).toBeNull();
    expect(screen.getByText('14:30')).toBeTruthy();
    act(() => { vi.advanceTimersByTime(13 * 60_000); });
    expect(screen.queryByText('14:30')).toBeNull();
    expect(screen.getByText('15:00')).toBeTruthy();
    rerender(<Slots date="2026-10-14" />);
    expect(screen.getByText('13:45')).toBeTruthy();
    rerender(<Slots date="2026-10-12" />);
    expect(screen.queryByText('15:00')).toBeNull();
  });

  it('moves the strip using arrows, clamps the ends and resets when the date changes', () => {
    const { rerender } = render(<TimeSlotStrip resetKey="today">Horarios</TimeSlotStrip>);
    expect((screen.getByRole('button', { name: 'Ver horarios anteriores' }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Ver horarios siguientes' }));
    expect(mocks.scrollTo).toHaveBeenLastCalledWith({ x: 135, animated: true });
    for (let i = 0; i < 8; i++) fireEvent.click(screen.getByRole('button', { name: 'Ver horarios siguientes' }));
    expect(mocks.scrollTo).toHaveBeenLastCalledWith({ x: 540, animated: true });
    expect((screen.getByRole('button', { name: 'Ver horarios siguientes' }) as HTMLButtonElement).disabled).toBe(true);
    rerender(<TimeSlotStrip resetKey="tomorrow">Horarios</TimeSlotStrip>);
    expect(mocks.scrollTo).toHaveBeenLastCalledWith({ x: 0, animated: false });
  });
});
