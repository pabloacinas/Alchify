import { AdminShell } from '@/components/shell';
import { PasswordForm } from '@/components/password-form';
import { requireSession } from '@/server/auth';

export const dynamic = 'force-dynamic';

export default async function AccountPage() {
  await requireSession();
  return <AdminShell active="cuenta" title="Mi cuenta" subtitle="Sesión y credenciales del administrador global."><div className="notice warning" style={{ marginBottom: 22 }}><strong>Acceso inicial:</strong> usuario <code>alchify</code> y contraseña <code>alchify</code>. Cámbiala antes de compartir la URL.</div><PasswordForm /></AdminShell>;
}
