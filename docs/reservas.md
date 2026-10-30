# Sistema de reservas

`alchify.reservations.manager.GestorReservas` mantiene la máquina de estados conversacional. `service.py` coordina la persistencia y `validators.py` centraliza las reglas reutilizadas por Gemini Live.

Voz y WhatsApp acceden al motor mediante `ReservationProvider`. El modo
`integrated` está obsoleto y se conserva por compatibilidad; nuevas altas y
pedidos usan `complete`. La sección de integración describe código existente,
no una ampliación recomendada de producto. El modo
`complete` usa `AlchifyReservationProvider`; `integrated` delega en
el provider configurado y no copia las reservas externas a `reservas` ni a
`reservas_mesas`.

En `complete`, la disponibilidad y la asignación de mesas se
resuelven de manera concurrente en PostgreSQL mediante
`alchify.database.repository.PostgresRepository`. Sus zonas, duración base,
límites y reglas horarias proceden del snapshot del restaurante. En
`integrated`, esas reglas las devuelve el provider y el inventario local no
participa en la decisión.

En los modos locales una reserva requiere fecha, hora, personas, ubicación,
nombre y teléfono, y una modificación de los datos de la reserva renueva el código. Cambiar únicamente observaciones conserva código, mesas y comprobante. Un provider externo
puede declarar la zona opcional y conserva su referencia pública; los canales
no reinterpretan ni cambian su capitalización.

## Confirmación opcional y observaciones

Desde **Administrador → Restaurantes → Configuración** y desde **Aplicación →
Ajustes → Configuración general**, «Activar/Desactivar solicitudes» abre un
aviso y guarda únicamente al confirmar. El ajuste se persiste por restaurante
en `restaurantes.reservations_require_confirmation`, con auditoría y detección
de cambios concurrentes. La IA lo consulta en cada operación; no exige reinicio.
Mientras la columna sea NULL se hereda `RESERVATIONS_REQUIRE_CONFIRMATION` de
Cloud Run. Una vez editado desde cualquiera de las interfaces, el valor guardado
tiene prioridad. En modo integrado este control no está disponible.

La revisión `f1b4c5d6e7a8` añade la columna sin cambiar las políticas existentes.
Debe aplicarse antes de publicar los consumidores. Su downgrade se bloquea
si hay políticas guardadas para evitar perder decisiones del restaurante.

`ALCHIFY_MODE` admite únicamente `complete` e `integrated`. `complete`
conserva toda la aplicación y gestiona las reservas propias; `integrated`
delega en el proveedor externo. La confirmación manual se configura por separado.
Los valores de modo no admitidos se rechazan, sin conversiones automáticas.

`RESERVATIONS_REQUIRE_CONFIRMATION` admite `true` o `false` y vale `false` por
defecto. Con `true`, solo las nuevas reservas de IA (voz, WhatsApp y asistente
textual) se guardan como solicitudes pendientes. El personal confirma
directamente. La IA comunica que ha enviado una solicitud, sin prometer una
reserva confirmada. Las solicitudes no ocupan mesas ni envían comprobantes.
Al aceptar, se comprueba disponibilidad y se asignan mesas en la misma reserva,
con bloqueo transaccional. Si no hay capacidad, permanece pendiente para
corregirla o rechazarla. Las modificaciones y cancelaciones de reservas ya
confirmadas mantienen su funcionamiento.

Las solicitudes se consultan en la bandeja de notificaciones, aunque se
desactive la variable. Abren la misma ficha y el mismo formulario que las
reservas normales, con asignación automática o manual. La aceptación recibe
el formulario de reserva en `reserva` y aplica datos, mesas y decisión en una
sola transacción. Comparte los validadores y el selector de mesas con creación
y edición. El rechazo pide un motivo en un modal, sin guardar el borrador ni
necesitar elegir mesas; aceptar no pide comentarios. Los enlaces antiguos
redirigen a notificaciones o a la ficha común. El campo
persistido `confirmacion_manual` distingue su procedencia independientemente
de la configuración actual. La aceptación cuenta una reserva en métricas con
su origen original, y conserva la vinculación con la llamada.

`observaciones` reutiliza la columna de la migración `f7a8b9c0d1e2`: texto
opcional de hasta 1.000 caracteres. Espacios o cadena vacía se guardan como
`null`. En `PATCH`, omitir el campo conserva su contenido y enviar `null` lo
borra. Creación, edición y solicitudes muestran un campo multilinea opcional.

