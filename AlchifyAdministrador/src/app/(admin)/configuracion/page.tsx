import { requireSession } from '@/server/auth';

export const dynamic = 'force-dynamic';

export default async function ConfiguracionPage() {
  await requireSession();
  return null;
}
