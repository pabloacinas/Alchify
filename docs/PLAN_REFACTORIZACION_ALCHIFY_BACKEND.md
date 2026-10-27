# Plan de reestructuración y refactor de Restaurantes/RestaurantesBackend

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

## Estado de ejecución

Completado en la rama `RefactorBackend` el 2026-08-17. Los hitos se registran en
commits independientes desde `1f042e1` hasta `822cba7`; la validación final se
registra en el commit siguiente. La batería local ejecutó 80 pruebas: 68 pasaron
y 12 pruebas externas quedaron correctamente marcadas como opt-in.

## Objetivo general

Reorganizar `Restaurantes/RestaurantesBackend` para que el código sea más entendible, mantenible y fácil de adaptar a futuros restaurantes, sin convertir el proyecto en una plataforma multi-restaurante ni introducir una arquitectura excesivamente compleja.

Cada restaurante tendrá su propio proyecto y repositorio independiente.

La prioridad es:

- separar claramente el software genérico de Alchify de los datos y reglas concretas de Alchi Burger;
- reducir hardcodes repartidos por el código;
- mejorar la estructura de carpetas y responsabilidades;
- dividir archivos excesivamente grandes;
- eliminar dependencias innecesarias entre módulos;
- eliminar archivos obsoletos;
- mantener exactamente la funcionalidad actual durante el refactor.

---

# Reglas generales del refactor

- [ ] Trabajar en una rama específica para la reestructuración.
- [ ] No introducir funcionalidades nuevas durante el refactor.
- [ ] No modificar algoritmos de reservas salvo cuando sea estrictamente necesario para mover o centralizar configuración.
- [ ] No cambiar el comportamiento conversacional de forma intencionada.
- [ ] No introducir factories, plugins, dependency injection compleja, repositorios abstractos ni arquitecturas innecesarias.
- [ ] Mantener una arquitectura sencilla y fácil de seguir.
- [ ] Hacer cambios pequeños y verificables.
- [ ] Ejecutar los tests al terminar cada hito.
- [ ] No avanzar de hito si aparecen regresiones no explicadas.
- [ ] Mantener commits pequeños y relacionados con un único objetivo.

---

# Estructura objetivo aproximada

```text
Restaurantes/RestaurantesBackend/
│
├── alchify/
│   ├── __init__.py
│   ├── config.py
│   ├── main.py
│   │
│   ├── core/
│   │   ├── context.py
│   │   └── prompts.py
│   │
│   ├── reservations/
│   │   ├── manager.py
│   │   ├── service.py
│   │   └── validators.py
│   │
│   ├── llm/
│   │   ├── client.py
│   │   └── chat.py
│   │
│   ├── messaging/
│   │   ├── service.py
│   │   ├── sms.py
│   │   └── whatsapp.py
│   │
│   ├── voice/
│   │   ├── local_audio.py
│   │   └── live/
│   │       ├── audio.py
│   │       ├── client.py
│   │       ├── orchestrator.py
│   │       ├── session.py
│   │       └── tools.py
│   │
│   ├── telephony/
│   │   ├── server.py
│   │   ├── live.py
│   │   ├── audio.py
│   │   └── logger.py
│   │
│   └── database/
│       ├── db_manager.py
│       └── schema.sql
│
├── restaurant/
│   ├── __init__.py
│   ├── config.py
│   ├── resources/
│   └── assets/
│
├── database/
│   └── alchi_restaurante.db
│
├── scripts/
├── tests/
├── requirements.txt
└── README.md
```

La idea principal es:

- `alchify/`: software y lógica del asistente.
- `restaurant/`: información y configuración específica de Alchi Burger.
- `database/`: base de datos generada en runtime.
- `scripts/`: utilidades que no forman parte de la ejecución normal.
- `tests/`: batería de pruebas.

---

# Hito 0 — Establecer baseline y proteger el comportamiento actual

## Objetivo

Conocer exactamente el estado actual del backend antes de comenzar a mover o modificar archivos.

## Implementación

### Rama de trabajo

- [ ] Crear una rama específica para el refactor.
- [ ] Usar un nombre similar a `refactor/backend-structure`.
- [ ] Confirmar que la rama parte del último estado estable de `main`.

### Estado actual de tests

