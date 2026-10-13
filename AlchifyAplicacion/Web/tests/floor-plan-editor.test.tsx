// @vitest-environment jsdom
import React from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  platform: { OS: 'web' }, plan: vi.fn(), save: vi.fn(), background: vi.fn(), alert: vi.fn(), dispatch: vi.fn(),
  preventRemove: vi.fn(), panResponder: vi.fn(), width: 390,
}));
vi.mock('expo-router', async () => {
  const { useEffect } = await import('react');
  return { useNavigation: () => ({ dispatch: mocks.dispatch, canGoBack: () => true }),
    useFocusEffect: (callback: () => void) => useEffect(callback, [callback]) };
});
vi.mock('expo-router/react-navigation', () => ({ usePreventRemove: mocks.preventRemove }));
vi.mock('expo-image-picker', () => ({ launchImageLibraryAsync: vi.fn() }));
vi.mock('react-native', () => ({
  Platform: mocks.platform, Alert: { alert: mocks.alert },
  PanResponder: { create: mocks.panResponder },
  BackHandler: { addEventListener: () => ({ remove: () => {} }), exitApp: vi.fn() },
  AppState: { addEventListener: () => ({ remove: () => {} }) },
  useWindowDimensions: () => ({ width: mocks.width }),
  StyleSheet: { create: (value: unknown) => value, absoluteFill: {} },
  View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  ScrollView: ({ children, scrollEnabled }: { children: React.ReactNode; scrollEnabled: boolean }) =>
    <div data-scroll-enabled={String(scrollEnabled)}>{children}</div>,
  Text: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
  Image: Object.assign(({ source, style, resizeMode }: { source: { uri: string }; style: React.CSSProperties; resizeMode: string }) =>
    <img data-testid="floor-background" src={source.uri} style={style} data-resize-mode={resizeMode} alt="" />,
  { getSize: (_uri: string, success: (width: number, height: number) => void) => success(200, 100) }),
  TextInput: ({ value, onChangeText, onBlur, accessibilityLabel, editable }: {
    value: string; onChangeText: (value: string) => void; onBlur: () => void; accessibilityLabel: string; editable: boolean;
  }) => <input aria-label={accessibilityLabel} value={value} onChange={(event) => onChangeText(event.target.value)} onBlur={onBlur} disabled={!editable} />,
}));
vi.mock('@/components/ui', () => ({
  PrimaryButton: ({ label, onPress, disabled }: { label: string; onPress: () => void; disabled?: boolean }) =>
    <button onClick={onPress} disabled={disabled}>{label}</button>,
  CalloutBanner: ({ title }: { title: string }) => <div role="alert">{title}</div>,
  ScreenState: ({ title }: { title: string }) => <div>{title}</div>,
}));
vi.mock('@/lib/api', () => ({
  ApiError: class extends Error {},
  api: { floorPlan: mocks.plan, saveFloorPlan: mocks.save, floorBackground: mocks.background },
}));
// Resolve the real web handlers while retaining the universal furniture/canvas.
vi.mock('@/components/floor-plan-handle', async () => import('../src/components/floor-plan-handle.web'));
vi.mock('@/components/floor-image-import', async () => import('../src/components/floor-image-import.web'));
import { FloorPlanCanvas } from '../src/components/floor-plan-canvas';
const { default: NativeHandle } = await vi.importActual<typeof import('../src/components/floor-plan-handle')>('../src/components/floor-plan-handle');
import { defaultChairs } from '../src/lib/floor-plan';

const plan = { ubicacion_id: 'interior', version: 7, ancho: 1200, alto: 900, tiene_fondo: false,
  posiciones: [{ pk: 11, x: 300, y: 300, rotacion: 0, sillas: defaultChairs(5) }] };
const tables = [{ pk: 11, id: 1, capacidad: 5, activa: true, disponible: false,
  ocupada_en_hora_consultada: true, sillas_ocupadas: 3, conflicto: null }];
const canvas = () => <FloorPlanCanvas locationId="interior" tables={tables} renderTable={() => <span>Mesa</span>} />;

