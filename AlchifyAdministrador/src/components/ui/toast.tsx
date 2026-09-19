'use client';

import { useState, useCallback, useEffect } from 'react';
import { X } from 'lucide-react';

type ToastType = 'success' | 'error' | 'info';
type ToastItem = { id: number; type: ToastType; message: string };

let toastId = 0;
let addToastFn: ((t: ToastItem) => void) | null = null;

export function toast(message: string, type: ToastType = 'info') {
  addToastFn?.({ id: ++toastId, type, message });
}

export function ToastContainer() {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const remove = useCallback((id: number) => setToasts((prev) => prev.filter((t) => t.id !== id)), []);

  const addToast = useCallback((t: ToastItem) => {
    setToasts((prev) => [...prev, t]);
    setTimeout(() => remove(t.id), 4000);
  }, [remove]);

  useEffect(() => {
    addToastFn = addToast;
    return () => {
      if (addToastFn === addToast) addToastFn = null;
    };
  }, [addToast]);

  return (
    <div className="toast-container" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={`toast toast-${t.type}`} role="alert">
          <span>{t.message}</span>
          <button className="toast-close" onClick={() => remove(t.id)} aria-label="Cerrar">
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}
