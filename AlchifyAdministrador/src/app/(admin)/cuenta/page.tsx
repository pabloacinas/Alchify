import { PasswordForm } from '@/components/password-form';

export const dynamic = 'force-dynamic';

export default async function AccountPage() {
  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Mi cuenta</h1><p className="lede">Sesión y credenciales del administrador global.</p></div></div>
      <div className="notice warning" style={{ marginBottom: 22 }}><strong>Acceso inicial:</strong> usuario <code>alchify</code> y contraseña <code>alchify</code>. Cámbiala antes de compartir la URL.</div>
      <PasswordForm />
    </div>
  );
}
