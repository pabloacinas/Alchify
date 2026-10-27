# Política de fechas y zonas horarias

Los instantes se almacenan en PostgreSQL como `TIMESTAMPTZ`. El backend y el
administrador establecen UTC en sus conexiones, manejan instantes conscientes
de zona y transportan sus fechas absolutas con offset UTC. No se convierten
instantes en cadenas sin zona ni se aplican desplazamientos fijos de una o dos
horas.

El navegador y la aplicación muestran los instantes en la zona configurada en
el dispositivo. En Next.js, el primer render de fechas es determinista en UTC
y el componente aplica la zona del dispositivo después del montaje para evitar
discrepancias de hidratación. Las transcripciones nuevas guardan ISO UTC; el
visor conserva el formato de los registros antiguos que solo incluyen una hora.

## Calendario del restaurante

`restaurantes.timezone` es un identificador IANA. Define sus días de servicio,
horarios, excepciones, validación de «hoy» y periodos de consumo. Los campos
`DATE` y `TIME` son valores de calendario, no instantes UTC. Por ejemplo, una
apertura a las 13:00 sigue siendo a las 13:00 locales en verano e invierno.

La API de reservas mantiene el contrato `fecha`/`hora` en la zona del
restaurante. Los formularios lo indican expresamente. Una reserva recibida
devuelve `inicio`/`fin` UTC y `fecha_local`/`hora_local` como información derivada.
La visualización usa el instante UTC; la edición conserva la fecha y hora del
restaurante. Si una reserva cae en otro día en el dispositivo, la lista muestra
también ese día junto a su hora. Los filtros de agenda y disponibilidad siguen
el calendario de servicio del restaurante.

Un valor local `HH:MM` que no existe o que se repite durante un cambio de hora
se rechaza: este contrato no permite seleccionar cuál de dos instantes se desea.
Las duraciones se suman en UTC para medir minutos transcurridos, también al
cruzar una transición. Un instante interno con offset explícito sí identifica
inequívocamente una aparición de la hora.

## Facturación y consultas

Cada periodo utiliza el calendario del restaurante desde el que se consulta
el acuerdo. Se calculan límites de instantes explícitos, con inicio inclusivo y
fin exclusivo. El administrador muestra una estimación por zona del pool si
sus miembros tienen varias zonas: son vistas alternativas del mismo acuerdo,
no importes que deban sumarse.

Los contadores de «hoy» y «mes» utilizan la zona de cada restaurante. Ninguna
de estas consultas depende del `TimeZone` de la sesión. Las fechas de alta y
tipos de cambio viajan como `YYYY-MM-DD`; el parser PostgreSQL `DATE` del
administrador conserva la cadena y no la transforma en medianoche JavaScript.

## Publicación

Esta corrección no altera tipos, columnas ni valores históricos: no requiere
una nueva migración Alembic. El head y `EXPECTED_SCHEMA_REVISION` permanecen en
`e4a7b8c9d0e1`. Las conexiones UTC se activan con el despliegue de los servicios
y del administrador. La zona predeterminada global de una base existente puede
seguir afectando a herramientas externas, pero no a estas conexiones ni al
almacenamiento interno de los `TIMESTAMPTZ`.

El backend se publica mediante GitHub Actions y los frontends mediante la
integración Git de Vercel. La exportación web actualiza la aplicación web; una
APK ya instalada necesita una nueva compilación e instalación para incorporar
los cambios de presentación.

## Pedidos inmediatos

La admisión usa el instante actual en la zona del restaurante y el calendario de
cocina con excepciones. No existe fecha/hora programada de pedido. Sus fechas de
creación, decisión y final son instantes UTC; la interfaz aplica la presentación
habitual. El cierre de cocina no bloquea las acciones sobre pedidos registrados.