- [ ] Ejecutar toda la batería de tests existente.
- [ ] Registrar cuántos tests pasan.
- [ ] Registrar cuántos tests fallan.
- [ ] Documentar cualquier fallo que ya exista antes del refactor.
- [ ] Evitar considerar como regresión un fallo que ya existía previamente.
- [ ] Separar explícitamente las pruebas locales y deterministas de las que requieren Gemini Live, Twilio, credenciales o red.
- [ ] Definir un comando de regresión local que no haga llamadas externas y un comando opt-in para las pruebas reales.
- [ ] Ejecutar ambos comandos cuando su entorno esté disponible y registrar por separado los fallos de infraestructura externa.

### Entry points

- [ ] Identificar cómo se arranca actualmente el modo texto.
- [ ] Identificar cómo se arranca Gemini Live local.
- [ ] Identificar cómo se arranca el servidor FastAPI/Twilio.
- [ ] Identificar las rutas del webhook de voz.
- [ ] Identificar las rutas de WhatsApp.
- [ ] Identificar cualquier comando de desarrollo todavía utilizado.

### Inventario de hardcodes

Buscar globalmente en `Restaurantes/RestaurantesBackend`:

- [ ] `Alchi Burger`.
- [ ] `Alchi`.
- [ ] `Comedor`.
- [ ] `Terraza`.
- [ ] `13:00`.
- [ ] `15:30`.
- [ ] `20:30`.
- [ ] `23:00`.
- [ ] límites máximos de personas.
- [ ] días de cierre del restaurante.
- [ ] rutas a `Recursos`.
- [ ] rutas hacia `AlchifyWeb`.
- [ ] rutas a archivos de audio.
- [ ] rutas a la base de datos.
- [ ] referencias a módulos antiguos.
- [ ] modificaciones de `sys.path`.
- [ ] textos de SMS, WhatsApp, confirmación y despedida que nombren a Alchi Burger.

### Documentación

- [ ] Anotar los principales archivos que contienen lógica específica de Alchi Burger.
- [ ] Anotar dependencias entre `NucleoAlchi` y `ServidorTelefonia`.
- [ ] Anotar cualquier dependencia del backend hacia el frontend.

## Comprobaciones del hito

- [ ] Existe un baseline claro de tests.
- [ ] Se conocen todos los entry points importantes.
- [ ] Se han localizado los hardcodes principales.
- [ ] Está definido qué pruebas forman el baseline local y cuáles son opt-in por depender de servicios externos.
- [ ] No se ha cambiado todavía ninguna funcionalidad.
- [ ] El proyecto sigue arrancando exactamente igual.

---

# Hito 1 — Aislar la configuración específica de Alchi Burger

## Objetivo

Centralizar en un único lugar todo lo que probablemente cambiaría al adaptar el proyecto a otro restaurante.

No crear un sistema dinámico de configuración.

No crear JSON, loaders ni lógica multi-restaurante.

Usar simplemente un módulo Python sencillo.

## Crear estructura `restaurant/`

- [ ] Crear carpeta `restaurant/`.
- [ ] Crear `restaurant/__init__.py`.
- [ ] Crear `restaurant/config.py`.
- [ ] Crear `restaurant/resources/`.
- [ ] Crear `restaurant/assets/`.

## Mover configuración del restaurante

Mover desde la configuración general o desde archivos de lógica:

- [ ] Nombre del restaurante.
- [ ] Nombre del asistente.
- [ ] Saludo inicial.
- [ ] Ubicaciones disponibles.
- [ ] Duración de las reservas.
- [ ] Máximo de personas por reserva.
- [ ] Días de cierre.
- [ ] Horario de comida.
- [ ] Horario de cena.
- [ ] Cualquier otra regla claramente específica de Alchi Burger.
- [ ] Textos de marca usados en SMS, WhatsApp, confirmaciones y despedidas conversacionales.

Ejemplo orientativo:

```python
RESTAURANT_NAME = "Alchi Burger"
ASSISTANT_NAME = "Alchi"

LOCATIONS = [
    {"id": "1", "name": "Comedor"},
    {"id": "2", "name": "Terraza"},
]

RESERVATION_DURATION_HOURS = 1
MAX_PARTY_SIZE = 40

CLOSED_WEEKDAYS = [0, 1]

LUNCH_START = "13:00"
LUNCH_END = "15:30"

DINNER_START = "20:30"
DINNER_END = "23:00"

INITIAL_GREETING = (
    "¡Hola! Bienvenido a Alchi Burger, ¿en qué puedo ayudarle?"
)
```

## Limpiar `alchify/config.py`

La configuración técnica deberá contener principalmente:

