import Link from 'next/link';
import { notFound } from 'next/navigation';
import { getRestaurantDetail, getCallsList, getCostOverview, getRestaurantActivity } from '@/server/data';
import { formatMoney, formatDateTime, formatWeekday } from '@/lib/formatters';
import { PERIOD_TYPE, RESOURCE_TYPE, CALL_STATUS } from '@/lib/constants';
import { StatusBadge } from '@/components/ui/status-badge';
import { listAdminDocuments } from '@/server/documents';

export const dynamic = 'force-dynamic';

async function RestauranteContent({ id, tab }: { id: string; tab: string }) {
  const detail = await getRestaurantDetail(id);
  if (!detail) notFound();

  const tabs = [
    { value: 'resumen', label: 'Resumen' },
    { value: 'configuracion', label: 'Configuración' },
    { value: 'documentos', label: 'Documentos' },
    { value: 'plan', label: 'Plan y consumo' },
    { value: 'llamadas', label: 'Llamadas' },
    { value: 'costes', label: 'Costes' },
    { value: 'actividad', label: 'Actividad' },
  ];

  return (
    <div className="workspace">
      <div className="topbar">
        <div>
          <h1>{detail.name}</h1>
          <p className="lede">{detail.id} · {detail.active ? <StatusBadge variant="success" label="Activo" /> : <StatusBadge variant="neutral" label="Inactivo" />}</p>
        </div>
        <Link className="button button-quiet button-small" href="/restaurantes">← Volver</Link>
      </div>

      <nav className="tab-bar" aria-label="Secciones">
        {tabs.map((t) => (
          <Link key={t.value} href={`/restaurantes/${id}?tab=${t.value}`} className={`tab ${tab === t.value ? 'tab-active' : ''}`} aria-current={tab === t.value ? 'page' : undefined}>
            {t.label}
          </Link>
        ))}
      </nav>

      {tab === 'resumen' && (
        <>
          <section className="grid grid-4">
            <div className="stat"><span className="meta">Llamadas totales</span><strong>{detail.total_calls}</strong><small>{detail.calls_today} hoy</small></div>
            <div className="stat"><span className="meta">Errores</span><strong>{detail.error_calls}</strong><small>{detail.error_calls > 0 ? 'Revisar incidencias' : 'Sin errores'}</small></div>
            <div className="stat"><span className="meta">Coste total</span><strong>{formatMoney(detail.total_cost)}</strong><small>{formatMoney(detail.month_cost)} este mes</small></div>
            <div className="stat"><span className="meta">Asistente</span><strong>{detail.assistant_name}</strong><small>{detail.language} · {detail.timezone}</small></div>
          </section>
          <section className="section">
            <div className="section-head"><div><h2>Datos operativos</h2></div></div>
            <div className="detail-grid">
              <div className="detail-item"><label>Plan</label><span>{detail.plan_name ?? '—'}</span></div>
              <div className="detail-item"><label>Contacto</label><span>{detail.contact_email}</span></div>
              <div className="detail-item"><label>Duración reserva</label><span>{detail.reservation_duration_minutes} min</span></div>
              <div className="detail-item"><label>Máx. comensales</label><span>{detail.max_party_size}</span></div>
              <div className="detail-item"><label>Email</label><span>{detail.contact_email}</span></div>
            </div>
          </section>
        </>
      )}

      {tab === 'configuracion' && (
        <>
          <section className="section" style={{ marginTop: 0 }}>
            <div className="section-head"><div><h2>Información del restaurante</h2><p>Campos disponibles en PostgreSQL. La edición completa estará disponible próximamente.</p></div></div>
            <div className="detail-grid">
              <div className="detail-item"><label>Nombre</label><span>{detail.name}</span></div>
              <div className="detail-item"><label>Assistant name</label><span>{detail.assistant_name}</span></div>
              <div className="detail-item"><label>Timezone</label><span>{detail.timezone}</span></div>
              <div className="detail-item"><label>Idioma</label><span>{detail.language}</span></div>
              <div className="detail-item"><label>Email contacto</label><span>{detail.contact_email}</span></div>
              <div className="detail-item"><label>Duración reserva</label><span>{detail.reservation_duration_minutes} min</span></div>
              <div className="detail-item"><label>Máx. comensales</label><span>{detail.max_party_size}</span></div>
              <div className="detail-item"><label>Activo</label><span>{detail.active ? 'Sí' : 'No'}</span></div>
            </div>
          </section>

          <section className="section">
            <div className="section-head"><div><h2>Saludos y plantillas</h2></div></div>
            <div className="detail-grid">
              <div className="detail-item" style={{ gridColumn: '1 / -1' }}><label>Saludo inicial</label><span style={{ whiteSpace: 'pre-wrap' }}>{detail.initial_greeting || '—'}</span></div>
              <div className="detail-item" style={{ gridColumn: '1 / -1' }}><label>Despedida reserva</label><span style={{ whiteSpace: 'pre-wrap' }}>{detail.reservation_farewell || '—'}</span></div>
              <div className="detail-item" style={{ gridColumn: '1 / -1' }}><label>Despedida telefónica</label><span style={{ whiteSpace: 'pre-wrap' }}>{detail.phone_reservation_farewell || '—'}</span></div>
            </div>
          </section>

          {detail.schedule.length > 0 && (
            <section className="section">
              <div className="section-head"><div><h2>Horarios</h2></div></div>
              <div className="rule-table">
                <div className="table-row table-head"><span>Día</span><span>Tipo</span><span>Inicio</span><span>Fin</span></div>
                {detail.schedule.map((s: Record<string, unknown>) => (
                  <div className="table-row" key={String(s.id)}>
                    <span>{formatWeekday(Number(s.weekday))}</span>
                    <span>{PERIOD_TYPE[String(s.period_type)] ?? String(s.period_type)}</span>
                    <span>{String(s.start_time).slice(0, 5)}</span>
                    <span>{String(s.end_time).slice(0, 5)}</span>
                  </div>
                ))}
              </div>
            </section>
          )}

          {detail.locations.length > 0 && (
            <section className="section">
              <div className="section-head"><div><h2>Ubicaciones y mesas</h2></div></div>
              {detail.locations.map((loc: Record<string, unknown>) => (
                <div key={String(loc.id)} className="panel" style={{ marginBottom: 10 }}>
                  <h3>{String(loc.nombre)}</h3>
                  <div className="rule-table" style={{ marginTop: 8 }}>
                    <div className="table-row table-head"><span>Mesa</span><span>Capacidad</span><span>Activa</span></div>
                    {((loc.mesas as Array<Record<string, unknown>>) ?? []).map((mesa: Record<string, unknown>) => (
                      <div className="table-row" key={String(mesa.id)}>
                        <span>Mesa {String(mesa.id)}</span>
                        <span>{String(mesa.capacidad)} pers.</span>
                        <span>{mesa.activa ? 'Sí' : 'No'}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </section>
          )}

          {detail.resources.length > 0 && (
            <section className="section">
              <div className="section-head"><div><h2>Recursos</h2></div></div>
              <div className="rule-table">
                <div className="table-row table-head"><span>Tipo</span><span>Ruta</span><span>Estado</span><span>Hash</span></div>
                {detail.resources.map((res: Record<string, unknown>) => (
                  <div className="table-row" key={String(res.id)}>
                    <span>{RESOURCE_TYPE[String(res.resource_type)] ?? String(res.resource_type)}</span>
                    <span style={{ fontFamily: 'var(--mono)', fontSize: 12, wordBreak: 'break-all' }}>{String(res.object_path)}</span>
                    <span>{res.enabled ? 'Activo' : 'Inactivo'}{res.required ? ' · Requerido' : ''}</span>
                    <span style={{ fontFamily: 'var(--mono)', fontSize: 11, color: 'var(--muted)' }}>{res.sha256 ? String(res.sha256).slice(0, 12) : '—'}</span>
                  </div>
                ))}
              </div>
            </section>
          )}

          {detail.exceptions && (detail.exceptions as Array<Record<string, unknown>>).length > 0 && (
            <section className="section">
              <div className="section-head"><div><h2>Excepciones de horario</h2></div></div>
              <div className="rule-table">
                <div className="table-row table-head"><span>Fecha</span><span>Tipo</span><span>Cerrado</span><span>Inicio</span><span>Fin</span></div>
                {(detail.exceptions as Array<Record<string, unknown>>).map((ex: Record<string, unknown>) => (
                  <div className="table-row" key={String(ex.id)}>
                    <span>{String(ex.service_date)}</span>
                    <span>{PERIOD_TYPE[String(ex.period_type)] ?? String(ex.period_type)}</span>
                    <span>{ex.closed ? 'Sí' : 'No'}</span>
                    <span>{ex.start_time ? String(ex.start_time).slice(0, 5) : '—'}</span>
                    <span>{ex.end_time ? String(ex.end_time).slice(0, 5) : '—'}</span>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}

      {tab === 'plan' && (
        <section>
          <div className="notice info" style={{ marginBottom: 16 }}>
            <p>La información de plan y consumo se gestiona desde <Link href="/planes" style={{ textDecoration: 'underline' }}>Planes</Link> y <Link href="/consumo" style={{ textDecoration: 'underline' }}>Consumo</Link>.</p>
          </div>
          <div className="detail-grid">
            <div className="detail-item"><label>Plan actual</label><span>{detail.plan_name ?? 'Sin plan activo'}</span></div>
            <div className="detail-item"><label>Coste acumulado</label><span>{formatMoney(detail.total_cost)}</span></div>
            <div className="detail-item"><label>Coste este mes</label><span>{formatMoney(detail.month_cost)}</span></div>
            <div className="detail-item"><label>Llamadas totales</label><span>{detail.total_calls}</span></div>
          </div>
        </section>
      )}

      {tab === 'documentos' && <DocumentsSection restaurantId={id} />}

      {tab === 'llamadas' && (
        <CallsSection restaurantId={id} />
      )}

      {tab === 'costes' && (
        <CostesSection restaurantId={id} />
      )}

      {tab === 'actividad' && (
        <ActividadSection id={id} />
      )}
    </div>
  );
}

async function DocumentsSection({ restaurantId }: { restaurantId: string }) {
  const documents = await listAdminDocuments(restaurantId);
  return <section className="section">
    <div className="section-head"><div><h2>Documentos del asistente</h2><p>Prompt del sistema, instrucciones y documentos de contexto del restaurante. Los cambios se aplican a nuevas conversaciones.</p></div><Link className="button button-primary button-small" href={`/restaurantes/${restaurantId}/documentos/nuevo`}>+ Nuevo documento</Link></div>
    <div className="rule-table">
      <div className="table-row table-head"><span>Nombre</span><span>Ruta</span><span>Formato</span><span>Estado</span></div>
      {documents.map((document) => {
        const filename = document.object_path.split('/').pop() ?? document.object_path;
        return <Link className="table-row" href={`/restaurantes/${restaurantId}/documentos/${document.id}`} key={document.id}>
          <span>{filename === 'menu_del_dia.txt' ? 'Menú del día' : filename.replace(/\.[^.]+$/, '').replace(/_/g, ' ')}</span>
          <span style={{ fontFamily: 'var(--mono)', fontSize: 12, wordBreak: 'break-all' }}>{document.object_path}</span>
          <span>{filename.split('.').pop()?.toUpperCase()}</span>
          <span>{document.enabled ? 'Activo' : 'Inactivo'}{/\.(txt|md)$/i.test(filename) && document.enabled ? ' · Editable' : ' · Solo lectura'}</span>
        </Link>;
      })}
      {!documents.length ? <div className="empty">No hay documentos configurados para este restaurante.</div> : null}
    </div>
  </section>;
}

async function CallsSection({ restaurantId }: { restaurantId: string }) {
  const { calls } = await getCallsList(restaurantId);
  return (
    <section>
      <div className="rule-table">
        <div className="table-row table-head"><span>Fecha</span><span>Teléfono</span><span>Estado</span><span>Duración</span></div>
        {calls.slice(0, 50).map((call) => (
          <Link className="table-row" href={`/llamadas/${call.id}`} key={call.id}>
            <span>{formatDateTime(call.iniciada_en)}</span>
            <span>{call.telefono}</span>
            <span>{CALL_STATUS[call.estado] ?? call.estado}</span>
            <span>{call.duracion_s != null ? Math.round(call.duracion_s / 60) + 'm' : '—'}</span>
          </Link>
        ))}
        {!calls.length ? <div className="empty">No hay llamadas para este restaurante.</div> : null}
      </div>
      {calls.length > 50 ? <Link className="button button-quiet button-small" style={{ marginTop: 12 }} href={`/llamadas?restaurant=${restaurantId}`}>Ver todas las llamadas</Link> : null}
    </section>
  );
}

async function CostesSection({ restaurantId }: { restaurantId: string }) {
  const overview = await getCostOverview(restaurantId);
  return (
    <section>
      <div className="grid grid-4" style={{ marginBottom: 16 }}>
        <div className="stat"><span className="meta">Llamadas</span><strong>{Number(overview.total?.total_calls ?? 0)}</strong></div>
        <div className="stat"><span className="meta">Minutos</span><strong>{overview.total?.total_seconds ? Math.round(Number(overview.total.total_seconds) / 60) : 0}</strong></div>
        <div className="stat"><span className="meta">Coste total</span><strong>{formatMoney(Number(overview.total?.total_cost ?? 0))}</strong></div>
        <div className="stat"><span className="meta">Coste medio/llamada</span><strong>{formatMoney(Number(overview.total?.avg_cost_per_call ?? 0))}</strong></div>
      </div>
      <p className="meta" style={{ fontStyle: 'italic' }}>Costes actualmente instrumentados por Alchify. Pueden existir costes adicionales no reflejados aquí.</p>
    </section>
  );
}

async function ActividadSection({ id }: { id: string }) {
  const { audit, notifications } = await getRestaurantActivity(id);
  return (
    <section>
      {audit.length > 0 ? (
        <div style={{ marginBottom: 24 }}>
          <div className="section-head"><div><h3>Actividad administrativa</h3></div></div>
          <div className="rule-table">
            <div className="table-row table-head"><span>Fecha</span><span>Acción</span><span>Usuario</span></div>
            {audit.slice(0, 20).map((entry: Record<string, unknown>) => (
              <div className="table-row" key={String(entry.id)}>
                <span>{formatDateTime(String(entry.created_at))}</span>
                <span>{String(entry.action)}</span>
                <span>{String(entry.username_snapshot)}</span>
              </div>
            ))}
          </div>
        </div>
      ) : null}
      {notifications.length > 0 ? (
        <div>
          <div className="section-head"><div><h3>Eventos de notificación</h3></div></div>
          <div className="rule-table">
            <div className="table-row table-head"><span>Fecha</span><span>Tipo</span><span>Origen</span></div>
            {notifications.slice(0, 20).map((ev: Record<string, unknown>) => (
              <div className="table-row" key={String(ev.id)}>
                <span>{formatDateTime(String(ev.created_at))}</span>
                <span>{String(ev.event_type)}</span>
                <span>{String(ev.origin)}</span>
              </div>
            ))}
          </div>
        </div>
      ) : null}
      {!audit.length && !notifications.length ? <div className="empty">No hay actividad registrada para este restaurante.</div> : null}
    </section>
  );
}

export default async function RestaurantePage({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ tab?: string }> }) {
  const { id } = await params;
  const { tab } = await searchParams;
  return <RestauranteContent id={id} tab={tab ?? 'resumen'} />;
}