Durante la llamada, la IA recoge necesidades relevantes mencionadas por el
cliente (accesibilidad, carrito, trona, alergias y otras necesidades especiales),
sin inventarlas. Las incluye brevemente una sola vez en el resumen habitual de
la propuesta, para que el cliente pueda corregirlas sin una pregunta adicional.
Acumula necesidades distintas sin duplicarlas y respeta negaciones y correcciones.
Solo ante una ambigüedad clara
que pueda requerir preparación del restaurante formula una pregunta breve y
concreta. Una mención genérica a niños no exige preguntas sistemáticas. Nunca
pregunta por observaciones al final ni solicita un repaso de necesidades.

En voz, el modelo interpreta la conversación completa y envía los datos
estructurados a las herramientas. El orquestador no extrae comensales, horas,
zonas ni intenciones mediante patrones de frases, ni corrige los valores del
modelo a partir de fragmentos de la transcripción. Conserva validación de
contratos, calendario, capacidad, permisos, versiones y operaciones únicas.
Las ambigüedades se resuelven conversacionalmente; los datos conocidos no se
vuelven a pedir. Los bebés que permanezcan en carritos figuran como necesidad
de espacio; quienes ocupen una plaza o trona cuentan en el total de comensales.
Una persona en silla de ruedas cuenta como comensal.

El system prompt distingue comunicar una necesidad de preguntar por una
prestación: se registran carrito, trona o silla de ruedas sin una derivación
automática; solo una consulta expresa sobre servicios requiere una respuesta
basada en información documentada. No se sustituye la respuesta del modelo
por palabras clave de accesibilidad. Los resultados de las herramientas
conservan `requiere_confirmacion_restaurante`: `solicitud_admisible` permite
recoger una solicitud pendiente y no acredita disponibilidad de mesas.
La regla de modo solicitud se compone en `core/prompts.py` para llamadas y
WhatsApp: desde el primer turno no se aseguran mesas, huecos ni disponibilidad,
ni siquiera añadiendo «con confirmación del restaurante». La confirmación del
cliente autoriza enviar los datos; la aceptación del restaurante confirma la
reserva. WhatsApp conserva esta regla aunque trunque un contexto documental
largo y presenta sus propuestas como solicitudes pendientes.
La señal interna `disponible` no se expone al modelo en ese estado en ninguno
de los dos canales, para evitar que la interprete como mesas confirmadas.
El teléfono capturado por Twilio se
usa automáticamente aunque el modelo describa ese origen con palabras en el
campo opcional; solo un número alternativo dictado aporta nuevos dígitos.
Las consultas por teléfono aplican la misma regla: el backend inyecta el caller
ID aunque el modelo omita el campo o lo envíe vacío.
El timeout de audio incomprensible comienza después del fin de la intervención;
una frase larga no se interrumpe mientras el cliente continúa hablando.

`guardar_observaciones` recibe el resumen completo actualizado, sin admitir
un identificador de reserva. El servidor lo vincula al borrador activo o a la
reserva gestionada en la llamada. Abandonar descarta el borrador. Añadir o
corregir observaciones después de confirmar modifica la misma reserva y genera
un evento; repetir el contenido no genera otro. Los cambios efectivos solo de
observaciones conservan código, mesas, horario y comprobante, incluso cuando
el formulario envía todos los campos, y no reenvían mensajes al cliente.

Agenda, ficha y bandeja de notificaciones destacan el contenido
con fondo ámbar y «⚠️ CON OBSERVACIONES», conservando visible el estado. Las
push Web y Expo añaden el distintivo al título habitual y una vista previa de
160 caracteres al cuerpo. Cada evento guarda sus propias observaciones; las
notificaciones históricas no se reconstruyen a partir del contenido actual.

La revisión previa `c8e1f2a3b4d5` añadió `confirmacion_manual` y marcó los
registros del modo anterior, sin añadir otra columna de observaciones.
Su downgrade se bloquea si existen solicitudes nuevas `complete` para impedir
perder su procedencia. La aplicación conserva los contratos de confirmación
manual descritos anteriormente.

La revisión `e0a3b4c5d6f7` completa la retirada del modo anterior: normaliza
sus reservas a `complete` con `confirmacion_manual=true`, conservando todos
los estados, identificadores, códigos, asignaciones, observaciones y decisiones.
La restricción de PostgreSQL admite únicamente `complete` e `integrated`.
El código operativo utiliza exclusivamente `confirmacion_manual` para reconocer
solicitudes. Las migraciones ya aplicadas conservan su historial de actualización.
El downgrade restaura la restricción anterior, pero no intenta reconstruir la
procedencia de reservas ya normalizadas ni cambia su estado o confirmación.

