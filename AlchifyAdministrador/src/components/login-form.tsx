'use client';

import { useActionState } from 'react';
import { loginAction } from '@/server/actions';

export function LoginForm() {
  const [state, action, pending] = useActionState(loginAction, { error: '' });
  return <form action={action}><div className="field"><label htmlFor="username">Usuario</label><input id="username" name="username" autoComplete="username" required autoFocus /></div><div className="field"><label htmlFor="password">Contraseña</label><input id="password" name="password" type="password" autoComplete="current-password" required /></div>{state.error ? <div className="error-text" role="alert">{state.error}</div> : null}<button className="button button-primary" disabled={pending} type="submit">{pending ? 'Comprobando…' : 'Entrar al panel'}</button><p className="helper">Acceso interno. La sesión se cifra en una cookie segura.</p></form>;
}
