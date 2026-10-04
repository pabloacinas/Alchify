import { UsageEditor } from '@/components/usage-editor';
import { getConsumptionPreviews, getRestaurants, getSubscriptionOptions, getUsageEvents } from '@/server/data';
import { DeviceDateTime } from '@/components/device-date-time';

export const dynamic = 'force-dynamic';

const money = (value: number, currency: string) => new Intl.NumberFormat('es-ES', { style: 'currency', currency }).format(value);
const date = (value: string) => new Intl.DateTimeFormat('es-ES', { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date(`${value}T00:00:00Z`));

export default async function UsagePage() {
  const [events, options, restaurants, previews] = await Promise.all([getUsageEvents(), getSubscriptionOptions(), getRestaurants(), getConsumptionPreviews()]);
  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Consumo</h1><p className="lede">Registra y revisa el uso que alimenta las estimaciones de cada suscripción.</p></div></div>
      <div className="notice warning" style={{ marginBottom: 22 }}>Los eventos de contratos Stripe alimentan el cobro de excesos al renovar. Cada ciclo conserva su cálculo al cerrarse. Los acuerdos locales son informativos; estos cambios no bloquean servicios.</div>
      <section className="section consumption-section">
        <div className="section-head"><div><h2>Estimación del ciclo actual</h2><p>Cuota fija y exceso variable de cada suscripción activa.</p></div></div>
        <div className="consumption-list">
          {previews.map((preview) => (
            <article className="consumption-preview" key={`${preview.subscription.id}:${preview.period_timezone}`}>
              <div className="consumption-summary">
                <div>
                  <h3>{preview.subscription.display_name || preview.plan_name}</h3>
                  <p>{preview.subscription.members.map((member) => member.name).join(' · ') || 'Sin restaurantes asignados'}</p>
                  <span className="meta">{preview.cycle_start.includes('T')?<><DeviceDateTime value={preview.cycle_start}/> – <DeviceDateTime value={preview.cycle_end}/> · Ciclo de Stripe, mostrado en tu zona</>:<>{date(preview.cycle_start)} – {date(preview.cycle_end)} · {preview.period_timezone}</>}</span>
                </div>
                <div className="consumption-total">
                  <span>Estimación actual</span>
                  <strong>{money(preview.estimate.currentTotal, preview.currency)}</strong>
                  <small>{money(preview.estimate.fixedAmount, preview.currency)} fijo + {money(preview.estimate.variableAmount, preview.currency)} variable</small>
                </div>
              </div>
              <div className="meter-table">
                <div className="meter-row meter-head"><span>Contador</span><span>Incluido</span><span>Usado</span><span>Exceso</span><span>Importe</span></div>
                {preview.estimate.meters.map((meter) => (
                  <div className="meter-row" key={meter.code}>
                    <span><strong>{meter.name}</strong><small>{meter.code}</small></span>
                    <span>{meter.included.toLocaleString('es-ES')} {meter.unitLabel}</span>
                    <span>{meter.used.toLocaleString('es-ES')} {meter.unitLabel}</span>
                    <span>{meter.overage.toLocaleString('es-ES')} {meter.unitLabel}</span>
                    <span className="price">{money(meter.variable, preview.currency)}</span>
                  </div>
                ))}
                {!preview.estimate.meters.length ? <div className="empty">Este plan no tiene contadores activos.</div> : null}
              </div>
            </article>
          ))}
          {!previews.length ? <div className="empty">No hay suscripciones activas para estimar.</div> : null}
        </div>
      </section>
      <UsageEditor events={events} options={options} restaurants={restaurants} />
    </div>
  );
}