- [ ] Google Cloud.
- [ ] Gemini.
- [ ] Twilio.
- [ ] modelos utilizados.
- [ ] sample rates.
- [ ] puertos.
- [ ] flags de debug.
- [ ] variables de entorno.
- [ ] credenciales o referencias a secretos.
- [ ] configuración puramente técnica.

## Mover recursos del restaurante

Mover desde `Recursos/` a `restaurant/resources/`:

- [ ] Carta PDF.
- [ ] Carta cacheada en Markdown.
- [ ] Horario PDF.
- [ ] Horario cacheado en Markdown.
- [ ] Otros documentos propios del restaurante.

## Actualizar referencias

- [ ] Actualizar todas las rutas a recursos.
- [ ] Actualizar imports para leer valores desde `restaurant.config`.
- [ ] Evitar duplicar valores durante la migración.
- [ ] No mantener dos fuentes de verdad.

## Comprobaciones del hito

- [ ] Buscar `Alchi Burger` dentro del código genérico.
- [ ] Buscar `Comedor` dentro del código genérico.
- [ ] Buscar `Terraza` dentro del código genérico.
- [ ] Buscar horarios concretos dentro del código genérico.
- [ ] Confirmar que los valores específicos proceden de `restaurant/config.py`.
- [ ] Confirmar que los mensajes con la marca del restaurante también proceden de `restaurant/config.py`.
- [ ] Ejecutar todos los tests.
- [ ] Comprobar modo texto.
- [ ] Comprobar Gemini Live.
- [ ] Comprobar telefonía.
- [ ] Confirmar que no se ha alterado comportamiento.

---

# Hito 2 — Reorganizar el backend bajo el paquete `alchify`

## Objetivo

Sustituir la estructura histórica de `NucleoAlchi` y `ServidorTelefonia` por una estructura basada en responsabilidades.

Durante este hito se debe mover código, no reescribir lógica.

## Crear paquete

- [ ] Crear `alchify/`.
- [ ] Crear `alchify/__init__.py`.
- [ ] Mover la configuración técnica a `alchify/config.py`.

## Reorganizar LLM

- [ ] Crear `alchify/llm/`.
- [ ] Crear `alchify/llm/__init__.py`.
- [ ] Mover `llm_provider.py` a `alchify/llm/client.py`.
- [ ] Mover `llm_chat.py` a `alchify/llm/chat.py`.
- [ ] Actualizar imports.
- [ ] No modificar su lógica durante el movimiento.

## Reorganizar mensajería

- [ ] Crear `alchify/messaging/`.
- [ ] Crear `alchify/messaging/__init__.py`.
- [ ] Mover `mensajeria.py` a `alchify/messaging/service.py`.
- [ ] Mover `sms.py`.
- [ ] Mover `whatsapp.py`.
- [ ] Actualizar imports.

## Reorganizar voz

- [ ] Crear `alchify/voice/`.
- [ ] Mover los módulos de voz local.
- [ ] Mantener `voice/live/` como subpaquete.
- [ ] Actualizar imports internos.

## Reorganizar telefonía

- [ ] Crear `alchify/telephony/`.
- [ ] Mover `telefonia_server.py` a `server.py`.
- [ ] Mover `telefonia_live.py` a `live.py`.
- [ ] Mover `telefonia_audio.py` a `audio.py`.
- [ ] Mover `telefonia_logger.py` a `logger.py`.
- [ ] Actualizar imports.

## Eliminar hacks de imports

- [ ] Localizar todos los `sys.path.insert(...)`.
- [ ] Eliminar los que ya no sean necesarios.
- [ ] Localizar imports con `try/except ImportError`.
- [ ] Sustituirlos por imports absolutos y consistentes.
- [ ] Usar imports del estilo `from alchify...`.
- [ ] Usar imports del estilo `from restaurant...`.

## Comprobaciones del hito

- [ ] No quedan imports históricos de `NucleoAlchi`.
- [ ] No quedan imports históricos de `ServidorTelefonia`.
- [ ] No quedan hacks innecesarios de `sys.path`.
- [ ] Todos los módulos pueden importarse desde la raíz del backend.
- [ ] Ejecutar tests.
- [ ] Arrancar todos los entry points.
- [ ] Confirmar que el cambio ha sido estructural y no funcional.

---

# Hito 3 — Simplificar `main.py`

## Objetivo

Convertir `main.py` en un punto de entrada fácil de entender, eliminando responsabilidades que no deberían estar allí.

