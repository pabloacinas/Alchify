import { AuditClient } from '@/components/audit-client';
import { getAuditLog } from '@/server/data';

export const dynamic = 'force-dynamic';

export default async function AuditPage() {
  const entries = await getAuditLog();
  return <AuditClient entries={entries} />;
}