describe('floor plan editor on mobile and desktop', () => {
  beforeEach(() => {
    vi.resetAllMocks(); mocks.platform.OS = 'web'; mocks.width = 390;
    mocks.plan.mockResolvedValue(structuredClone(plan));
    mocks.background.mockResolvedValue(new Blob(['png'], { type: 'image/png' }));
    mocks.save.mockImplementation(async (_id, input) => ({ ...plan, ...input, version: 8 }));
    vi.stubGlobal('confirm', vi.fn(() => true));
    vi.stubGlobal('PointerEvent', MouseEvent);
    HTMLElement.prototype.setPointerCapture = vi.fn();
    URL.createObjectURL = vi.fn(() => 'blob:floor-image');
    URL.revokeObjectURL = vi.fn();
  });
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

  it('moves the enlarged background, preserves its draft when expanding the view and saves the offset', async () => {
    mocks.plan.mockResolvedValue({ ...plan, tiene_fondo: true, fondo_ancho: 1500, fondo_alto: 1200 });
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    fireEvent.click(screen.getByRole('button', { name: 'Fondo ↓' }));
    fireEvent.click(screen.getByRole('button', { name: 'Fondo ←' }));
    expect(screen.getByTestId('floor-background').style.top).toBe('-130px');
    fireEvent.click(screen.getByRole('button', { name: 'Ampliar vista del plano' }));
    expect(screen.getByRole('button', { name: 'Reducir vista del plano' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalledWith('interior', expect.objectContaining({ fondo_x: -20, fondo_y: 20 }), undefined));
  });

  it('resizes a saved background independently of zoom and saves without blur or another upload', async () => {
    mocks.width = 1280;
    mocks.plan.mockResolvedValue({ ...plan, tiene_fondo: true });
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    expect((screen.getByLabelText('Alto de la imagen de fondo') as HTMLInputElement).value).toBe('600');
    fireEvent.click(screen.getByRole('button', { name: 'Aumentar fondo' }));
    expect((screen.getByLabelText('Ancho de la imagen de fondo') as HTMLInputElement).value).toBe('1320');
    expect((screen.getByLabelText('Alto de la imagen de fondo') as HTMLInputElement).value).toBe('660');
    fireEvent.change(screen.getByLabelText('Ancho de la imagen de fondo'), { target: { value: '700,5' } });
    fireEvent.change(screen.getByLabelText('Alto de la imagen de fondo'), { target: { value: '450' } });
    fireEvent.click(screen.getByRole('button', { name: 'Reducir' }));
    const image = screen.getByTestId('floor-background');
    expect(image.style.width).toBe('560.4px');
    expect(image.style.height).toBe('360px');
    expect(image.dataset.resizeMode).toBe('stretch');
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalledWith('interior', expect.objectContaining({
      fondo_ancho: 700.5, fondo_alto: 450, posiciones: plan.posiciones,
    }), undefined));
  });

  it('scales proportionally within the canvas, restores automatic fit and cancels the draft', async () => {
    mocks.plan.mockResolvedValue({ ...plan, tiene_fondo: true, fondo_ancho: 600, fondo_alto: 300 });
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    fireEvent.click(screen.getByRole('button', { name: 'Aumentar fondo' }));
    expect((screen.getByLabelText('Ancho de la imagen de fondo') as HTMLInputElement).value).toBe('660');
    expect((screen.getByLabelText('Alto de la imagen de fondo') as HTMLInputElement).value).toBe('330');
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect(window.confirm).toHaveBeenCalled();
    expect(screen.getByTestId('floor-background').style.width).toBe('600px');
    fireEvent.click(screen.getByRole('button', { name: 'Editar plano' }));
    fireEvent.click(screen.getByRole('button', { name: 'Ajustar fondo al plano' }));
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalledWith('interior', expect.objectContaining({ fondo_ancho: null, fondo_alto: null }), undefined));
  });

  it('keeps invalid text and the resized draft after errors, and locks controls during save', async () => {
    mocks.plan.mockResolvedValue({ ...plan, tiene_fondo: true, fondo_ancho: 600, fondo_alto: 300 });
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    fireEvent.change(screen.getByLabelText('Ancho de la imagen de fondo'), { target: { value: '10001' } });
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    expect(mocks.save).not.toHaveBeenCalled();
    expect(screen.getByRole('alert')).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Ancho de la imagen de fondo'), { target: { value: '650' } });
    let rejectSave!: (error: Error) => void;
    mocks.save.mockImplementation(() => new Promise((_resolve, reject) => { rejectSave = reject; }));
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    expect((screen.getByLabelText('Ancho de la imagen de fondo') as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByRole('button', { name: 'Reducir fondo' }) as HTMLButtonElement).disabled).toBe(true);
    rejectSave(new Error('conflict'));
    await screen.findByRole('alert');
    expect((screen.getByLabelText('Ancho de la imagen de fondo') as HTMLInputElement).value).toBe('650');
    expect((screen.getByLabelText('Ancho de la imagen de fondo') as HTMLInputElement).disabled).toBe(false);
  });

  it('opens the browser chooser synchronously without locking cancellation or using Expo', async () => {
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    const input = screen.getByLabelText('Imagen de fondo del plano') as HTMLInputElement;
    const click = vi.spyOn(input, 'click').mockImplementation(() => {});
    fireEvent.click(screen.getByRole('button', { name: 'Importar imagen' }));
    expect(click).toHaveBeenCalledTimes(1);
    expect((screen.getByRole('button', { name: 'Cancelar' }) as HTMLButtonElement).disabled).toBe(false);
    fireEvent.change(input, { target: { files: [] } });
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect(screen.getByRole('button', { name: 'Editar plano' })).toBeTruthy();
  });

  it('uses the selected file directly and saves it with the existing geometry', async () => {
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    const file = new File(['png'], 'plano.png', { type: 'image/png' });
    fireEvent.change(screen.getByLabelText('Imagen de fondo del plano'), { target: { files: [file] } });
    expect(URL.createObjectURL).toHaveBeenCalledWith(file);
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalledWith('interior', expect.objectContaining({
      posiciones: plan.posiciones, quitar_fondo: false,
    }), file));
  });

  it('reports invalid images and keeps the editor usable for a second selection', async () => {
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    const input = screen.getByLabelText('Imagen de fondo del plano');
    fireEvent.change(input, { target: { files: [new File(['gif'], 'plano.gif', { type: 'image/gif' })] } });
    expect(screen.getByRole('alert')).toBeTruthy();
    expect(URL.createObjectURL).not.toHaveBeenCalled();
    fireEvent.change(input, { target: { files: [new File(['x'.repeat(5 * 1024 * 1024 + 1)], 'big.png', { type: 'image/png' })] } });
    expect(URL.createObjectURL).not.toHaveBeenCalled();
    const file = new File(['png'], 'plano.png', { type: 'image/png' });
    fireEvent.change(input, { target: { files: [file] } });
    expect(screen.queryByRole('alert')).toBeNull();
    expect((screen.getByRole('button', { name: 'Guardar' }) as HTMLButtonElement).disabled).toBe(false);
  });

  it('shows five chairs, three occupied, and allows editing at mobile width', async () => {
    render(canvas());
    fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    expect(screen.getAllByRole('button', { name: /Silla .*ocupada/ })).toHaveLength(3);
    expect(screen.getAllByRole('button', { name: /Silla .*vacía/ })).toHaveLength(2);
    fireEvent.focus(screen.getByRole('button', { name: /Mover mesa/ }));
    fireEvent.click(screen.getByRole('button', { name: '+15°' }));
    fireEvent.change(screen.getByLabelText('Ángulo de la mesa en grados'), { target: { value: '37,5' } });
    fireEvent.blur(screen.getByLabelText('Ángulo de la mesa en grados'));
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalledWith('interior', expect.objectContaining({
      posiciones: [expect.objectContaining({ rotacion: 37.5, sillas: defaultChairs(5) })],
    }), undefined));
  });

  it('moves a chair with touch, stops scrolling, and accounts for rotation', async () => {
    mocks.plan.mockResolvedValue({ ...plan, posiciones: [{ ...plan.posiciones[0], rotacion: 90 }] });
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    const chair = screen.getByRole('button', { name: /Silla 1 / });
    vi.spyOn(chair, 'getBoundingClientRect').mockReturnValue({ left: 78, top: 78, right: 122, bottom: 122, width: 44, height: 44, x: 78, y: 78, toJSON: () => ({}) });
    fireEvent.pointerDown(chair, { button: 0, clientX: 100, clientY: 100 });
    expect(document.querySelectorAll('[data-scroll-enabled="false"]')).toHaveLength(3);
    fireEvent.pointerMove(chair, { clientX: 120, clientY: 100 });
    fireEvent.pointerUp(chair);
    expect(document.querySelectorAll('[data-scroll-enabled="false"]')).toHaveLength(0);
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalled());
    const savedChair = mocks.save.mock.calls[0][1].posiciones[0].sillas[0];
    expect(savedChair.x).toBeCloseTo(defaultChairs(5)[0].x);
    expect(savedChair.y).toBeCloseTo(-40);
  });
  it('saves a typed angle without relying on a keyboard blur event', async () => {
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    fireEvent.focus(screen.getByRole('button', { name: /Mover mesa/ }));
    fireEvent.change(screen.getByLabelText('Ángulo de la mesa en grados'), { target: { value: '73' } });
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalled());
    expect(mocks.save.mock.calls[0][1].posiciones[0].rotacion).toBe(73);
  });
  it('selects the nearest visible chair when fitted touch targets overlap', async () => {
    mocks.plan.mockResolvedValue({ ...plan, posiciones: [{ ...plan.posiciones[0], rotacion: 90 }] });
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    fireEvent.click(screen.getByRole('button', { name: 'Ajustar' }));
    const first = screen.getByRole('button', { name: /Silla 1 / });
    const overlapping = screen.getByRole('button', { name: /Silla 2 / });
    const left = parseFloat(overlapping.style.left), top = parseFloat(overlapping.style.top);
    vi.spyOn(overlapping, 'getBoundingClientRect').mockReturnValue({ left, top, right: left + 44, bottom: top + 44,
      width: 44, height: 44, x: left, y: top, toJSON: () => ({}) });
    const x = parseFloat(first.style.left) + 22, y = parseFloat(first.style.top) + 22;
    fireEvent.pointerDown(overlapping, { button: 0, clientX: x, clientY: y });
    fireEvent.pointerMove(overlapping, { clientX: x + 10, clientY: y });
    fireEvent.pointerUp(overlapping);
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalled());
    const chairs = mocks.save.mock.calls[0][1].posiciones[0].sillas;
    expect(chairs[0].y).toBeCloseTo(-20 - 10 / (390 / 1200));
    expect(chairs[1]).toEqual(defaultChairs(5)[1]);
  });

  it('keeps the selected chair for keyboard moves and resets only the draft', async () => {
    mocks.width = 1280;
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    const chair = screen.getByRole('button', { name: /Silla 1 / });
    fireEvent.focus(chair);
    fireEvent.keyDown(chair, { key: 'ArrowUp', shiftKey: true });
    fireEvent.click(screen.getByRole('button', { name: 'Restablecer sillas' }));
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mocks.save).toHaveBeenCalled());
    expect(mocks.save.mock.calls[0][1].posiciones[0].sillas).toBeNull();
    expect(plan.posiciones[0].sillas).toEqual(defaultChairs(5));
  });

  it('preserves edits after a save conflict and confirms cancellation', async () => {
    mocks.save.mockRejectedValue(new Error('conflict'));
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    fireEvent.focus(screen.getByRole('button', { name: /Mover mesa/ }));
    fireEvent.click(screen.getByRole('button', { name: '+15°' }));
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await screen.findByRole('alert');
    expect((screen.getByLabelText('Ángulo de la mesa en grados') as HTMLInputElement).value).toBe('15');
    vi.mocked(window.confirm).mockReturnValueOnce(false);
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect(screen.getByRole('button', { name: 'Cancelar' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect(screen.getByRole('button', { name: 'Editar plano' })).toBeTruthy();
    expect(mocks.save).toHaveBeenCalledTimes(1);
  });

  it('confirms native navigation and resumes the requested action only after discard', async () => {
    mocks.platform.OS = 'android';
    render(canvas()); fireEvent.click(await screen.findByRole('button', { name: 'Editar plano' }));
    fireEvent.focus(screen.getByRole('button', { name: /Mover mesa/ }));
    fireEvent.click(screen.getByRole('button', { name: '+15°' }));
    const call = mocks.preventRemove.mock.calls.at(-1)!;
    expect(call[0]).toBe(true);
    const action = { type: 'GO_BACK' };
    call[1]({ data: { action } });
    expect(mocks.dispatch).not.toHaveBeenCalled();
    const buttons = mocks.alert.mock.calls[0][2];
    buttons[1].onPress();
    expect(mocks.dispatch).toHaveBeenCalledWith(action);
  });

  it('keeps a native drag anchored at its initial position across rerenders', () => {
    mocks.panResponder.mockImplementation((handlers) => ({ panHandlers: handlers }));
    const move = vi.fn(), nextMove = vi.fn(), scrolling = vi.fn();
    const props = { label: 'Mesa', x: 100, y: 100, width: 100, height: 92, scale: 0.5,
      editing: true, selected: true, disabled: false, onSelect: vi.fn(), onDrag: move, onDraggingChange: scrolling };
    const result = render(<NativeHandle {...props}>Mesa</NativeHandle>);
    const handlers = mocks.panResponder.mock.calls[0][0];
    handlers.onPanResponderGrant({ nativeEvent: { locationX: 0, locationY: 0 } });
    handlers.onPanResponderMove({}, { dx: 10, dy: 20 });
    result.rerender(<NativeHandle {...props} x={120} onDrag={nextMove}>Mesa</NativeHandle>);
    handlers.onPanResponderMove({}, { dx: 20, dy: 30 });
    expect(move.mock.calls).toEqual([[20, 40], [40, 60]]);
    expect(nextMove).not.toHaveBeenCalled();
    expect(mocks.panResponder).toHaveBeenCalledTimes(1);
    handlers.onPanResponderTerminate();
    expect(scrolling.mock.calls).toEqual([[true], [false]]);
  });
});