## Crear `core/`

- [ ] Crear `alchify/core/`.
- [ ] Crear `alchify/core/__init__.py`.
- [ ] Crear `alchify/core/context.py`.
- [ ] Crear `alchify/core/prompts.py`.

## Extraer carga de contexto

Mover a `context.py`:

- [ ] Lectura de la carta.
- [ ] Lectura del horario.
- [ ] Lectura de caches Markdown.
- [ ] Procesamiento de PDFs.
- [ ] Gestión de rutas de recursos.
- [ ] Preparación del contexto usado por el LLM.

## Extraer prompts

Mover a `prompts.py`:

- [ ] System prompt principal.
- [ ] Construcción del prompt.
- [ ] Inclusión de carta.
- [ ] Inclusión de horario.
- [ ] Datos del restaurante.
- [ ] Instrucciones conversacionales comunes.

## Reducir `main.py`

`main.py` debería encargarse principalmente de:

- [ ] Interpretar argumentos.
- [ ] Inicializar dependencias.
- [ ] Elegir modo de ejecución.
- [ ] Arrancar modo texto.
- [ ] Arrancar voz local si procede.
- [ ] Delegar el resto del trabajo en módulos especializados.

## Limpiar legado

- [ ] Revisar referencias a `ServidorCentralita`.
- [ ] Eliminar modos de ejecución que ya no existan.
- [ ] Eliminar argumentos CLI obsoletos.
- [ ] Actualizar documentación relacionada.

## Comprobaciones del hito

- [ ] `main.py` es significativamente más corto.
- [ ] `main.py` no procesa PDFs.
- [ ] `main.py` no contiene prompts grandes.
- [ ] `main.py` no contiene lógica de reservas.
- [ ] El prompt generado mantiene el comportamiento previo.
- [ ] Ejecutar tests.
- [ ] Probar modo texto.
- [ ] Probar voz local si se utiliza.

---

# Hito 4 — Dividir `reservas.py`

## Objetivo

Separar el archivo monolítico de reservas en tres responsabilidades claras sin reescribir la lógica.

## Crear estructura

- [ ] Crear `alchify/reservations/`.
- [ ] Crear `alchify/reservations/__init__.py`.
- [ ] Crear `manager.py`.
- [ ] Crear `service.py`.
- [ ] Crear `validators.py`.

## `manager.py`

Mover aquí:

- [ ] `GestorReservas`.
- [ ] Estado de la conversación.
- [ ] Máquina de estados.
- [ ] Datos temporales de una reserva.
- [ ] Gestión de confirmación.
- [ ] Gestión de modificación.
- [ ] Gestión de cancelación.
- [ ] Flujo conversacional relacionado con reservas.

## `service.py`

Mover aquí:

- [ ] `ServicioReservasReal`.
- [ ] Acceso al `DBManager`.
- [ ] Consulta de disponibilidad.
- [ ] Creación de reservas.
- [ ] Consulta de reservas.
- [ ] Modificación de reservas.
- [ ] Cancelación de reservas.
- [ ] Operaciones de persistencia.

## `validators.py`

Centralizar:

- [ ] Validación de fecha.
- [ ] Validación de hora.
- [ ] Validación de personas.
- [ ] Validación de teléfono.
- [ ] Validación de ubicación.
- [ ] Comprobación de días de apertura.
- [ ] Comprobación de horarios válidos.
- [ ] Autocorrección AM/PM si sigue siendo necesaria.

## Eliminar hardcodes

- [ ] Usar `restaurant.config` para horarios.
- [ ] Usar `restaurant.config` para días cerrados.
- [ ] Usar `restaurant.config` para máximo de personas.
- [ ] Usar `restaurant.config` para ubicaciones.
- [ ] Evitar repetir estas reglas en más de un módulo.

## No modificar

- [ ] No reescribir la máquina de estados.
- [ ] No cambiar la asignación de mesas.
- [ ] No cambiar el formato de códigos de confirmación.
- [ ] No cambiar mensajes salvo por necesidad técnica.
- [ ] No introducir una arquitectura adicional.

## Comprobaciones del hito

- [ ] Ejecutar tests de reservas.
- [ ] Ejecutar tests de integración.
- [ ] Verificar creación de reserva.
- [ ] Verificar consulta.
- [ ] Verificar modificación.
- [ ] Verificar cancelación.
- [ ] Verificar disponibilidad.
- [ ] Verificar ubicaciones.
- [ ] Verificar horarios.
- [ ] Verificar días cerrados.
- [ ] Confirmar que `manager.py` no ejecuta SQL.
- [ ] Confirmar que la lógica de BD está concentrada en `service.py` / `DBManager`.