Aplicar primero `e0a3b4c5d6f7` mediante el Job de migraciones, después publicar
backend y administrador. Antes del despliegue, comprobar que los servicios y
sus Jobs declaran un modo admitido; una configuración antigua debe cambiarse
expresamente a `complete` y `RESERVATIONS_REQUIRE_CONFIRMATION=true` para
conservar la revisión manual. La preparación local no aplica esta migración
en producción ni realiza ningún push o despliegue.

## Ocupación manual de mesas

En modo `complete`, `POST /api/v1/reservas/ocupacion` recibe únicamente
`ubicacion_id` y `mesa_pks`. Registra `tipo=ocupacion_manual` desde el instante
actual del servidor hasta la duración configurada para reservas. Usa nombre
`Ocupación manual` y teléfono vacío; no solicita datos del cliente ni envía
notificaciones. La capacidad de las mesas es un valor interno, no un recuento
de clientes. Las reservas existentes reciben `tipo=reserva` por defecto.

Ambos tipos comparten asignación transaccional y exclusión de solapes en
`reservas_mesas`: la disponibilidad del asistente y la creación de reservas
excluyen las ocupaciones durante toda su duración. Una ocupación se rechaza
si alguna mesa está inactiva, pertenece a otra zona o tiene una reserva que
se solapa, incluida una reserva posterior. No se aplican las reglas de fecha
futura, horario de cocina o antelación mínima a una llegada presencial.

`GET /api/v1/disponibilidad/mesas/ahora?ubicacion_id=...` devuelve la ocupación
en el instante actual, incluso fuera del horario de reservas. Los conflictos
incluyen su `tipo`. **Liberar** llama al mismo endpoint de **Finalizar**,
`POST /api/v1/reservas/{id}/finalizacion`, y libera todas las mesas asignadas
al registro. El intervalo deja de bloquear al vencer; las consultas operativas
finalizan los registros vencidos con el mecanismo existente. Las ocupaciones
manuales no se muestran en la agenda de reservas ni en las búsquedas del
asistente por código, nombre o teléfono, ni cuentan en las métricas de reservas.
No se pueden editar ni cancelar como reservas de cliente.

La migración `b7d0e1f2a3b4` debe aplicarse antes de publicar el backend y la
aplicación. Su downgrade se rechaza si existen registros de ocupación manual,
para evitar perder su historial o convertirlo en reservas de clientes.

## Antelación mínima de confirmación automática

En nuevas reservas telefónicas de modos locales, `validar_fecha_hora_reserva`
valida la fecha y, cuando se conoce, la hora antes de pedir personas o zona.
Reutiliza el calendario, horario de cocina y margen de antelación existentes,
sin consultar mesas ni buscar alternativas. Un resultado admisible solo permite
continuar recogiendo datos. No se aplica a modificaciones, cancelaciones ni
proveedores integrados; conserva la exención de solicitudes manuales al margen
de antelación. Las comprobaciones finales de disponibilidad y escritura permanecen.

La hora de llegada debe proceder del cliente. «Hoy para cuatro personas» o
«para comer hoy» no indican una hora: Live debe omitir `hora` en la validación
inicial de fecha, preguntar a qué hora y esperar antes de validar el horario o
pedir zona. La hora actual sirve para resolver «hoy», no para rellenar la llegada;
tampoco se elige una hora típica ni el inicio de cocina. `fecha_admisible` no
significa que se haya validado una hora. El prompt y la declaración de herramientas
refuerzan esta regla; el servidor valida argumentos estructurados, sin interpretar
la transcripción para decidir si el cliente los dijo. En aceptación con voz real,
probar ambas frases, comprobar que la primera validación omite `hora` y que solo
se valida una hora después de recibirla del cliente. Las pruebas locales no
certifican el cumplimiento conversacional del modelo.

`MIN_BOOKING_NOTICE_MINUTES` es un entero no negativo configurado por
restaurante en Cloud Run, desde **Restaurante y reservas** del administrador.
Ausente, vacío o `0` desactiva la restricción. No cambia la disponibilidad ni
las reglas de mesas, zonas, combinaciones, duración o concurrencia.

