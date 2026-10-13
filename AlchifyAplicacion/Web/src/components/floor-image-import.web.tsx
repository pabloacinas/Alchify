import { useRef } from 'react';
import { PrimaryButton } from '@/components/ui';
import type { FloorImageImportProps } from './floor-image-import';

export default function FloorImageImport({ loading, disabled, onFile }: FloorImageImportProps) {
  const input = useRef<HTMLInputElement>(null);
  return <>
    <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" aria-label="Imagen de fondo del plano"
      tabIndex={-1} style={{ display: 'none' }} disabled={disabled || loading}
      onChange={(event) => {
        const file = event.currentTarget.files?.[0];
        // Allow choosing the same file again, including after a validation error.
        event.currentTarget.value = '';
        if (file) onFile(file);
      }} />
    <PrimaryButton label="Importar imagen" icon="image-plus" tone="secondary" size="sm"
      onPress={() => input.current?.click()} loading={loading} disabled={disabled} />
  </>;
}
