// @vitest-environment jsdom
import React from 'react';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  dailyMenu: vi.fn(), save: vi.fn(), transcribe: vi.fn(), gallery: vi.fn(), camera: vi.fn(),
  permission: vi.fn(), prepare: vi.fn(), platform: { OS: 'web' },
  documents: vi.fn(), push: vi.fn(),
  lifecycle: { blur: undefined as (() => void) | undefined, focus: undefined as (() => void | (() => void)) | undefined },
}));

vi.mock('expo-router', async () => {
  const { useEffect } = await import('react');
  return { router: { navigate: vi.fn(), push: mocks.push }, useLocalSearchParams: () => ({}), useFocusEffect: (callback: () => void | (() => void)) => {
    useEffect(() => {
      mocks.lifecycle.focus = callback;
      const end = callback();
      mocks.lifecycle.blur = end || undefined;
      return end;
    }, [callback]);
  } };
});
vi.mock('react-native', () => ({
  Platform: mocks.platform, StyleSheet: { create: (value: unknown) => value },
  View: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Pressable: ({ children, onPress, accessibilityLabel }: { children: React.ReactNode; onPress: () => void; accessibilityLabel: string }) => <button onClick={onPress} aria-label={accessibilityLabel}>{children}</button>,
  Text: ({ children }: { children: React.ReactNode }) => <p>{children}</p>,
  Image: ({ source, accessibilityLabel }: { source: { uri: string }; accessibilityLabel: string }) => <img src={source.uri} alt={accessibilityLabel} />,
}));
vi.mock('expo-image-picker', () => ({
  launchImageLibraryAsync: mocks.gallery, launchCameraAsync: mocks.camera, requestCameraPermissionsAsync: mocks.permission,
}));
vi.mock('@expo/vector-icons/MaterialCommunityIcons', () => ({ default: () => null }));
vi.mock('../src/lib/api', () => ({ api: { dailyMenu: mocks.dailyMenu, saveDailyMenu: mocks.save, transcribeDailyMenu: mocks.transcribe, documents: mocks.documents } }));
vi.mock('../src/lib/menu-photo', () => ({ prepareMenuPhoto: mocks.prepare }));
vi.mock('../src/components/app-shell', () => ({ AppShell: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
vi.mock('../src/components/ui', () => ({
  CalloutBanner: ({ title }: { title: string }) => <div role="status">{title}</div>,
  ScreenState: ({ title }: { title: string }) => <div>{title}</div>,
  PrimaryButton: ({ label, onPress, disabled, loading }: { label: string; onPress: () => void; disabled?: boolean; loading?: boolean }) =>
    <button onClick={onPress} disabled={disabled || loading}>{label}</button>,
  Field: ({ label, value, onChangeText, editable }: { label: string; value: string; onChangeText: (value: string) => void; editable: boolean }) =>
    <label>{label}<textarea aria-label={label} value={value} disabled={!editable} onChange={(event) => onChangeText(event.target.value)} /></label>,
}));
vi.mock('react-native-markdown-display', () => ({ default: ({ children }: { children: string }) => <div>{children}</div> }));

import DailyMenuScreen from '../src/app/ajustes-menu';
import DocumentsScreen from '../src/app/ajustes-documentos';

const original = { id: 1, content: 'Menú actual', version: 'a'.repeat(64), object_path: 'context/menu_del_dia.txt' };
const photo = { uri: 'data:image/jpeg;base64,aGVsbG8=', name: 'menu.jpg', type: 'image/jpeg' };

async function openScreen() {
  const result = render(<DailyMenuScreen />);
  await screen.findByRole('textbox', { name: 'Contenido del menú' });
  return result;
}

async function choosePhoto(label = 'Subir foto') {
  fireEvent.click(screen.getByRole('button', { name: label }));
  await screen.findByRole('img', { name: 'Foto del menú seleccionada' });
}

describe('daily menu photo flow', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mocks.platform.OS = 'web';
    mocks.dailyMenu.mockResolvedValue(original);
    mocks.gallery.mockResolvedValue({ canceled: false, assets: [{ uri: 'original' }] });
    mocks.camera.mockResolvedValue({ canceled: false, assets: [{ uri: 'camera' }] });
    mocks.permission.mockResolvedValue({ granted: true });
    mocks.prepare.mockResolvedValue(photo);
    mocks.transcribe.mockResolvedValue({ content: '## Primeros\n- Fabada [ilegible]', warnings: ['Revisa el precio'] });
    mocks.save.mockResolvedValue({ ...original, version: 'b'.repeat(64), object_path: 'context/menu_del_dia.md' });
  });
  afterEach(cleanup);

  it('opens the same menu editor from the document explorer and keeps other documents separate', async () => {
    mocks.documents.mockResolvedValue([
      { ...original, name: 'Menú del día', enabled: true, editable: true, object_path: 'context/menu_del_dia.md' },
      { ...original, id: 2, name: 'Carta', enabled: true, editable: true, object_path: 'context/carta.md' },
      { ...original, id: 3, name: 'Respaldo', enabled: false, editable: true, object_path: 'context/menu_del_dia.txt' },
    ]);
    render(<DocumentsScreen />);
    fireEvent.click(await screen.findByRole('button', { name: 'Abrir Menú del día' }));
    expect(mocks.push).toHaveBeenLastCalledWith('/ajustes-menu?from=documentos');
    fireEvent.click(screen.getByRole('button', { name: 'Abrir Carta' }));
    expect(mocks.push).toHaveBeenLastCalledWith('/ajustes-documento?id=2');
    fireEvent.click(screen.getByRole('button', { name: 'Abrir Respaldo' }));
    expect(mocks.push).toHaveBeenLastCalledWith('/ajustes-documento?id=3');
  });

  it('loads the existing Markdown into the editor and preview and saves its version', async () => {
    const markdown = { ...original, object_path: 'context/menu_del_dia.md', content: '# Menú actual\n- Ensalada\nPrecio: 13 €' };
    mocks.dailyMenu.mockResolvedValueOnce(markdown);
    await openScreen();
    expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toBe(markdown.content);
    expect(screen.getByText(markdown.content, { selector: 'div', normalizer: (text) => text })).toBeTruthy();
    expect(mocks.save).not.toHaveBeenCalled();
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '# Menú corregido' } });
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await screen.findByText(/Menú guardado/);
    expect(mocks.save).toHaveBeenCalledWith('# Menú corregido', markdown.version);
  });

  it('refreshes the published menu on return when there is no draft', async () => {
    await openScreen();
    mocks.dailyMenu.mockResolvedValueOnce({ ...original, content: 'Menú actualizado desde documentos' });
    act(() => { mocks.lifecycle.blur?.(); mocks.lifecycle.focus?.(); });
    await waitFor(() => expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toBe('Menú actualizado desde documentos'));
  });

  it('keeps a pending draft and its original version on return', async () => {
    await openScreen();
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Borrador pendiente' } });
    act(() => { mocks.lifecycle.blur?.(); mocks.lifecycle.focus?.(); });
    expect(mocks.dailyMenu).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await screen.findByText(/Menú guardado/);
    expect(mocks.save).toHaveBeenCalledWith('Borrador pendiente', original.version);
  });

  it('requires applying and saving the reviewed text before publication', async () => {
    await openScreen();
    await choosePhoto();
    fireEvent.click(screen.getByRole('button', { name: 'Transcribir menú' }));
    await screen.findByText('Revisa el precio');
    expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toBe('Menú actual');
    expect(mocks.save).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Usar este texto' }));
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '## Primeros\n- Fabada\nPrecio: 18 €' } });
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await screen.findByText(/Menú guardado/);
    expect(mocks.save).toHaveBeenCalledWith('## Primeros\n- Fabada\nPrecio: 18 €', original.version);
  });

  it('preserves manual drafts when selection is cancelled or transcription fails', async () => {
    await openScreen();
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Borrador manual' } });
    mocks.gallery.mockResolvedValueOnce({ canceled: true, assets: null });
    fireEvent.click(screen.getByRole('button', { name: 'Subir foto' }));
    await waitFor(() => expect((screen.getByRole('button', { name: 'Subir foto' }) as HTMLButtonElement).disabled).toBe(false));
    expect(mocks.prepare).not.toHaveBeenCalled();
    await choosePhoto();
    mocks.transcribe.mockRejectedValueOnce(new Error('La transcripción tardó demasiado'));
    fireEvent.click(screen.getByRole('button', { name: 'Transcribir menú' }));
    await screen.findByText('La transcripción tardó demasiado');
    expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toBe('Borrador manual');
    expect(mocks.save).not.toHaveBeenCalled();
  });

  it('supports native camera permissions and keeps gallery available if denied', async () => {
    mocks.platform.OS = 'android';
    await openScreen();
    mocks.permission.mockResolvedValueOnce({ granted: false });
    fireEvent.click(screen.getByRole('button', { name: 'Hacer foto' }));
    await screen.findByText(/Permite el acceso a la cámara/);
    expect(mocks.camera).not.toHaveBeenCalled();
    await choosePhoto('Hacer foto');
    expect(mocks.camera).toHaveBeenCalledOnce();
  });

  it('ignores late transcription after leaving and prevents duplicate requests', async () => {
    let resolve!: (value: { content: string; warnings: string[] }) => void;
    mocks.transcribe.mockReturnValueOnce(new Promise((done) => { resolve = done; }));
    await openScreen();
    await choosePhoto();
    const button = screen.getByRole('button', { name: 'Transcribir menú' });
    fireEvent.click(button);
    fireEvent.click(button);
    expect(mocks.transcribe).toHaveBeenCalledOnce();
    act(() => { mocks.lifecycle.blur?.(); });
    await act(async () => { resolve({ content: 'Late result', warnings: [] }); });
    act(() => { mocks.lifecycle.focus?.(); });
    await screen.findByRole('textbox');
    expect(screen.queryByText('Late result')).toBeNull();
    expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toBe('Menú actual');
  });

  it('preserves a draft on save conflicts and reloads the server version explicitly', async () => {
    await openScreen();
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Borrador corregido' } });
    mocks.save.mockRejectedValueOnce(new Error('El menú cambió. Recarga antes de guardar.'));
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await screen.findByText('El menú cambió. Recarga antes de guardar.');
    mocks.dailyMenu.mockResolvedValueOnce({ ...original, version: 'c'.repeat(64), content: 'Otro dispositivo' });
    fireEvent.click(screen.getByRole('button', { name: 'Recargar menú conservando el borrador' }));
    await screen.findByRole('textbox');
    expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toBe('Borrador corregido');
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await screen.findByText(/Menú guardado/);
    expect(mocks.save).toHaveBeenLastCalledWith('Borrador corregido', 'c'.repeat(64));
  });
});
