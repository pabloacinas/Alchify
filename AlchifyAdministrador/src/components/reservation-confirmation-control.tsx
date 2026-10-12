'use client';

import { useEffect, useRef, useState } from 'react';
import { getReservationConfirmation, saveReservationConfirmation } from '@/server/reservation-confirmation';

export function ReservationConfirmationControl({ restaurantId }: { restaurantId: string }) {
  const [data, setData] = useState<{ required: boolean; enabled: boolean } | null>(null);
  const [modal, setModal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    let active = true;
    getReservationConfirmation(restaurantId).then((value) => { if (active) setData(value); }).catch(() => { if (active) setMessage('No se pudo consultar la política de reservas.'); });
    return () => { active = false; };
  }, [restaurantId]);
  useEffect(() => { if (modal) dialog.current?.showModal?.(); else dialog.current?.close?.(); }, [modal]);
  async function save() {
    if (!data) return;
    setBusy(true); setMessage('');
    try {
      const result = await saveReservationConfirmation(restaurantId, !data.required, data.required);
      if ('error' in result) { setMessage(result.error); return; }
      setData(result); setModal(false); setMessage('Cambio aplicado a las nuevas reservas de IA.');
    } catch { setMessage('No se pudo guardar. Recarga para comprobar el estado actual.'); }
    finally { setBusy(false); }
  }
  return <section className="section">
    <h2>Solicitudes de reservas de la IA</h2>
    <p>{data ? data.enabled ? data.required ? 'Activadas: el restaurante debe aceptar o rechazar cada solicitud.' : 'Desactivadas: las reservas se confirman automáticamente si hay disponibilidad.' : 'En modo integrado, el proveedor externo gestiona las reservas.' : 'Consultando configuración…'}</p>
    <button type="button" className="button button-primary" disabled={!data?.enabled || busy} onClick={() => { setMessage(''); setModal(true); }}>{data?.required ? 'Desactivar solicitudes' : 'Activar solicitudes'}</button>
    <p role="status">{message}</p>
    <dialog ref={dialog} onCancel={(event) => { if (busy) event.preventDefault(); else setModal(false); }} aria-labelledby="confirmation-title" style={{ maxWidth: 520, padding: 24 }}>
      <h2 id="confirmation-title">{data?.required ? 'Desactivar solicitudes' : 'Activar solicitudes'}</h2>
      <p>{data?.required ? 'Las nuevas reservas de voz, WhatsApp y asistente textual se confirmarán automáticamente y asignarán mesas si hay disponibilidad.' : 'Las nuevas reservas de voz, WhatsApp y asistente textual quedarán pendientes en Avisos, sin asignar ni bloquear mesas y sin enviar un comprobante. El restaurante deberá aceptarlas o rechazarlas; al aceptar se comprobará la disponibilidad y se asignarán mesas.'}</p>
      <p>Las solicitudes existentes seguirán pendientes. Las reservas ya confirmadas y las creadas por el personal conservarán su funcionamiento. El cambio se aplica al confirmar este aviso.</p>
      <p role="alert">{message}</p>
      <button type="button" className="button button-quiet" disabled={busy} onClick={() => setModal(false)}>Cancelar</button>{' '}
      <button type="button" className="button button-primary" disabled={busy} onClick={() => void save()}>{busy ? 'Guardando…' : 'Confirmar cambio'}</button>
    </dialog>
  </section>;
}
