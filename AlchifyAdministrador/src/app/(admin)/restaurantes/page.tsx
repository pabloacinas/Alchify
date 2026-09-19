import { requireSession } from '@/server/auth';

export const dynamic = 'force-dynamic';

export default async function RestaurantesPage() {
  await requireSession();
  return null;
}
