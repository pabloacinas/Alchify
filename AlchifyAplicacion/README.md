# Alchify Aplicación

Cliente universal para el equipo de sala. La primera entrega se ejecuta en web
y el mismo proyecto Expo queda preparado para Android e iOS.

## Arranque local

Primero levanta el backend y PostgreSQL:

```powershell
cd ..\Restaurantes\RestaurantesBackend
docker compose up -d --build
Invoke-RestMethod http://localhost:8080/health/ready
```

Después inicia el cliente:

```powershell
cd ..\AlchifyAplicacion\Web
Copy-Item .env.example .env.local
npm install
npm run web
```

Abre `http://localhost:8081` y entra con `alchiburger / alchiburger`.

## Funciones operativas

- agenda diaria con búsqueda, filtros y refresco al recuperar el foco;
- alta, detalle y edición completa de reservas;
- asignación automática o manual de mesas de Comedor/Terraza;
- advertencia, no bloqueo, cuando faltan plazas; los solapes siempre se rechazan;
- cancelación lógica y finalización anticipada para liberar mesas;
- aviso opcional al cliente, sin revertir la reserva si el envío falla;
- centro compartido de eventos creados por voz, asistente textual o WhatsApp;
- Web Push con service worker y base Expo Push para los futuros binarios nativos;
- cuenta, cambio de contraseña y cierre de sesión.

El access token web sólo vive en memoria y la renovación usa cookie HttpOnly.
La app no instala caché offline ni guarda reservas o datos personales en el
dispositivo.

## Comandos de calidad y exportación

```powershell
npm run lint
npm run typecheck
npm test
npm run export:web
npx expo-doctor
```

La exportación queda en `Web/dist`. Las rutas son estáticas y el identificador
de reserva viaja como consulta, por ejemplo `/reserva?id=123`.

## Variables del cliente

```dotenv
EXPO_PUBLIC_API_URL=http://localhost:8080
```

Para producción usa `https://api.alchify.co`. El backend debe permitir
únicamente `https://app.alchify.co` en CORS y configurar cookies seguras.

## Despliegue previsto

No se crea infraestructura desde este repositorio. Para una publicación real:

1. Ejecuta PostgreSQL administrado y aplica `alembic upgrade head` antes de
   enviar tráfico a la nueva revisión.
2. Despliega el backend en Cloud Run como `https://api.alchify.co` con secretos
   para PostgreSQL, JWT, VAPID, Twilio y, cuando corresponda, Expo.
3. Sirve `Web/dist` bajo HTTPS en `https://app.alchify.co`.
4. Programa Cloud Scheduler para hacer `POST` a
   `/internal/v1/notificaciones/despachar` con el bearer
   `INTERNAL_DISPATCH_SECRET`.
5. Para Android/iOS, crea el proyecto EAS y configura FCM/APNs. El código usa
   SecureStore y Expo Push, pero su entrega real requiere esas credenciales.

Consulta también [docker-arranque-local.md](../docs/docker-arranque-local.md)
y [PRODUCT.md](PRODUCT.md).

## Verificación manual web

Con backend y cliente activos:

1. inicia sesión y comprueba que la agenda cambia de día y filtra;
2. crea una reserva automática y edita nombre/teléfono;
3. crea otra manual con déficit y confirma la advertencia;
4. intenta reutilizar una mesa ocupada y abre la reserva conflictiva;
5. cancela una reserva y finaliza otra que ya haya comenzado;
6. crea o modifica una reserva desde Alchify y comprueba el badge, la lectura
   compartida y la navegación desde el aviso;
7. bajo HTTPS o localhost con VAPID, activa push mediante el botón y verifica el
   deep link autenticado.

La contraseña inicial conocida es un riesgo aceptado para V1; debe cambiarse
antes de exponer el sistema a usuarios reales.
