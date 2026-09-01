import type { Metadata } from 'next';
import { LoginForm } from '@/components/login-form';

export const metadata: Metadata = { title: 'Acceso' };

export default function LoginPage() {
  return <main className="login-page"><section className="login-card" aria-labelledby="login-title"><div className="wordmark">ALCHIFY <span>administrador privado</span></div><h1 id="login-title">Controla el acuerdo de cada restaurante.</h1><p className="lede">Planes, suscripciones, consumo e histórico desde una única consola.</p><LoginForm /></section></main>;
}
