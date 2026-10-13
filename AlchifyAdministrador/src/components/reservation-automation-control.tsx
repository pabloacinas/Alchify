"use client";
import { useEffect, useState } from 'react';
import { getReservationAutomation, saveReservationAutomation, type AutomationPolicy } from '@/server/reservation-automation';
export function ReservationAutomationControl({ restaurantId }: { restaurantId: string }) {
  const [saved, setSaved] = useState<AutomationPolicy | null>(null);
  const [maximum, setMaximum] = useState(''); const [minutes, setMinutes] = useState('');
  const [enabled, setEnabled] = useState(false); const [busy, setBusy] = useState(false); const [message, setMessage] = useState('');
  useEffect(() => { let active = true;
    getReservationAutomation(restaurantId).then((p) => { if (active) { setSaved(p); setMaximum(String(p.max_people)); setMinutes(String(p.notice_minutes)); setEnabled(p.notice_enabled); } }).catch(() => { if (active) setMessage('No se pudo cargar la configuración del asistente.'); });
    return () => { active = false; };
  }, [restaurantId]);
  async function save() {
    if (!saved) return;
    const values = { max_people: Number(maximum), notice_minutes: Number(minutes), notice_enabled: enabled };
    if (!maximum.trim() || !minutes.trim() || !Number.isInteger(values.max_people) || values.max_people < 0 || values.max_people > 1000 || !Number.isInteger(values.notice_minutes) || values.notice_minutes < 0 || values.notice_minutes > 525600 || (enabled && values.notice_minutes === 0)) { setMessage('Revisa las personas y los minutos. Con antelación activada, indica al menos un minuto.'); return; }
    setBusy(true); setMessage('');
    try { const result = await saveReservationAutomation(restaurantId, values, saved); if ('error' in result) setMessage(result.error || 'No se pudo guardar.'); else { setSaved(result.values); setMessage('Configuración guardada.'); } }
    catch { setMessage('No se pudo guardar. Recarga para comprobar el estado.'); } finally { setBusy(false); }
  }
  return <section className="section" style={{ marginBottom: 20 }}><h2>Reservas del asistente</h2>
    <label className="field" style={{ maxWidth: 420 }}>Máximo de personas por reserva del asistente<input type="number" min="0" max="1000" value={maximum} disabled={!saved || busy} onChange={(e) => setMaximum(e.target.value)} /></label>
    <p>Se aplica a llamadas y WhatsApp. Los grupos mayores deben contactar con el local. 0 desactiva este límite.</p>
    <label className="check"><input type="checkbox" checked={enabled} disabled={!saved || busy} onChange={(e) => setEnabled(e.target.checked)} /> Antelación mínima de reserva automática</label>
    <label className="field" style={{ maxWidth: 420 }}>Antelación (minutos)<input type="number" min={enabled ? 1 : 0} max="525600" value={minutes} disabled={!saved || busy} onChange={(e) => setMinutes(e.target.value)} /></label>
    <p>Desmarcada, el asistente puede reservar sin este margen. Se conservan los minutos para volver a activarla.</p>
    <button type="button" className="button button-quiet" disabled={!saved || busy} onClick={save}>{busy ? 'Guardando…' : 'Guardar ajustes del asistente'}</button>
    {message ? <p role="status">{message}</p> : null}
  </section>;
}
