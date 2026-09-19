import Link from 'next/link';
import { notFound } from 'next/navigation';
import { Copy, Terminal, MessageSquare, BarChart3, DollarSign, Link2 } from 'lucide-react';
import { getCallDetail, getCallEconomics, getCallCostComponents, getCallAIUsageEvents, getCallRelated } from '@/server/data';
import { formatMoney, formatDateTime, formatDuration, formatPhone } from '@/lib/formatters';
import { CALL_STATUS, CALL_ECONOMICS_STATUS, COST_BASIS, ACCURACY, RESERVA_ESTADO } from '@/lib/constants';
import { StatusBadge } from '@/components/ui/status-badge';

export const dynamic = 'force-dynamic';

const estatusColor = (estado: string) => {
  if (estado === 'error') return 'error' as const;
  if (estado === 'en_curso') return 'warning' as const;
  if (estado === 'completada' || estado === 'transferida') return 'success' as const;
  return 'neutral' as const;
};

function buildDiagnostico(call: NonNullable<Awaited<ReturnType<typeof getCallDetail>>>, economics: Record<string, unknown> | null, componentes: Record<string, unknown>[], logReal: string | null, logCrudo: string | null): string {
  const lines = [
    '=== DIAGNÓSTICO DE LLAMADA ===',
    `ID: ${call.id}`,
    `Restaurante: ${call.restaurant_name}`,
    `Fecha: ${call.iniciada_en}`,
    `Estado: ${CALL_STATUS[call.estado] ?? call.estado}`,
    `Teléfono: ${call.telefono}`,
    `CallSid: ${call.call_sid ?? '—'}`,
    `Reserva: ${call.codigo_reserva ?? '—'}`,
    `Duración: ${call.finalizada_en ? formatDuration((new Date(call.finalizada_en).getTime() - new Date(call.iniciada_en).getTime()) / 1000) : '—'}`,
    `Turnos: ${call.numero_turnos}`,
    `Latencia media: ${call.latencia_media_turno_s != null ? call.latencia_media_turno_s.toFixed(2) + 's' : '—'}`,
    '',
    '--- ECONOMÍA ---',
    economics ? `Coste total: ${formatMoney(Number(economics.total_call_cost ?? 0))}` : 'Sin datos',
    economics ? `Estado: ${CALL_ECONOMICS_STATUS[String(economics.status)] ?? economics.status}` : '',
    '',
    '--- COMPONENTES DE COSTE ---',
    ...componentes.map((c) => `  ${c.provider} / ${c.service}: ${formatMoney(Number(c.reporting_amount ?? 0))} (${ACCURACY[String(c.accuracy)] ?? c.accuracy})`),
    '',
    '--- TRANSCRIPCIÓN ---',
    logCrudo ?? '(sin transcripción)',
    '',
    '--- LOG TÉCNICO ---',
    logReal ?? '(sin log técnico)',
    '',
    '=== FIN DIAGNÓSTICO ===',
  ];
  return lines.join('\n');
}

export default async function LlamadaPage({ params }: { params: Promise<{ id: string }> }) {
  const { id: idStr } = await params;
  const callId = Number(idStr);
  if (!Number.isInteger(callId)) notFound();

  const [call, economics, componentes, aiUsage, related] = await Promise.all([
    getCallDetail(callId), getCallEconomics(callId), getCallCostComponents(callId), getCallAIUsageEvents(callId), getCallRelated(callId),
  ]);
  if (!call) notFound();

  const tabs = [
    { value: 'conversacion', label: 'Conversación', icon: MessageSquare },
    { value: 'log', label: 'Log técnico', icon: Terminal },
    { value: 'metricas', label: 'Métricas', icon: BarChart3 },
    { value: 'costes', label: 'Costes', icon: DollarSign },
    { value: 'relacionado', label: 'Relacionado', icon: Link2 },
  ];

  const diagnostico = buildDiagnostico(call, economics, componentes, call.log_real, call.log_crudo);

  return (
    <div className="workspace">
      <div className="topbar">
        <div>
          <h1>Llamada #{call.id}</h1>
          <p className="lede">{call.restaurant_name} · {call.telefono} · <StatusBadge variant={estatusColor(call.estado)} label={CALL_STATUS[call.estado] ?? call.estado} /></p>
        </div>
        <div className="topbar-actions">
          <button className="button button-quiet button-small" onClick={() => { navigator.clipboard.writeText(diagnostico); }}>
            <Copy size={14} /> Copiar diagnóstico
          </button>
          <Link className="button button-quiet button-small" href="/llamadas">← Volver</Link>
        </div>
      </div>

      <CallTabs call={call} economics={economics} componentes={componentes} aiUsage={aiUsage} related={related} />
    </div>
  );
}

