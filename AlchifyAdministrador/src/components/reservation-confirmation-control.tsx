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
      setData(result); setModal(false); setMessage(result.required ? 'Solicitudes activadas.' : 'Solicitudes desactivadas.');
    } catch { setMessage('No se pudo guardar. Recarga para comprobar el estado actual.'); }
    finally { setBusy(false); }
  }
  return <section className="section">
    <h2>Solicitudes de reservas</h2>
    <p>{data ? data.enabled ? data.required ? 'Activadas: el restaurante debe aceptar o rechazar cada solicitud.' : 'Desactivadas: las reservas se confirman automáticamente si hay disponibilidad.' : 'En modo integrado, el proveedor externo gestiona las reservas.' : 'Consultando configuración…'}</p>
    <button type="button" className="button button-primary" disabled={!data?.enabled || busy} onClick={() => { setMessage(''); setModal(true); }}>{data?.required ? 'Desactivar solicitudes' : 'Activar solicitudes'}</button>
    <p role="status">{message}</p>
    <dialog ref={dialog} onCancel={(event) => { if (busy) event.preventDefault(); else setModal(false); }} aria-labelledby="confirmation-title" style={{ maxWidth: 520, padding: 24 }}>
      <h2 id="confirmation-title">{data?.required ? 'Desactivar solicitudes' : 'Activar solicitudes'}</h2>
      <p>{data?.required ? 'El asistente confirmará las nuevas reservas y asignará las mesas automáticamente, si hay disponibilidad.' : 'Las nuevas reservas del asistente llegarán a Avisos para que las aceptéis o rechacéis. Las mesas se asignarán al aceptar.'}</p>
      <p>Las solicitudes pendientes seguirán en Avisos. Las reservas que añadáis a mano no cambian.</p>
      <p role="alert">{message}</p>
      <button type="button" className="button button-quiet" disabled={busy} onClick={() => setModal(false)}>Cancelar</button>{' '}
      <button type="button" className="button button-primary" disabled={busy} onClick={() => void save()}>{busy ? 'Guardando…' : 'Confirmar cambio'}</button>
    </dialog>
  </section>;
}