---

# Hito 5 — Limpiar Gemini Live y reutilizar validaciones

## Objetivo

Mantener la arquitectura actual de Gemini Live pero eliminar reglas de Alchi Burger duplicadas dentro de `tools.py`.

## Mantener estructura simple

Conservar aproximadamente:

```text
voice/live/
├── audio.py
├── client.py
├── session.py
├── orchestrator.py
└── tools.py
```

## Reutilizar configuración

- [ ] Eliminar horarios hardcodeados de `tools.py`.
- [ ] Eliminar días de cierre hardcodeados.
- [ ] Eliminar máximo de 40 personas hardcodeado.
- [ ] Eliminar `Comedor` y `Terraza` como valores fijos cuando se usen como reglas.
- [ ] Importar configuración desde `restaurant.config`.

## Reutilizar validadores comunes

- [ ] Reutilizar `reservations.validators` para fechas.
- [ ] Reutilizar `reservations.validators` para horas.
- [ ] Reutilizar `reservations.validators` para personas.
- [ ] Reutilizar validación de ubicaciones.
- [ ] Mantener en `tools.py` únicamente lógica específica de las tools de Gemini Live.

## Revisar tool definitions

- [ ] Mantener `comprobar_disponibilidad`.
- [ ] Mantener `crear_reserva`.
- [ ] Mantener `consultar_reserva`.
- [ ] Mantener `modificar_reserva`.
- [ ] Mantener `cancelar_reserva`.
- [ ] Actualizar descripciones solo cuando sea necesario para eliminar referencias específicas de Alchi Burger.
- [ ] No cambiar el contrato de las tools sin necesidad.

## Comprobaciones del hito

Buscar dentro de `voice/live/`:

- [ ] `40`.
- [ ] `13:00`.
- [ ] `15:30`.
- [ ] `20:30`.
- [ ] `23:00`.
- [ ] `Comedor`.
- [ ] `Terraza`.
- [ ] referencias directas a días concretos de cierre.

Después:

- [ ] Probar `comprobar_disponibilidad`.
- [ ] Probar `crear_reserva`.
- [ ] Probar `consultar_reserva`.
- [ ] Probar `modificar_reserva`.
- [ ] Probar `cancelar_reserva`.
- [ ] Ejecutar tests de Gemini Live.
- [ ] Confirmar que no se ha modificado el comportamiento esperado.

---

# Hito 6 — Ordenar telefonía y eliminar dependencias incorrectas

## Objetivo

Hacer que la capa de telefonía dependa de módulos específicos y no de `main.py` ni del frontend.

## Reorganizar imports

- [ ] Revisar todos los imports de `alchify/telephony/`.
- [ ] Eliminar dependencia de telefonía hacia `main.py`.
- [ ] Importar prompts desde `alchify.core.prompts`.
- [ ] Importar reservas desde `alchify.reservations`.
- [ ] Importar Gemini Live desde `alchify.voice.live`.
- [ ] Importar configuración del restaurante desde `restaurant.config`.

## Saludo y audio

- [ ] Localizar el audio de saludo usado en telefonía.
- [ ] Mover el audio necesario a `restaurant/assets/`.
- [ ] Actualizar la ruta del saludo.
- [ ] Eliminar dependencia en runtime hacia `AlchifyWeb/public/...`.
- [ ] Mantener los audios propios de demos web en el frontend si siguen siendo necesarios allí.

## Servidor

- [ ] Revisar `server.py`.
- [ ] Mantener rutas FastAPI actuales.
- [ ] Mantener webhook de Twilio.
- [ ] Mantener WebSocket de audio.
- [ ] Mantener endpoint de WhatsApp.
- [ ] Evitar mezclar nueva lógica de negocio dentro del servidor.

## Comprobaciones del hito

- [ ] Renombrar temporalmente `AlchifyWeb` o ejecutar el backend sin depender de él.
- [ ] Confirmar que FastAPI arranca.
- [ ] Confirmar que Twilio puede conectar.
- [ ] Confirmar que se reproduce el saludo.
- [ ] Confirmar recepción de audio.
- [ ] Confirmar respuesta de Gemini Live.
- [ ] Confirmar tool calls.
- [ ] Confirmar cierre correcto de llamada.
- [ ] Confirmar WhatsApp si está integrado en el mismo servidor.

