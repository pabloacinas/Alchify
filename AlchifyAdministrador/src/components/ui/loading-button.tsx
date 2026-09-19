type LoadingButtonProps = {
  isLoading: boolean;
  children: React.ReactNode;
  variant?: 'primary' | 'quiet' | 'danger';
  disabled?: boolean;
  onClick?: () => void;
  type?: 'button' | 'submit';
};

export function LoadingButton({ isLoading, children, variant = 'primary', disabled, onClick, type = 'button' }: LoadingButtonProps) {
  return (
    <button className={`button button-${variant}`} type={type} disabled={disabled || isLoading} onClick={onClick}>
      {isLoading ? <span className="btn-loading"><svg className="spinner" width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><circle cx="12" cy="12" r="10" opacity="0.25" /><path d="M12 2a10 10 0 0 1 10 10" /></svg> Guardando…</span> : children}
    </button>
  );
}