function CallTabs({
  call, economics, componentes, aiUsage, related,
}: {
  call: NonNullable<Awaited<ReturnType<typeof getCallDetail>>>;
  economics: Record<string, unknown> | null;
  componentes: Record<string, unknown>[];
  aiUsage: Record<string, unknown>[];
  related: Awaited<ReturnType<typeof getCallRelated>>;
}) {
  return (
    <>
      <nav className="tab-bar" aria-label="Secciones">
        {[
          { value: 'conversacion', label: 'Conversación' },
          { value: 'log', label: 'Log técnico' },
          { value: 'metricas', label: 'Métricas' },
          { value: 'costes', label: 'Costes' },
          { value: 'relacionado', label: 'Relacionado' },
        ].map((t) => (
          <a key={t.value} href={`#${t.value}`} className="tab" onClick={(e) => { e.preventDefault(); document.getElementById(t.value)?.scrollIntoView({ behavior: 'smooth' }); }}>
            {t.label}
          </a>
        ))}
      </nav>

      {/* Conversación */}
      <section id="conversacion" className="section" style={{ marginTop: 0 }}>
        <div className="section-head"><div><h2>Conversación</h2></div></div>
        {call.log_crudo ? (
          <ConversationView rawLog={call.log_crudo} />
        ) : (
          <div className="empty">No hay transcripción disponible para esta llamada.</div>
        )}
      </section>

      {/* Log técnico */}
      <section id="log" className="section">
        <div className="section-head">
          <div><h2>Log técnico</h2></div>
          <button className="button button-quiet button-small" onClick={() => { call.log_real && navigator.clipboard.writeText(call.log_real); }}>
            <Copy size={14} /> Copiar log
          </button>
        </div>
        {call.log_real ? (
          <div className="log-viewer" dangerouslySetInnerHTML={{ __html: highlightLog(call.log_real) }} />
        ) : (
          <div className="empty">No hay log técnico disponible.</div>
        )}
      </section>

      {/* Métricas */}
      <section id="metricas" className="section">
        <div className="section-head"><div><h2>Métricas</h2></div></div>
        <div className="detail-grid">
          <div className="detail-item"><label>Estado</label><span>{CALL_STATUS[call.estado] ?? call.estado}</span></div>
          <div className="detail-item"><label>Duración</label><span>{call.finalizada_en ? formatDuration((new Date(call.finalizada_en).getTime() - new Date(call.iniciada_en).getTime()) / 1000) : 'En curso'}</span></div>
          <div className="detail-item"><label>Turnos</label><span>{call.numero_turnos}</span></div>
          <div className="detail-item"><label>Latencia saludo</label><span>{call.latencia_saludo_inicial_s != null ? call.latencia_saludo_inicial_s.toFixed(2) + 's' : '—'}</span></div>
          <div className="detail-item"><label>Latencia media</label><span>{call.latencia_media_turno_s != null ? call.latencia_media_turno_s.toFixed(2) + 's' : '—'}</span></div>
          <div className="detail-item"><label>Latencia mín</label><span>{call.latencia_min_turno_s != null ? call.latencia_min_turno_s.toFixed(2) + 's' : '—'}</span></div>
          <div className="detail-item"><label>Latencia máx</label><span>{call.latencia_max_turno_s != null ? call.latencia_max_turno_s.toFixed(2) + 's' : '—'}</span></div>
          <div className="detail-item"><label>CallSid</label><span style={{ fontFamily: 'var(--mono)', fontSize: 12 }}>{call.call_sid ?? '—'}</span></div>
          <div className="detail-item"><label>Transferida a</label><span>{call.transferida_a ?? '—'}</span></div>
          <div className="detail-item"><label>Código reserva</label><span>{call.codigo_reserva ?? '—'}</span></div>
        </div>
      </section>

      {/* Costes */}
      <section id="costes" className="section">
        <div className="section-head"><div><h2>Costes</h2></div></div>
        {economics ? (
          <>
            <div className="grid grid-4" style={{ marginBottom: 16 }}>
              <div className="stat"><span className="meta">Coste total</span><strong>{formatMoney(Number(economics.total_call_cost ?? 0))}</strong></div>
              <div className="stat"><span className="meta">Coste directo</span><strong>{formatMoney(Number(economics.direct_cost ?? 0))}</strong></div>
              <div className="stat"><span className="meta">Coste asignado</span><strong>{formatMoney(Number(economics.allocated_cost ?? 0))}</strong></div>
              <div className="stat"><span className="meta">Estado</span><strong>{CALL_ECONOMICS_STATUS[String(economics.status)] ?? String(economics.status)}</strong><small>Base: {COST_BASIS[String(economics.cost_basis)] ?? String(economics.cost_basis)}</small></div>
            </div>
            {economics.last_error ? <div className="notice danger" style={{ marginBottom: 16 }}>{String(economics.last_error)}</div> : null}
          </>
        ) : <div className="empty">No hay datos económicos para esta llamada.</div>}

        {componentes.length > 0 && (
          <div style={{ marginTop: 16 }}>
            <div className="section-head"><div><h3>Desglose de componentes</h3></div></div>
            <div className="rule-table">
              <div className="table-row table-head table-row-5">
                <span>Proveedor</span><span>Servicio</span><span>Cantidad</span><span>Importe</span><span>Precisión</span>
              </div>
              {componentes.map((c: Record<string, unknown>) => (
                <div className="table-row table-row-5" key={String(c.id)}>
                  <span>{String(c.provider)}</span>
                  <span>{String(c.service)}</span>
                  <span>{c.quantity != null ? `${Number(c.quantity)} ${String(c.quantity_unit ?? '')}` : '—'}</span>
                  <span className="price">{formatMoney(Number(c.reporting_amount ?? 0))}</span>
                  <span>{ACCURACY[String(c.accuracy)] ?? String(c.accuracy)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {aiUsage.length > 0 && (
          <div style={{ marginTop: 16 }}>
            <div className="section-head"><div><h3>Uso de IA (Gemini)</h3></div></div>
            <div className="rule-table">
              <div className="table-row table-head"><span>Sesión/Evento</span><span>Modelo</span><span>Tokens texto (in/out)</span><span>Tokens audio (in/out)</span><span>Total</span></div>
              {aiUsage.map((ev: Record<string, unknown>) => (
                <div className="table-row" key={String(ev.id)}>
                  <span>Sesión {String(ev.session_index)} · Evento {String(ev.event_index)}</span>
                  <span>{String(ev.model)}</span>
                  <span>{String(ev.input_text_tokens)} / {String(ev.output_text_tokens)}</span>
                  <span>{String(ev.input_audio_tokens)} / {String(ev.output_audio_tokens)}</span>
                  <span>{String(ev.total_tokens)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Relacionado */}
      <section id="relacionado" className="section">
        <div className="section-head"><div><h2>Relacionado</h2></div></div>
        <div className="detail-grid">
          {related.reserva && (
            <div className="detail-item" style={{ gridColumn: '1 / -1' }}>
              <label>Reserva asociada</label>
              <span>#{String(related.reserva.id)} · {RESERVA_ESTADO[String(related.reserva.estado)] ?? related.reserva.estado} · {String(related.reserva.nombre)} · {String(related.reserva.telefono)}</span>
            </div>
          )}
          {related.notifications.length > 0 && (
            <div className="detail-item" style={{ gridColumn: '1 / -1' }}>
              <label>Eventos de notificación ({related.notifications.length})</label>
              {related.notifications.slice(0, 10).map((n: Record<string, unknown>) => (
                <div key={String(n.id)} style={{ fontSize: 13, marginTop: 4, color: 'var(--muted)' }}>
                  {formatDateTime(String(n.created_at))} · {String(n.event_type)} · {String(n.origin)}
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </>
  );
}

function ConversationView({ rawLog }: { rawLog: string }) {
  const turns = rawLog.split('\n').filter((l) => l.trim()).map((line) => {
    const trimmed = line.trim();
    const isClient = /^(Cliente|Client|Caller)\s*[:]/i.test(trimmed);
    const isAssistant = /^(Alchi|Assistant|Asistente|AI)\s*[:]/i.test(trimmed);
    const role = isClient ? 'client' : isAssistant ? 'assistant' : 'system';
    const text = trimmed.replace(/^(Cliente|Alchi|Assistant|Asistente|Client|Caller|AI|Bot|Agente)\s*[:]\s*/i, '');
    return { role, text };
  });

  return (
    <div className="conversation">
      {turns.map((turn, i) => (
        <div key={i} className={`conversation-turn conversation-turn-${turn.role}`}>
          <div className="conversation-role">
            {turn.role === 'client' ? 'Cliente' : turn.role === 'assistant' ? 'Alchi' : 'Sistema'}
          </div>
          <div className={`conversation-bubble conversation-bubble-${turn.role}`}>
            {turn.text}
          </div>
        </div>
      ))}
    </div>
  );
}

function highlightLog(log: string): string {
  const escaped = log
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  const highlighted = escaped
    .replace(/^(.*ERROR.*)$/gm, '<span class="log-line-error">$1</span>')
    .replace(/^(.*WARNING.*)$/gm, '<span class="log-line-warning">$1</span>')
    .replace(/^(.*Exception.*)$/gm, '<span class="log-line-error log-line-highlight">$1</span>')
    .replace(/^(.*Traceback.*)$/gm, '<span class="log-line-error log-line-highlight">$1</span>');

  return highlighted;
}