---

# Hito 7 — Ordenar base de datos y rutas

## Objetivo

Hacer que una instalación nueva del proyecto pueda crear su base de datos correctamente y que las rutas sean claras.

## Reorganizar DBManager

- [ ] Crear `alchify/database/`.
- [ ] Crear `alchify/database/__init__.py`.
- [ ] Mover `db_manager.py`.
- [ ] Actualizar imports.
- [ ] Mantener y comprobar la migración de bases de datos existentes; mover `schema.sql` no debe invalidar una base de datos ya creada.
- [ ] Inicializar o sincronizar las ubicaciones configuradas en `restaurant.config` al crear una base de datos limpia, antes de crear o asignar mesas.
- [ ] Añadir una prueba de instalación limpia que cree ubicaciones, mesas y una reserva usando únicamente la configuración del restaurante.

## Schema

- [ ] Localizar `schema.sql`.
- [ ] Confirmar que existe realmente.
- [ ] Moverlo a `alchify/database/schema.sql`.
- [ ] Asegurar que `schema.sql` está versionado en Git.
- [ ] Actualizar rutas de inicialización.

## Base de datos runtime

- [ ] Mantener una carpeta `database/` para la DB generada.
- [ ] Ignorar `*.db`.
- [ ] Ignorar `*.db-wal`.
- [ ] Ignorar `*.db-shm`.
- [ ] No ignorar `schema.sql`.

## Gitignore (adelantado desde el hito 8)

- [ ] Sustituir patrones genéricos como `database/` que puedan ignorar el paquete `alchify/database/` y su `schema.sql`.
- [ ] Ignorar solo las bases de datos runtime y sus archivos WAL/SHM en las rutas correspondientes.
- [ ] Confirmar con `git check-ignore` que `alchify/database/schema.sql` no está ignorado antes de dar el hito por terminado.

## Rutas

- [ ] Evitar construir rutas relativas al directorio de ejecución.
- [ ] Usar rutas basadas en la raíz del proyecto o `pathlib`.
- [ ] Comprobar rutas de DB.
- [ ] Comprobar rutas de recursos.
- [ ] Comprobar rutas de assets.

## Prueba de instalación limpia

- [ ] Hacer copia de seguridad de la DB de desarrollo.
- [ ] Eliminar temporalmente la DB runtime.
- [ ] Arrancar el backend.
- [ ] Confirmar creación de la nueva DB.
- [ ] Confirmar aplicación del schema.
- [ ] Crear una reserva.
- [ ] Consultar la reserva.
- [ ] Ejecutar tests.

## Comprobaciones del hito

- [ ] Una clonación limpia puede inicializar la BD.
- [ ] `schema.sql` forma parte del repositorio.
- [ ] Las DB runtime no se versionan.
- [ ] Las ubicaciones definidas para el restaurante se inicializan correctamente en una base de datos nueva.
- [ ] Las rutas no dependen del working directory.

---

# Hito 8 — Eliminar archivos y documentación obsoleta

## Objetivo

Eliminar residuos de iteraciones anteriores y dejar el backend representando únicamente el producto actual.

## Scripts temporales

Revisar:

- [ ] `Tests/patch_ids.py`.
- [ ] Confirmar que ya cumplió su función.
- [ ] Eliminarlo si no tiene referencias.

## Documentación antigua

Revisar:

- [ ] `Recursos/reservas.md`.
- [ ] `Recursos/guia_arranque.md`.
- [ ] Comparar su contenido con el funcionamiento actual.
- [ ] Eliminar documentación obsoleta.
- [ ] Mover documentación todavía útil al `README.md` o a `docs/`.

## Scripts de generación de audio

Revisar:

- [ ] `generar_audios_conversaciones.py`.
- [ ] `generar_audios_demo_completo.py`.
- [ ] `generar_voces_demo.py`.
- [ ] Comprobar si alguno está siendo utilizado.
- [ ] Eliminar scripts completamente obsoletos.
- [ ] Evitar mantener dos scripts que hagan prácticamente lo mismo.
- [ ] Mover los scripts útiles a `scripts/`.
- [ ] Corregir rutas antiguas hacia `alchi-web` si se conserva alguno.

## Legado de Centralita

- [ ] Buscar `ServidorCentralita`.
- [ ] Buscar `--server`.
- [ ] Buscar documentación de modos antiguos.
- [ ] Eliminar referencias que ya no tienen implementación real.

