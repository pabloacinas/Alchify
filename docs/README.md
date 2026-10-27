# Documentación de Alchify

Guías contrastadas con el código versionado el **27 de octubre de 2026**.
Los valores por defecto del repositorio no son una lectura de la configuración
efectiva de cada restaurante. Consulta el administrador antes de operar producción.

## Alta y operación de restaurantes

1. [Alta de un nuevo cliente](alta-nuevo-cliente.md): identidad, datos, bucket,
   servicio, usuario, enrutamiento, canales, carta, pedidos y tareas periódicas.
2. [Operación multi-restaurante](multi-restaurant.md): aislamiento y fuentes de verdad.
3. [Pedidos](pedidos.md): carta estructurada, estados, confirmación y mensajería.
4. [Reservas](reservas.md) y [WhatsApp](whatsapp-chatbot.md): contratos de cada flujo.
5. [Catálogo de variables](environment-catalog.md): dónde configurar cada política.

Alta pendiente de configuración: [Artesa Ferrol](alta-artesa-ferrol.md).

## Arquitectura, datos y publicación

- [Arquitectura y estructura del repositorio](arquitectura.md).
- [Modelo de datos](modelo-de-datos.md) y [operaciones de base de datos](database-operations.md).
- [Pruebas y verificación](pruebas.md).
- [Publicación habitual](build.md), [infraestructura Cloud Run](cloud-run.md)
  y [arranque local](docker-arranque-local.md).
- [Fechas y zonas horarias](politica-fechas.md).
- [Planes y consumo](planes-y-consumo.md), [suscripciones y pagos](tutorial-suscripciones-y-pagos.md)
  y [economía de llamadas](../Restaurantes/RestaurantesBackend/docs/call-economics.md).

## Componentes

- [Backend de restaurantes](../Restaurantes/RestaurantesBackend/README.md).
- [Aplicación del personal](../AlchifyAplicacion/README.md).
- [Administrador](../AlchifyAdministrador/README.md) y [guía operativa](../AlchifyAdministrador/docs/operacion.md).
- [Web pública](../AlchifyWeb/README.md): sus demos son independientes del backend.
- [Simulador](../Restaurantes/RestaurantesRealtimeTest/README.md): base desechable y transportes simulados.
- [Clínicas](../Clinicas/ClinicasBackend/README.md): paquete, base lógica y publicación separados.

## Documentos históricos

Los `PLAN_*`, informes de incidentes, auditorías fechadas y casos de altas
concretas conservan la evidencia de su fecha. Sus revisiones, pruebas, destinos,
tarifas y comandos antiguos no son instrucciones vigentes. Las guías anteriores
prevalecen sobre esos documentos. El modo `integrated` permanece como compatibilidad
obsoleta en código; los pedidos nuevos se desarrollan exclusivamente en `complete`.

El plan de Video Studio y su workflow son referencias conservadas; la carpeta
`AlchifyVideoStudio/` no está incluida en este checkout. Tampoco hay un paquete
`AlchifyMCP/` versionado aquí. No ejecutar sus comandos como si estuvieran presentes.

La [revisión documental](revision-documentacion-2026-10-27.md) registra el alcance,
las correcciones y las limitaciones de esta pasada.
