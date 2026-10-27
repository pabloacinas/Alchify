import type { NotificationItem } from '../src/types/api';

export function notice(overrides: Partial<NotificationItem> = {}): NotificationItem {
  return {
    id: 10, reserva_id: null, pedido_id: 7, tipo_gestion: 'pedido', tipo: 'solicitud',
    origen: 'voz', creada_en: '2026-10-27T12:00:00Z', leida: false, leida_en: null,
    entidad_actual: { tipo: 'pedido', id: 7, estado: 'pendiente', version: 1, modalidad: 'recogida', acciones: ['aceptacion', 'rechazo'] },
    datos: { nombre: 'Pablo', referencia: 'P-166556', telefono: '684633443', modalidad: 'recogida', total_centimos: 5150, origen: 'voz', estado: 'pendiente', version: 1 },
    ...overrides,
  };
}

export function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((done, fail) => { resolve = done; reject = fail; });
  return { promise, resolve, reject };
}
