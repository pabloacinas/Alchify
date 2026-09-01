import { AdminShell } from '@/components/shell';
import { UsageEditor } from '@/components/usage-editor';
import { requireSession } from '@/server/auth';
import { getRestaurants, getSubscriptionOptions, getUsageEvents } from '@/server/data';

export const dynamic = 'force-dynamic';

export default async function UsagePage() {
  await requireSession();
  const [events, options, restaurants] = await Promise.all([getUsageEvents(), getSubscriptionOptions(), getRestaurants()]);
  return <AdminShell active="consumo" title="Consumo" subtitle="Registra y revisa el uso que alimenta las estimaciones de cada suscripción."><div className="notice warning" style={{ marginBottom: 22 }}><strong>Vista informativa.</strong> Los cambios no bloquean servicios ni generan pagos; solo actualizan el cálculo mostrado y quedan auditados.</div><UsageEditor events={events} options={options} restaurants={restaurants} /></AdminShell>;
}