En `complete` e `integrated`, voz y WhatsApp no confirman una reserva cuya
llegada sea anterior al instante actual más esos minutos. La igualdad está
permitida. Se comprueba al consultar, preparar y confirmar; también al cambiar
la fecha u hora de una reserva. Conservar ambas permite las modificaciones
habituales. Las reservas del personal y las solicitudes de confirmación manual no están
sujetas a esta política.

El resultado `antelacion_insuficiente` no significa que el restaurante esté
lleno. En voz, el system prompt incluye el mínimo configurado y el bot explica
que por teléfono no puede reservar con menos de esos minutos de antelación,
sin decir que no hay disponibilidad. El recordatorio posterior a la herramienta
refuerza la misma explicación sin cambiar el contrato de la API. El motor
busca alternativas para el mismo día, grupo y zona desde la primera hora en
punto o media hora permitida, cada 30 minutos hasta tres horas después,
devolviendo como máximo tres opciones comprobadas. En `integrated` decide el
proveedor; no se usa el inventario local. Una alternativa nunca confirma por
sí sola una reserva y vuelve a validarse antes de escribir.

En esa misma respuesta, incluso si hay alternativas, voz puede ofrecer
transferencia si el cliente necesita la hora original: primero se solicita la aceptación
y solo se transfiere tras la respuesta afirmativa del turno siguiente. Si la
transferencia está deshabilitada, o en WhatsApp, se indica contacto directo.
No se crean reservas pendientes ni se permite saltar el bloqueo por insistencia.

Ejemplo: con `60`, a las 14:00 una petición para las 14:30 se bloquea y se
consulta desde las 15:00. Si transcurre tiempo durante la conversación, la
primera alternativa permitida puede avanzar. Es una política conservadora
de confirmación, no una medición de la ocupación física del restaurante.

También se vuelve a comprobar el mínimo al terminar una consulta lenta y,
en el motor local, después de obtener los bloqueos de las mesas, antes de
escribir. En el modo integrado se comprueba justo antes de enviar la
operación al proveedor. Pedir una hora bloqueada invalida cualquier propuesta
anterior para evitar confirmar por error otra hora. En el cambio de horario
de otoño no se ofrecen instantes que el formato fecha/hora interpretaría
como la primera aparición de una hora repetida.

No requiere migración. Se entrega desactivada y se activa guardando la
variable en el servicio del restaurante mediante Infraestructura, con su
nueva revisión habitual. Volver a `0` recupera el comportamiento previo.

## CoverManager (compatibilidad obsoleta)

`INTEGRATED_PROVIDER=covermanager` habilita el adaptador. El transporte `mock`
simula disponibilidad, creación, búsqueda, modificación y cancelación sin
credenciales y solo se admite fuera de producción. El transporte `http`
requiere `COVERMANAGER_RESTAURANT_SLUG` y `COVERMANAGER_API_KEY`.

El transporte HTTP implementa el contrato publicado, pero su activación exige
validar previamente con CoverManager los permisos de la clave, los campos
obligatorios del restaurante, la relación token/ID, estados, zonas,
notificaciones, límites e idempotencia. Hasta completar esa validación se usa
`COVERMANAGER_TRANSPORT=mock` en desarrollo.

CoverManager es la fuente de verdad y envía sus propios comprobantes. Alchify
guarda únicamente referencias externas e información de recuperación. Las
escrituras no se reintentan automáticamente: un timeout posterior al envío se
registra como resultado incierto y debe verificarse antes de repetirlo.


## Convivencia con pedidos y acciones de bandeja

La intención de pedido utiliza un borrador separado y las herramientas de
`alchify.pedidos`, sin personas, mesas, duración ni antelación de reserva.
Se comparte horario de cocina, autenticación, eventos y transportes, conservando
validaciones distintas. Las políticas `ORDERS_*` son solo entorno: no heredan
los overrides de reservas almacenados en `restaurantes`.

Desde Avisos se acepta una solicitud de reserva con asignación automática y
comprobación de disponibilidad; se rechaza con motivo obligatorio. El detalle
sigue permitiendo gestionar la asignación. Las acciones parten de estado/versión
vigentes, no del snapshot del evento histórico. Una lectura de aviso no acepta
la solicitud; una decisión repetida se rechaza y obliga a refrescar.

La versión esperada en aceptación/rechazo de reserva es opcional por compatibilidad
con clientes anteriores; los clientes nuevos la envían. Las acciones de pedidos
usan su versión obligatoria independiente. Ver [Pedidos](pedidos.md).
