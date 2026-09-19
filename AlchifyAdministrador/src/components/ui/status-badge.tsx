type StatusBadgeProps = {
  variant: 'success' | 'warning' | 'error' | 'info' | 'neutral';
  label: string;
};

export function StatusBadge({ variant, label }: StatusBadgeProps) {
  return <span className={`badge badge-${variant}`}>{label}</span>;
}