## Gitignore

- [ ] Revisar `.gitignore`.
- [ ] Eliminar reglas antiguas innecesarias.
- [ ] Mantener secretos ignorados.
- [ ] Mantener DB runtime ignorada.
- [ ] Mantener logs ignorados.
- [ ] Mantener entornos virtuales ignorados.
- [ ] Confirmar que archivos estructurales necesarios sí se versionan.
- [ ] Verificar que se mantienen las garantías de `schema.sql` y de las DB runtime establecidas en el hito 7.

## Comprobaciones del hito

- [ ] No quedan scripts temporales evidentes.
- [ ] No queda documentación que indique comandos inexistentes.
- [ ] No hay referencias a módulos eliminados.
- [ ] Ejecutar todos los tests.
- [ ] Arrancar backend.
- [ ] Verificar telefonía.
- [ ] Verificar reservas.
- [ ] Verificar mensajería.

---

# Hito 9 — Validar adaptación sencilla a otro restaurante

## Objetivo

Comprobar que la separación entre `alchify/` y `restaurant/` es suficiente para reutilizar el proyecto en otro restaurante sin convertirlo en un sistema multi-restaurante.

## Crear una prueba temporal

- [ ] Hacer una copia de `restaurant/config.py`.
- [ ] Cambiar `RESTAURANT_NAME`.
- [ ] Cambiar `ASSISTANT_NAME`.
- [ ] Cambiar ubicaciones.
- [ ] Cambiar días de cierre.
- [ ] Cambiar horario de comida.
- [ ] Cambiar horario de cena.
- [ ] Cambiar máximo de personas.
- [ ] Cambiar saludo.
- [ ] Sustituir carta.
- [ ] Sustituir horario.

## Verificar sin modificar `alchify/`

- [ ] Arrancar backend.
- [ ] Confirmar nuevo saludo.
- [ ] Confirmar nuevo nombre del restaurante en el contexto.
- [ ] Confirmar nuevas ubicaciones.
- [ ] Confirmar nuevos horarios.
- [ ] Confirmar nuevos días cerrados.
- [ ] Confirmar nuevo máximo de personas.
- [ ] Confirmar nueva carta.
- [ ] Probar disponibilidad.
- [ ] Crear una reserva.
- [ ] Modificar una reserva.
- [ ] Cancelar una reserva.
- [ ] Realizar una prueba con Gemini Live.
- [ ] Realizar una llamada telefónica si es posible.

## Criterio de aceptación

- [ ] No ha sido necesario modificar archivos dentro de `alchify/` para adaptar los elementos básicos del nuevo restaurante.
- [ ] La personalización básica está concentrada en `restaurant/`.
- [ ] El núcleo sigue siendo sencillo.
- [ ] No se ha introducido infraestructura multi-tenant innecesaria.

---

# Hito 10 — Documentación final y cierre del refactor

## Objetivo

Dejar claro cómo está organizado el backend y cómo adaptar el repositorio a otro restaurante.

## README

Actualizar `Restaurantes/RestaurantesBackend/README.md` con:

- [ ] Descripción breve de la arquitectura.
- [ ] Explicación de `alchify/`.
- [ ] Explicación de `restaurant/`.
- [ ] Explicación de `database/`.
- [ ] Explicación de `scripts/`.
- [ ] Explicación de `tests/`.
- [ ] Requisitos.
- [ ] Variables de entorno.
- [ ] Cómo instalar dependencias.
- [ ] Cómo inicializar la DB.
- [ ] Cómo arrancar modo texto.
- [ ] Cómo arrancar Gemini Live local.
- [ ] Cómo arrancar servidor FastAPI/Twilio.
- [ ] Cómo configurar ngrok si sigue siendo necesario.
- [ ] Cómo adaptar el repositorio para un restaurante nuevo.

## Adaptación a un restaurante nuevo

Documentar un checklist mínimo:

- [ ] Cambiar `restaurant/config.py`.
- [ ] Sustituir carta.
- [ ] Sustituir horario.
- [ ] Sustituir assets.
- [ ] Configurar credenciales.
- [ ] Configurar Twilio.
- [ ] Crear/inicializar DB.
- [ ] Ejecutar tests.
- [ ] Realizar llamada de prueba.
- [ ] Desplegar.

## Limpieza final

