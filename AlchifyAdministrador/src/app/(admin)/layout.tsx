import { AdminShell } from '@/components/shell';
import { ToastContainer } from '@/components/ui/toast';

export const dynamic = 'force-dynamic';

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <AdminShell>{children}</AdminShell>
      <ToastContainer />
    </>
  );
}
