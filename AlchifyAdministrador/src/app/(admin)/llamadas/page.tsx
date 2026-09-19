import { requireSession } from '@/server/auth';

export const dynamic = 'force-dynamic';

export default async function LlamadasPage() {
  await requireSession();
  return null;
}
