import { PrimaryButton } from '@/components/ui';

export type FloorImageImportProps = {
  loading: boolean;
  disabled: boolean;
  onNativeImport: () => void;
  onFile: (file: File) => void;
};

export default function FloorImageImport({ loading, disabled, onNativeImport }: FloorImageImportProps) {
  return <PrimaryButton label="Importar imagen" icon="image-plus" tone="secondary" size="sm"
    onPress={onNativeImport} loading={loading} disabled={disabled} />;
}
