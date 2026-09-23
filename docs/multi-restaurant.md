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
4. Ejecutar una sola vez el Job `alchify-migrate` con `alembic upgrade head`.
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

1. Crear un bucket exclusivo y subir:
   - `prompts/system.md`
   - `instructions/restaurant.md` si aplica
   - uno o varios objetos bajo `context/`
   - `audio/greeting.wav`
2. Copiar y editar `scripts/restaurant.manifest.example.json`.
3. Ejecutar `scripts/bootstrap_restaurant.py` con `RESTAURANT_ID` y credenciales
   administrativas; después crear el primer usuario con `alchify.database.seed`.
4. Crear secretos versionados y una cuenta de servicio exclusiva.
5. Conceder únicamente Cloud SQL Client, Secret Accessor sobre sus secretos y
   Storage Object Viewer sobre su bucket.
6. Desplegar el mismo digest de imagen en `alchify-<restaurant-id>` y apuntar los
   webhooks/números de Twilio a su URL.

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

### Documentos desde Ajustes

La aplicación gestiona exclusivamente recursos `context_document` del tenant
autenticado mediante `/api/v1/documentos`. Los archivos nuevos se guardan en
`context/*.txt` y se registran en `restaurant_resources`; no existe una tabla
adicional. `context/menu_del_dia.txt` usa el mismo contrato. Los PDF se muestran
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

Los datos generales, la voz y el teléfono de transferencia se muestran en modo
consulta. Estos dos últimos siguen fijados por la revisión de Cloud Run; la
app no los actualiza.

- BD: modificar dentro de una transacción y crear una nueva revisión.
- Storage: subir el objeto, actualizar su checksum si se usa y crear una revisión.
- Secret Manager: crear versión, probar una revisión sin tráfico y migrar tráfico.
- Rollback: devolver tráfico a la revisión previa mientras la BD siga siendo
  compatible; para recursos, restaurar la generación anterior y reiniciar.

Nunca ejecutar Alembic desde los servicios. Existe un único Job de migración por
base compartida.
