import { CreditCard, Receipt, Link2, FileText } from 'lucide-react';

export const dynamic = 'force-dynamic';

const sections = [
  { icon: CreditCard, title: 'Pagos', description: 'Histórico y gestión de pagos' },
  { icon: Receipt, title: 'Suscripciones', description: 'Suscripciones activas y facturación recurrente' },
  { icon: Link2, title: 'Enlaces de pago', description: 'Generación y seguimiento' },
  { icon: FileText, title: 'Facturas', description: 'Histórico de facturación' },
] as const;

export default async function PagosPage() {
  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Pagos</h1><p className="lede">Integración con Stripe pendiente</p></div></div>

      <div className="notice" style={{ marginBottom: 24 }}>
        <strong>Integración con Stripe pendiente.</strong> Esta sección se habilitará cuando se configure el procesador de pagos. Actualmente no hay datos de pagos en el sistema.
      </div>

      <div className="grid grid-2">
        {sections.map(({ icon: Icon, title, description }) => (
          <div className="panel" key={title}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
              <Icon size={20} />
              <h3>{title}</h3>
            </div>
            <p className="meta">{description}</p>
            <div className="badge badge-neutral" style={{ marginTop: 10 }}>Próximamente</div>
          </div>
        ))}
      </div>
    </div>
  );
}
