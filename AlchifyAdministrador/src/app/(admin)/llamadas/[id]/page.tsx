import { requireSession } from '@/server/auth';

export const dynamic = 'force-dynamic';

export default async function LlamadaPage() {
  await requireSession();
  return null;
}
