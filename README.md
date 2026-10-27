# Alchify

Monorepositorio organizado por sectores. Restaurantes dispone de backend propio,
aplicación del personal, administrador y web. Clínicas tiene un backend independiente;
las interfaces actuales siguen conectadas a restaurantes.

## Componentes presentes

- `Restaurantes/RestaurantesBackend/`: FastAPI, reservas, carta y pedidos, autenticación,
  Gemini Live, Twilio, avisos, consumo y costes. Alembic es la autoridad de su esquema.
- `Restaurantes/RestaurantesRealtimeTest/`: simulador aislado de voz y WhatsApp.
- `AlchifyAplicacion/Web/`: Expo universal para personal; web en Vercel y compilaciones EAS.
- `AlchifyAdministrador/`: Next.js para configuración, planes, suscripciones, pagos,
  consumo y auditoría; acceso a Cloud SQL solo desde servidor.
- `AlchifyWeb/`: web pública, demos locales y descarga de Android.
- `Clinicas/ClinicasBackend/`: API de citas, voz y WhatsApp con paquete, BD y migraciones propios.
- `docs/`: guías comunes. Los paquetes MCP, Video Studio y Negocio citados en
  referencias históricas no están incluidos en este checkout.

## Documentación y operación

Empieza por el [índice de documentación](docs/README.md). Las referencias principales son:

- [Alta de un restaurante](docs/alta-nuevo-cliente.md).
- [Arquitectura y estructura](docs/arquitectura.md).
- [Modelo de datos](docs/modelo-de-datos.md) y [operaciones de esquema](docs/database-operations.md).
- [Pedidos](docs/pedidos.md), [reservas](docs/reservas.md) y [WhatsApp](docs/whatsapp-chatbot.md).
- [Publicación](docs/build.md), [variables](docs/environment-catalog.md) y [pruebas](docs/pruebas.md).

Cada restaurante tiene un servicio Cloud Run y bucket propios; comparte imagen y
PostgreSQL con los demás restaurantes. El tenant procede de `RESTAURANT_ID`.
Las políticas `ORDERS_*` son de entorno; la carta autorizada y el histórico son de BD.
Los documentos del restaurante no sustituyen precios, mínimos ni validaciones.

La publicación normal de código usa GitHub Actions para backend y migración global,
y la integración Git de Vercel para frontends. Respetar el orden migración → backend
listo → clientes dependientes: Vercel no espera al workflow por sí solo.
Clínicas tiene un workflow manual y recursos independientes.

Las reglas de trabajo están en [AGENTS.md](AGENTS.md) y sus variantes por componente.
Los planes e informes fechados se conservan como históricos; el código y las guías
vigentes prevalecen. La selección de modelo de desarrollo sigue siendo manual.
