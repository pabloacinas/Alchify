# Operación multi-restaurante

## Arquitectura e aislamiento

Cada servicio Cloud Run atiende un único restaurante. `RESTAURANT_ID` no se
acepta desde peticiones públicas: se fija en la revisión y se incluye en JWT,
consultas, escrituras y logs.

PostgreSQL protege cada tabla funcional mediante:

1. `restaurant_id NOT NULL` y FK a `restaurantes`.
2. FKs compuestas que impiden relaciones cruzadas.
3. Restricciones e índices con ámbito de restaurante.
4. Filtros ORM automáticos y filtros de repositorio.

RLS se mantiene desactivada para que la operación directa de la base no oculte
filas. El aislamiento se aplica en el servicio Cloud Run, que fija un único
`RESTAURANT_ID`, y mediante filtros, FKs compuestas y constraints.

## Migración inicial de Alchi Burger

1. Crear un backup restaurable y registrar recuentos de todas las tablas.
2. Subir a su bucket el prompt, instrucciones, carta/horario y un único WAV en
   las rutas registradas por la migración. Los antiguos recursos siguen
   disponibles en el commit anterior de Git si todavía deben copiarse.
3. Pausar webhooks y escrituras del servicio actual.
4. Ejecutar una sola vez el Job `alchify-migrate-economics` con `alembic upgrade head`.
5. Verificar que todas las filas contienen `restaurant_id='alchi-burger'`, que
   no existen huérfanas y que `alembic_version` coincide con
   `Config.EXPECTED_SCHEMA_REVISION`.
6. Desplegar la nueva imagen con `RESTAURANT_ID=alchi-burger`, el bucket y sus
   secretos; comprobar `/health/ready`, login, disponibilidad, reserva y llamada.
7. Reactivar los webhooks.

La migración no tiene downgrade destructivo. Ante un fallo previo a la
reapertura se restaura el backup; después de reabrir se aplica una corrección
hacia delante para no perder nuevas reservas.

## Alta de otro restaurante

Sigue [alta-nuevo-cliente.md](alta-nuevo-cliente.md), que recoge el procedimiento
vigente y la copia desde `alchify-alchi-burger`:

1. Crear un bucket exclusivo y copiar/preparar prompt, instrucciones y contexto.
   El WAV solo es necesario con `SALUDO_GRABACION=false`.
2. Preparar un manifiesto actual y aplicar la configuración del tenant, sin
   DDL ni datos operativos de otro restaurante. Crear un usuario propio.
3. Reutilizar la cuenta runtime y variables actuales si se solicita una copia;
   no es obligatorio crear otra cuenta ni migrar credenciales a Secret Manager.
4. Conceder `roles/storage.objectUser` sobre el bucket al runtime y al
   administrador. Comprobar Cloud SQL Client y Vertex AI para la cuenta runtime.
5. Copiar el servicio con el mismo digest y configuración, cambiando identidad,
   bucket y host. Verificar revisión, tráfico y salud antes de conectar canales.
6. Crear Job/Scheduler económicos y registrar el destino en workflow y
   administrador; añadir el enrutamiento de personal y publicar cuando proceda.
   Twilio puede personalizarse después en una copia provisional.

Si se pide un alta vacía, sigue la sección **Elegir el alcance del alta** de
la guía: tenant inactivo, bucket y colecciones vacíos, usuario propio, canales
desactivados y configuración manual posterior desde el administrador.
Los defaults numéricos obligatorios deben revisarse. La excepción de onboarding
del workflow está implementada actualmente para La Chalana y Artesa Ferrol; otro restaurante
vacío necesita su propia incorporación a esa selección, además del marcador.

## Recursos y prompt

`restaurant_resources` permite `system_prompt`, `restaurant_instructions`,
`context_document` y `greeting_audio`. Los objetos pueden llevar SHA-256. El
arranque falla si falta un recurso obligatorio, hay más de un prompt/saludo, el
PDF no es legible, el WAV no es válido o el prompt usa placeholders distintos de:

`restaurant_name`, `assistant_name`, `current_datetime`, `weekday`, `locations`,
`schedule_context`, `documents_context`, `specific_instructions`.

Las reglas de seguridad y uso de herramientas se añaden desde el núcleo y no
pueden reemplazarse desde Storage.

## Cambios y rollback de configuración

### Planos físicos desde Mesas

La aplicación guarda un plano por ubicación mediante
`/api/v1/ubicaciones/{id}/plano`. El tenant viene exclusivamente de la revisión
y de la sesión autenticada; las peticiones no aceptan `restaurant_id`.
La geometría queda en PostgreSQL y las imágenes privadas se guardan bajo
`floor-plans/{RESTAURANT_ID}/` en el bucket exclusivo del restaurante.
No forman parte del manifiesto conversacional ni del prompt.

