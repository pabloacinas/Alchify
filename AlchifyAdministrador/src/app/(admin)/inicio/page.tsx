import { requireSession } from '@/server/auth';

export const dynamic = 'force-dynamic';

export default async function InicioPage() {
  await requireSession();
  return null;
}
