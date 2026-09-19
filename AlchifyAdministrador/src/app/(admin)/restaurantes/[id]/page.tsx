import { requireSession } from '@/server/auth';

export const dynamic = 'force-dynamic';

export default async function RestaurantePage() {
  await requireSession();
  return null;
}
