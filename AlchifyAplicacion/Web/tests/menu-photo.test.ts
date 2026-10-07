import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ImagePickerAsset } from 'expo-image-picker';

const mocks = vi.hoisted(() => ({
  save: vi.fn(), render: vi.fn(), resize: vi.fn(), imageRelease: vi.fn(), contextRelease: vi.fn(),
  platform: { OS: 'web' },
}));
vi.mock('react-native', () => ({ Platform: mocks.platform }));
vi.mock('expo-image-manipulator', () => ({
  ImageManipulator: { manipulate: () => ({ renderAsync: mocks.render, resize: mocks.resize, release: mocks.contextRelease }) },
  SaveFormat: { JPEG: 'jpeg' },
}));

import { menuPhotoSize, prepareMenuPhoto, MAX_MENU_PHOTO_BYTES } from '../src/lib/menu-photo';

const asset = { uri: 'file://photo.heic', width: 100, height: 200 } as ImagePickerAsset;

describe('menu photo preparation', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.clearAllMocks();
    mocks.platform.OS = 'web';
    mocks.render.mockResolvedValue({ width: 6000, height: 4000, saveAsync: mocks.save, release: mocks.imageRelease });
    mocks.save.mockResolvedValue({ uri: 'data:image/jpeg;base64,aGVsbG8=' });
  });

  it('keeps aspect ratio and never enlarges smaller photos', () => {
    expect(menuPhotoSize(6000, 4000)).toEqual({ width: 4096, height: 2731 });
    expect(menuPhotoSize(3000, 6000)).toEqual({ width: 2048, height: 4096 });
    expect(menuPhotoSize(400, 300)).toEqual({ width: 400, height: 300 });
    expect(() => menuPhotoSize(0, 300)).toThrow();
    expect(() => menuPhotoSize(NaN, 300)).toThrow();
  });

  it('uses decoded orientation and prepares a JPEG File for web', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(new Blob(['hello'], { type: 'image/jpeg' })));
    const photo = await prepareMenuPhoto(asset);
    expect(mocks.resize).toHaveBeenCalledWith({ width: 4096, height: 2731 });
    expect(mocks.save).toHaveBeenCalledWith({ format: 'jpeg', compress: 0.9, base64: false });
    expect(photo.file?.type).toBe('image/jpeg');
    expect(photo.file?.name).toBe('menu.jpg');
    expect(mocks.contextRelease).toHaveBeenCalledOnce();
    expect(mocks.imageRelease).toHaveBeenCalledTimes(2);
  });

  it('validates native JPEG bytes without fetching a file URI', async () => {
    mocks.platform.OS = 'android';
    mocks.save.mockResolvedValue({ uri: 'file://menu.jpg', base64: 'aGVsbG8=' });
    const fetchMock = vi.spyOn(globalThis, 'fetch');
    const photo = await prepareMenuPhoto(asset);
    expect(photo.file).toBeUndefined();
    expect(photo.uri).toBe('file://menu.jpg');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('rejects oversized output and releases native image resources', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(new Blob([new Uint8Array(MAX_MENU_PHOTO_BYTES + 1)])));
    await expect(prepareMenuPhoto(asset)).rejects.toThrow('5 MB');
    expect(mocks.contextRelease).toHaveBeenCalledOnce();
  });

  it('releases the context even when decoding fails', async () => {
    mocks.render.mockRejectedValue(new Error('invalid image'));
    await expect(prepareMenuPhoto(asset)).rejects.toThrow('invalid image');
    expect(mocks.contextRelease).toHaveBeenCalledOnce();
  });
});
