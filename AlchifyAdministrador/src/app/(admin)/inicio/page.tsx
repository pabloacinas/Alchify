import { DeviceDateTime } from '@/components/device-date-time';
import Link from 'next/link';
import { Store, Phone, DollarSign, Settings, CreditCard, FileText } from 'lucide-react';
import { StatusBadge } from '@/components/ui/status-badge';
import { getNeedAttention, getTodaySummary, getRestaurantListSummary } from '@/server/data';
import { formatMoney, formatDuration } from '@/lib/formatters';
import { INCIDENT_LABEL } from '@/lib/constants';

export const dynamic = 'force-dynamic';

const severityColor = (s: string) => s === 'error' ? 'error' : 'warning';

export default async function InicioPage() {
  const [incidents, today, restaurants] = await Promise.all([
    getNeedAttention(), getTodaySummary(), getRestaurantListSummary(),
  ]);

  const needsAttention = incidents.filter((i) => i.severity === 'error').length;
  const warnings = incidents.length - needsAttention;

  return (
    <div className="workspace">
      <div className="topbar">
        <div>
          <h1>Inicio</h1>
          <p className="lede">Estado operativo del sistema</p>
        </div>
      </div>

      {/* Necesita atención */}
      {incidents.length > 0 ? (
        <section className="section" style={{ marginTop: 0 }}>
          <div className="section-head">
            <div><h2>Necesita atención</h2><p>{needsAttention} errores · {warnings} avisos</p></div>
            <Link className="button button-quiet button-small" href="/incidencias">Ver todas</Link>
          </div>
          <div className="panel" style={{ padding: 0 }}>
            {incidents.slice(0, 10).map((inc, i) => (
              <div className="incident-row" key={`${inc.type}-${inc.entityId}-${i}`}>
                <div className={`incident-severity incident-severity-${inc.severity}`}>
                  <StatusBadge variant={severityColor(inc.severity)} label={inc.severity === 'error' ? 'Error' : 'Aviso'} />
                </div>
                <div>
                  <strong>{INCIDENT_LABEL[inc.type] ?? inc.type}</strong>
                  <span className="meta" style={{ display: 'block' }}>{inc.restaurantName} · <DeviceDateTime value={inc.occurredAt} /></span>
                  <span style={{ fontSize: 13, color: 'var(--muted)' }}>{inc.summary}</span>
                </div>
                <Link href={inc.type.startsWith('call') ? `/llamadas/${inc.entityId}` : `/restaurantes/${inc.restaurantId}`} className="button button-quiet button-small">Ver</Link>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      {/* Resumen de hoy */}
      <section className="grid grid-4" aria-label="Resumen de hoy" style={incidents.length > 0 ? { marginTop: 24 } : { marginTop: 0 }}>
        <div className="stat"><span className="meta">Llamadas hoy</span><strong>{today.callsToday}</strong></div>
        <div className="stat"><span className="meta">Minutos de llamada</span><strong>{formatDuration(today.minutesToday * 60)}</strong></div>
        <div className="stat"><span className="meta">Llamadas con error</span><strong>{today.errorsToday}</strong>{today.errorsToday > 0 ? <small className="meta" style={{ color: 'var(--danger)' }}>Requiere revisión</small> : null}</div>
        <div className="stat"><span className="meta">Reservas locales por voz</span><strong>{today.voiceReservations}</strong></div>
        <div className="stat"><span className="meta">Reservas integradas creadas por Alchify</span><strong>{today.integratedReservations}</strong></div>
        <div className="stat"><span className="meta">Coste registrado hoy</span><strong>{formatMoney(today.costToday)}</strong></div>
      </section>

      {/* Restaurantes */}
      <section className="section">
        <div className="section-head">
          <div><h2>Restaurantes</h2><p>Estado general y métricas del periodo</p></div>
          <Link className="button button-quiet button-small" href="/restaurantes">Ver todos</Link>
        </div>
        <div className="rule-table">
          <div className="table-row table-head">
            <span>Nombre</span><span>Plan</span><span>Llamadas hoy</span><span>Coste del mes</span>
          </div>
          {restaurants.map((r) => (
            <Link className="table-row" href={`/restaurantes/${r.id}`} key={r.id}>
              <span className="entity">
                <span className="entity-mark" aria-hidden="true">{r.name.slice(0, 1)}</span>
                <span className="entity-copy">
                  <strong>{r.name}</strong>
                  <span>{r.id}</span>
                </span>
              </span>
              <span>{r.plan_name ?? <span className="meta">Sin plan</span>}</span>
              <span>{r.calls_today}{r.error_count > 0 ? <span className="meta" style={{ color: 'var(--danger)', marginLeft: 6 }}>({r.error_count} err)</span> : null}</span>
              <span className="price">{formatMoney(r.cost_month)}</span>
            </Link>
          ))}
          {!restaurants.length ? <div className="empty">No hay restaurantes en la base de datos.</div> : null}
        </div>
      </section>

      {/* Accesos principales */}
      <section className="section">
        <div className="section-head"><div><h2>Accesos rápidos</h2></div></div>
        <div className="quick-links">
          <Link className="quick-link" href="/restaurantes"><Store size={24} /><strong>Restaurantes</strong><small>Gestión de sedes</small></Link>
          <Link className="quick-link" href="/llamadas"><Phone size={24} /><strong>Llamadas</strong><small>Histórico y detalle</small></Link>
          <Link className="quick-link" href="/costes"><DollarSign size={24} /><strong>Costes</strong><small>Desglose económico</small></Link>
          <Link className="quick-link" href="/configuracion"><Settings size={24} /><strong>Configuración</strong><small>General del sistema</small><small className="meta" style={{ color: 'var(--success)', marginTop: 2 }}>Cloud Run conectado</small></Link>
          <Link className="quick-link" href="/pagos"><CreditCard size={24} /><strong>Pagos</strong><small>Stripe pendiente</small><small className="meta" style={{ color: 'var(--warning)', marginTop: 2 }}>Próximamente</small></Link>
          <Link className="quick-link" href="/planes"><FileText size={24} /><strong>Planes</strong><small>Catálogo comercial</small></Link>
        </div>
      </section>
    </div>
  );
}
