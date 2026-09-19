type AlertBannerProps = {
  variant?: 'info' | 'warning' | 'error';
  children: React.ReactNode;
};

export function AlertBanner({ variant = 'info', children }: AlertBannerProps) {
  return <div className={`notice ${variant === 'error' ? 'danger' : variant}`}>{children}</div>;
}
