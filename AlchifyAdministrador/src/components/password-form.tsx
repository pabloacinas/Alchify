'use client';

import { useState, useTransition } from 'react';
import { changePasswordAction } from '@/server/actions';

export function PasswordForm() {
  const [pending, startTransition] = useTransition();
  const [message, setMessage] = useState('');
  const submit = (event: React.FormEvent<HTMLFormElement>) => { event.preventDefault(); setMessage(''); const form = new FormData(event.currentTarget); startTransition(async () => { const result = await changePasswordAction(form); if (result?.error) setMessage(result.error); }); };
  return <form className="panel" onSubmit={submit}><div className="section-head"><div><h2>Cambiar contraseña</h2><p>La sesión actual se cerrará cuando se guarde una nueva contraseña.</p></div></div><div className="form-grid"><div className="field"><label htmlFor="current-password">Contraseña actual</label><input id="current-password" name="current_password" type="password" autoComplete="current-password" required /></div><div className="field"><label htmlFor="new-password">Nueva contraseña</label><input id="new-password" name="new_password" type="password" autoComplete="new-password" minLength={8} required /></div></div><div className="form-footer"><span className="error-text" role="alert">{message}</span><button className="button button-primary" type="submit" disabled={pending}>{pending ? 'Guardando…' : 'Actualizar contraseña'}</button></div></form>;
}
