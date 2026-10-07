import * as ImageManipulator from 'expo-image-manipulator';
import type { ImagePickerAsset } from 'expo-image-picker';
import { Platform } from 'react-native';

export const MAX_MENU_PHOTO_BYTES = 5 * 1024 * 1024;
export type MenuPhoto = { uri: string; name: string; type: 'image/jpeg'; file?: File };

export function menuPhotoSize(width: number, height: number) {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width < 1 || height < 1) {
    throw new Error('No se pudieron leer las dimensiones de la foto.');
  }
  const scale = Math.min(1, 4096 / Math.max(width, height));
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}

export async function prepareMenuPhoto(asset: ImagePickerAsset): Promise<MenuPhoto> {
  // El decodificador aplica la orientación EXIF antes de volver a guardar.
  const context = ImageManipulator.ImageManipulator.manipulate(asset.uri);
  let image: Awaited<ReturnType<typeof context.renderAsync>> | undefined;
  try {
    image = await context.renderAsync();
    const size = menuPhotoSize(image.width, image.height);
    if (size.width !== image.width || size.height !== image.height) {
      context.resize(size);
      image.release();
      image = undefined;
      image = await context.renderAsync();
    }
    const web = Platform.OS === 'web';
    const result = await image.saveAsync({ format: ImageManipulator.SaveFormat.JPEG, compress: 0.9, base64: !web });
    const blob = web ? await (await fetch(result.uri)).blob() : null;
    const base64 = result.base64 ?? '';
    const bytes = blob?.size ?? (base64.length * 3 / 4 - (base64.endsWith('==') ? 2 : base64.endsWith('=') ? 1 : 0));
    if (!bytes || bytes > MAX_MENU_PHOTO_BYTES) {
      throw new Error('La foto preparada supera los 5 MB. Prueba con una foto más pequeña.');
    }
    return { uri: result.uri, name: 'menu.jpg', type: 'image/jpeg',
      file: blob ? new File([blob], 'menu.jpg', { type: 'image/jpeg' }) : undefined };
  } finally {
    image?.release();
    context.release();
  }
}
