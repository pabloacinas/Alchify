import type { NotificationItem } from '@/types/api';

export function notificationKey(item: NotificationItem) {
  return item.pedido_id ? `pedido:${item.pedido_id}` : `aviso:${item.id}`;
}

export function mergeNotifications(current: NotificationItem[], incoming: NotificationItem[]) {
  const merged = new Map(current.map(item => [notificationKey(item), item]));
  for (const item of incoming) {
    const key = notificationKey(item);
    const previous = merged.get(key);
    const version = Number(item.entidad_actual?.version ?? item.datos.version ?? 0);
    const previousVersion = Number(previous?.entidad_actual?.version ?? previous?.datos.version ?? 0);
    if (previous && item.pedido_id && version < previousVersion) continue;
    if (previous && (Date.parse(item.creada_en) < Date.parse(previous.creada_en) ||
      (Date.parse(item.creada_en) === Date.parse(previous.creada_en) && item.id < previous.id))) continue;
    merged.set(key, { ...item, leida: item.leida || (previous?.id === item.id && previous.leida) });
  }
  return [...merged.values()].sort((a, b) =>
    Date.parse(b.creada_en) - Date.parse(a.creada_en) || b.id - a.id);
}