La cuenta de servicio necesita `roles/storage.objectUser` únicamente en su
bucket, igual que para editar documentos. El backend entrega las imágenes
con autenticación y `Cache-Control: private, no-store`; no hay que hacer
público el bucket ni cambiar CORS de Cloud Storage. Antes de habilitar la
función, aplicar la migración, verificar `/health/ready`, publicar la app y
comprobar el guardado y lectura desde dos dispositivos. No se necesitan
nuevas variables de entorno.

### Documentos desde Ajustes

La aplicación gestiona exclusivamente recursos `context_document` del tenant
autenticado mediante `/api/v1/documentos`. Los archivos nuevos se guardan en
`context/*.txt` y se registran en `restaurant_resources`; no existe una tabla
adicional. `context/menu_del_dia.txt` es el formato antiguo. El menú se gestiona
mediante `/api/v1/ajustes/menu-del-dia`: guardar crea/actualiza
`context/menu_del_dia.md` y desactiva el TXT conservándolo como respaldo.
La transcripción multipart en `/api/v1/ajustes/menu-del-dia/transcribir` usa
Vertex AI (ADC, `roles/aiplatform.user`, `GEMINI_MENU_MODEL` y
`GEMINI_MENU_LOCATION`) sin persistir la foto ni publicar el resultado.
Publicar backend antes de la app; no necesita migración de esquema.
Los PDF se muestran
para consulta y los textos `.txt` y `.md` se pueden editar.

El backend comprueba el manifiesto al construir nuevas instrucciones del
asistente. Los cambios hechos en Ajustes llegan a nuevas conversaciones en todas
las instancias sin reiniciar Cloud Run; una llamada en curso conserva su prompt.
La cuenta de servicio de cada restaurante necesita `roles/storage.objectUser`
solamente en su bucket. El alta de clientes debe otorgarlo antes de habilitar
la edición en la app.

El administrador accede a esos mismos recursos desde el detalle de cada
restaurante. Su identidad WIF necesita `roles/storage.objectUser` en cada bucket
administrado; la lectura del nombre del bucket usa el servicio Cloud Run de ese
restaurante. Sus cambios quedan en `admin_audit_log` y siguen el mismo flujo de
contexto para conversaciones nuevas.

Los datos generales (nombre, zona horaria, correo, duración de reserva y máximo
de personas) se pueden editar desde Ajustes con el usuario autenticado del
restaurante. El backend los guarda en `restaurantes` para el tenant fijado por
`RESTAURANT_ID` y las instancias refrescan esos campos cada 30 segundos.
La duración efectiva procede exclusivamente de PostgreSQL; las variables
históricas de duración están retiradas. Voz, modo de saludo y transferencia se
gestionan exclusivamente desde **Configuración → Variables de entorno de Cloud Run** del
administrador y se activan mediante una revisión de Cloud Run. Las columnas
históricas `assistant_*` no alteran el runtime; el endpoint de escritura desde
la aplicación de personal se ha retirado. El saludo pregrabado requiere un
WAV válido; al cambiar la voz, comprobar sus variantes y el respaldo general.

Los documentos `.md` muestran una previsualización formateada junto al editor;
el archivo guardado conserva el Markdown original.

- BD: modificar dentro de una transacción y crear una nueva revisión.
- Storage: subir el objeto, actualizar su checksum si se usa y crear una revisión.
- Secret Manager: crear versión, probar una revisión sin tráfico y migrar tráfico.
- Rollback: devolver tráfico a la revisión previa mientras la BD siga siendo
  compatible; para recursos, restaurar la generación anterior y reiniciar.

Nunca ejecutar Alembic desde los servicios. Existe un único Job de migración por
base compartida.


## Pedidos y nuevas altas

El tenant fija catálogo, pedidos, líneas, eventos y entregas mediante sus filtros
y FKs compuestas. No se comparte una carta entre restaurantes por compartir la
imagen o base física. La carga de productos y su disponibilidad es independiente
del contexto documental. El bootstrap no importa productos ni pedidos.

Al copiar un servicio con pedidos activos, desactivar expresamente ambas
modalidades en el nuevo tenant hasta revisar su carta y condiciones. No copiar
mínimos, Content SID o políticas del origen como si fueran acuerdos del cliente.
`ORDERS_*` no admite el override BD de las políticas de reservas. El mínimo es
común inicialmente; desactivar una modalidad conserva gestión e histórico.

Crear despacho periódico de notificaciones por restaurante además del Job/Scheduler
económico. Es necesario para push, reintentos y respuestas de pedidos por WhatsApp.
Ver [alta-nuevo-cliente.md](alta-nuevo-cliente.md) y [pedidos.md](pedidos.md).

El modo `integrated` se conserva como compatibilidad obsoleta de reservas;
no se usa para nuevas capacidades de pedidos. Las interfaces compartidas no
convierten a clínicas en otro tenant de restaurantes: usa paquete y BD separados.
