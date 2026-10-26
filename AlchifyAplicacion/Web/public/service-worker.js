self.addEventListener('push', (event) => {
  const payload = event.data ? event.data.json() : {};
  const data = payload.data || {};
  event.waitUntil(self.registration.showNotification(payload.title || 'Alchify', {
    body: payload.body || 'Hay una novedad en las reservas.',
    icon: '/favicon.png',
    badge: '/favicon.png',
    tag: data.notification_id ? `alchify-${data.notification_id}` : 'alchify',
    renotify: true,
    silent: payload.sound === null,
    data: { url: data.pedido_id ? `/pedido?id=${data.pedido_id}` : data.reserva_id ? `/reserva?id=${data.reserva_id}&from=notificaciones` : '/notificaciones' },
  }));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const target = new URL(event.notification.data?.url || '/notificaciones', self.location.origin).href;
  event.waitUntil(clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windows) => {
    const existing = windows.find((client) => 'focus' in client);
    if (existing) { existing.navigate(target); return existing.focus(); }
    return clients.openWindow(target);
  }));
});