- [ ] Ejecutar búsqueda global de `NucleoAlchi`.
- [ ] Ejecutar búsqueda global de `ServidorTelefonia`.
- [ ] Ejecutar búsqueda global de `ServidorCentralita`.
- [ ] Buscar rutas antiguas.
- [ ] Buscar imports relativos problemáticos.
- [ ] Buscar `sys.path.insert`.
- [ ] Buscar hardcodes propios de Alchi Burger fuera de `restaurant/`.
- [ ] Revisar nombres de archivos.
- [ ] Revisar nombres de clases y funciones.
- [ ] Eliminar imports sin usar.
- [ ] Ejecutar formatter/linter si está configurado.

## Validación final

- [ ] Ejecutar toda la batería de tests.
- [ ] Confirmar que no hay nuevos tests fallando.
- [ ] Probar modo texto.
- [ ] Probar Gemini Live.
- [ ] Probar reservas.
- [ ] Probar modificación.
- [ ] Probar cancelación.
- [ ] Probar mensajería.
- [ ] Probar FastAPI.
- [ ] Probar llamada Twilio.
- [ ] Confirmar que el backend puede funcionar sin depender de `AlchifyWeb`.

---

# Criterios finales de éxito

El refactor se puede considerar terminado cuando se cumplan todos estos puntos:

- [ ] La estructura del backend es comprensible a simple vista.
- [ ] `NucleoAlchi` ya no existe como carpeta genérica donde se mezcla todo.
- [ ] `ServidorTelefonia` está integrado dentro de la arquitectura del backend.
- [ ] Los datos de Alchi Burger están concentrados principalmente en `restaurant/`.
- [ ] Los textos de marca de mensajería y conversación están concentrados en `restaurant/`.
- [ ] Horarios, ubicaciones, saludo y reglas básicas no están duplicados.
- [ ] `reservas.py` ya no es un archivo monolítico.
- [ ] Gemini Live reutiliza las mismas reglas de validación que el resto del backend.
- [ ] Telefonía no depende de `main.py`.
- [ ] Backend no depende de assets de `AlchifyWeb`.
- [ ] `schema.sql` está versionado.
- [ ] `schema.sql` no queda oculto por reglas genéricas de `.gitignore`.
- [ ] Una instalación limpia puede generar su DB.
- [ ] Una instalación limpia inicializa las ubicaciones configuradas y permite crear mesas y reservas.
- [ ] Los scripts obsoletos han sido eliminados.
- [ ] La documentación refleja el proyecto actual.
- [ ] Todos los tests importantes siguen pasando.
- [ ] Las pruebas locales pasan sin depender de red ni credenciales, y las pruebas externas se ejecutan de forma opt-in con sus resultados registrados aparte.
- [ ] Adaptar el proyecto a otro restaurante no requiere modificar el núcleo para cambios básicos.

---

# Orden recomendado de commits

- [ ] `test: establish backend refactor baseline`
- [ ] `refactor: isolate restaurant-specific configuration`
- [ ] `refactor: reorganize backend into alchify package`
- [ ] `refactor: simplify application entry point`
- [ ] `refactor: split reservation responsibilities`
- [ ] `refactor: centralize live reservation validation`
- [ ] `refactor: decouple telephony from application entry point`
- [ ] `refactor: normalize database structure and paths`
- [ ] `chore: remove obsolete backend files and docs`
- [ ] `docs: document backend structure and restaurant adaptation`
- [ ] `test: validate backend after restructuring`

---

# Instrucción general para Codex / Antigravity

> Implementa este plan de forma secuencial, hito por hito.
>
> No avances al siguiente hito hasta haber completado y comprobado el actual.
>
> El objetivo NO es convertir el proyecto en una plataforma multi-restaurante. Cada restaurante tendrá su propio repositorio independiente.
>
> El objetivo es hacer que `Restaurantes/RestaurantesBackend` sea más entendible, mantenible y fácil de adaptar, separando claramente el software de Alchify de los datos y reglas concretas de Alchi Burger.
>
> Mantén la arquitectura sencilla. No introduzcas factories, sistemas de plugins, dependency injection compleja, interfaces innecesarias ni abstracciones sin una necesidad real.
>
> Durante el refactor no cambies funcionalidades, algoritmos o comportamiento conversacional salvo que sea estrictamente necesario para centralizar configuración o eliminar duplicidades.
>
> Ejecuta los tests al finalizar cada hito y compara los resultados con el baseline inicial.
>
> Ante cualquier duda, prioriza preservar el comportamiento actual frente a realizar una refactorización más agresiva.
