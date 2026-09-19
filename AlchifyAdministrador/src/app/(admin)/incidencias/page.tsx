import { requireSession } from '@/server/auth';

export const dynamic = 'force-dynamic';

export default async function IncidenciasPage() {
  await requireSession();
  return null;
}
