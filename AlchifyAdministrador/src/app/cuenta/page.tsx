import { AdminShell } from '@/components/shell';
import { PasswordForm } from '@/components/password-form';

export const dynamic = 'force-dynamic';

export default function AccountPage() {
  return <AdminShell active="cuenta" title="Mi cuenta" subtitle="Sesión y credenciales del administrador global."><div className="notice warning" style={{ marginBottom: 22 }}><strong>Acceso inicial:</strong> usuario <code>alchify</code> y contraseña <code>alchify</code>. Cámbiala antes de compartir la URL.</div><PasswordForm /></AdminShell>;
}
