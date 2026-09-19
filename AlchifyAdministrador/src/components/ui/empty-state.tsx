import type { ReactNode } from 'react';

type EmptyStateProps = {
  message: string;
  children?: ReactNode;
};

export function EmptyState({ message, children }: EmptyStateProps) {
  return (
    <div className="empty">
      <p>{message}</p>
      {children ? <div style={{ marginTop: 12 }}>{children}</div> : null}
    </div>
  );
}
