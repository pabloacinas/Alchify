# Alchify Aplicación

Cliente operativo para personal de restaurantes. El código está en `Web/`:
Expo 57, React Native, TypeScript y Expo Router, con exportación web a Vercel y
perfiles EAS para APK Android y AAB. La web publicada y una APK instalada son
artefactos distintos: los cambios nativos requieren otra compilación.

## Funciones actuales

- Agenda, alta, modificación, cancelación y finalización de reservas.
- Mesas y ocupación presencial, asignación automática/manual y planos editables.
- Avisos compartidos de reservas y pedidos, con acciones según el estado vigente.
- Aceptación/rechazo de solicitudes de reserva desde Avisos, comprobando disponibilidad
  y motivo de rechazo; aceptación y avance de pedidos sin asignar mesas.
- Carta completa, precios, aliases y los indicadores independientes de producto
  activo/disponible para pedidos. Acceso: **Ajustes → Carta**.
- Detalle de pedido con comanda histórica, total, pago presencial y dirección para domicilio.
- Documentos, menú del día, cuenta, consumo y preferencias push.

Las ubicaciones y el nombre visible proceden del restaurante autenticado, no de
un inventario común. `alchi-burger` es un identificador técnico; el nombre visible
puede ser El Alquimista sin crear otro tenant.

## Desarrollo

Sigue primero [el arranque local](../docs/docker-arranque-local.md) para preparar
PostgreSQL, esquema, tenant, usuario y recursos. Compose no crea esos datos por sí solo.

Desde la raíz del repositorio, en otra terminal:

```powershell
cd AlchifyAplicacion/Web
Copy-Item .env.example .env.local
npm install
npm run web
```

El usuario de personal determina internamente el backend. La configuración está en
`Web/src/config/restaurants.ts`; `EXPO_PUBLIC_API_URL` cambia el destino incorporado
de Alchi Burger, mientras `EXPO_PUBLIC_RESTAURANTS_JSON` sustituye la lista completa.
Las variables públicas se incorporan en la compilación y nunca contienen secretos.
No existe un único dominio de API obligatorio para todos los restaurantes.

## Comprobaciones y publicación

Desde `Web/`:

```powershell
npm run lint
npm run typecheck
npm test
npm run export:web
```

La exportación queda en `Web/dist`. La publicación habitual es la integración Git
de Vercel descrita en [build.md](../docs/build.md). Publicar primero esquema y
backend cuando cambien sus contratos. Las URLs de detalle usan consulta,
por ejemplo `/reserva?id=123` y `/pedido?id=456`.

El token de acceso web reside en memoria y la renovación usa cookie HttpOnly;
no hay caché offline de datos personales. CORS permite los orígenes de la app,
no una lista de destinos backend. Para producción se necesitan cookies seguras.

El [README del cliente](Web/README.md) detalla las pantallas y las
[instrucciones Android](Web/docs/APK_PRIVADA_ANDROID.md) explican firma, EAS,
publicación de la descarga y push nativo. No utilizar contraseñas de ejemplo
como credenciales de un restaurante público.
