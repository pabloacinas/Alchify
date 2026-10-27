# Alchify Aplicacion

Cliente operativo universal de Alchify para camareros. La primera entrega se exporta como web estática; el mismo código está preparado para Android e iOS.

Los ajustes de voz, saludo y transferencia se gestionan exclusivamente desde
el administrador. La aplicación permite editar los datos operativos del
restaurante y sus documentos; no modifica la configuración técnica del servicio.

En Ajustes → Configuración general, el restaurante puede activar o desactivar
las solicitudes de reservas de IA mediante un modal explicativo. Se comparte
el ajuste persistente con el administrador y se aplica a nuevas operaciones.
Requiere la migración `f1b4c5d6e7a8` y el backend publicados previamente.

## Desarrollo

Las solicitudes aparecen en la bandeja de **Avisos**, también si está
desactivado `RESERVATIONS_REQUIRE_CONFIRMATION` en el backend. Esta variable solo
controla las nuevas reservas de IA; el personal confirma directamente. Aceptar
una solicitud utiliza la misma ficha y el mismo formulario que una reserva:
incluye asignación automática o manual de mesas. Los datos y la aceptación se
guardan juntos; si no hay disponibilidad, permanece pendiente. Al rechazar,
un modal solicita el motivo. La aceptación no pide comentarios. Los enlaces
antiguos de Solicitudes redirigen a Avisos o a la ficha de reserva.

Creación y edición admiten **Observaciones** opcionales (hasta 1.000 caracteres).
Agenda, ficha y notificaciones muestran el distintivo
«⚠️ CON OBSERVACIONES» y fondo ámbar. Las notas completas están en la ficha;
las push muestran una vista previa. En Avisos, el distintivo y la vista previa
se sitúan a la derecha en escritorio, sin añadir altura; en pantallas pequeñas
se apilan. Los nuevos avisos incluyen ubicación, código (cuando ya existe) y
origen de la reserva. Los históricos muestran solo los datos de su instantánea. Cambiar solo las notas conserva el código,
las mesas y el comprobante del cliente. Véase [reservas](../../docs/reservas.md).

Para esta entrega debe publicarse primero el backend con la migración
`c8e1f2a3b4d5` y después la aplicación mediante los mecanismos habituales.
La generación local de `dist` no despliega cambios.

```bash
npm install
npm run web
```

El acceso solo solicita usuario y contraseña. El usuario compartido del restaurante determina internamente el backend al que se envían el login y todas las operaciones posteriores. La aplicación no muestra el catálogo de clientes.

El enrutamiento incorporado reconoce `alchiburger`, `caprichos-oviedo`, `caprichos-salinas` y `chalana`. La Chalana está dada de alta sin configuración operativa; su login estará disponible después de completar y activar el restaurante desde el administrador. Para desarrollo local, `EXPO_PUBLIC_API_URL=http://localhost:8080` cambia la URL de Alchi Burger. El último restaurante autenticado se recuerda únicamente para restaurar su sesión.

Para sustituir el enrutamiento sin modificar código, define `EXPO_PUBLIC_RESTAURANTS_JSON` en `.env.local` usando el formato documentado en `.env.example`. Cada entrada asocia `username`, identidad visual y `apiUrl`. Estas variables son públicas y Expo las incorpora durante la compilación: nunca contienen contraseñas y cualquier cambio requiere volver a generar y desplegar la aplicación.

## Plano de mesas

La vista **Ahora** muestra la ocupación actual y se refresca cada 30 segundos.
Selecciona mesas libres y pulsa **Ocupar**, junto a **Crear reserva**, para
ocuparlas inmediatamente durante la duración configurada sin datos del cliente.
Selecciona una mesa ocupada y pulsa **Liberar** para finalizar su ocupación;
se liberan todas las mesas de la misma reserva o grupo. En las reservas de
clientes también está disponible **Ver reserva**. Las ocupaciones manuales
se distinguen en el plano y no se añaden a la agenda ni a las métricas de
reservas. Los horarios futuros mantienen la creación habitual de reservas.

Eliminar una mesa borra su registro y sus asignaciones a reservas. Desaparece
del plano y del inventario de ambas aplicaciones; no se guarda como desactivada.

La pantalla Mesas muestra un lienzo independiente por zona. **Editar plano**
permite mover mesas y sillas con ratón o dedo en web, Android e iOS. Selecciona
una mesa para girarla con el control ↻, introducir un ángulo o ajustar ±15°.
Las flechas del teclado desplazan el elemento seleccionado; Mayús mueve 10
unidades. Los botones de desplazamiento también están disponibles en móvil.
Arrastrar el fondo permite recorrer el lienzo; el desplazamiento se bloquea
mientras arrastras un elemento. Los textos de las mesas permanecen horizontales.
En ambos planos, las etiquetas conservan el número, plazas, nombre y horario
completo de la reserva. El código no se muestra en la mesa. Los textos pasan
a varias líneas solo cuando necesitan más espacio, sin puntos suspensivos;
el ancho y alto disponibles para las etiquetas tienen en cuenta el giro.

Cada plaza tiene una silla blanca con borde. Por defecto se reparten entre los
dos lados largos y, si la capacidad es impar, se añade una en el extremo derecho.
Una mesa de cinco plazas tiene dos sillas a cada lado y una en el extremo.
Puedes arrastrarlas individualmente fuera de la mesa y dentro del plano;
**Restablecer sillas** recupera la distribución automática. Todas las sillas
acompañan a la mesa cuando se mueve o gira.

Las sillas ocupadas se muestran en rojo según la hora consultada. Las reservas
reparten los comensales llenando mesas por número (PK como desempate): seis
personas en dos mesas de cuatro plazas muestran 4+2 sillas rojas. Dentro de cada
mesa se colorean por identificador estable. Es una representación automática,
sin asignación de personas a sillas. **Ocupar** mantiene la acción inmediata y
colorea todas las sillas del grupo. Las plazas blancas no permiten reservar una
mesa ocupada parcialmente.

**Guardar** aplica posiciones, giros, sillas e imagen conjuntamente;
**Cancelar** descarta el borrador después de confirmar si hay cambios.
Con una imagen cargada, **Tamaño de la imagen de fondo** permite introducir
ancho y alto por separado y ver el resultado en el borrador. **Reducir fondo**
y **Aumentar fondo** cambian ambos un 10 % conservando su proporción. **Ajustar fondo al plano** recupera el ajuste automático
sin deformar la imagen. El fondo permanece centrado; estas medidas no cambian
el zoom ni las posiciones de mesas y sillas. Funcionan también en móvil.
Guardar aplica las medidas junto con el resto del plano; Cancelar las descarta.
Requiere la migración `b3d6e7f8a9c0` y el backend antes de publicar la aplicación.
Cambiar de pantalla o zona con cambios pendientes también pide confirmación.
La asignación de mesas desde una reserva utiliza el mismo plano sin editor.

En móvil, el plano se abre al 100 % para mantener legibles las mesas;
**Ajustar** ofrece la vista completa. Una zona vacía también permite preparar
su fondo antes de añadir mesas.

El fondo admite PNG, JPEG y WebP estáticos de hasta 5 MB, 8192 px por lado
y 32 megapíxeles. Se muestra completo, conservando su proporción. Se puede
reemplazar o quitar sin borrar las posiciones. Los solapes visuales de mesas y sillas se
advierten, pero no impiden guardar ni alteran las reglas de disponibilidad.

Las posiciones se comparten mediante el backend, no mediante almacenamiento
local. Si otro dispositivo modifica el plano o cambia el inventario, el
guardado devuelve un conflicto y conserva el borrador. **Descartar y recargar**
permite recuperar la versión actual después de confirmar el descarte.

## Menú del día desde una foto

El acceso **Menú del día** y el documento activo `context/menu_del_dia.md`
del explorador abren el mismo editor, con el contenido actual y su vista previa
Markdown. Al volver se consulta de nuevo el menú si no hay un borrador pendiente.
Guardar actualiza el mismo documento y conserva su identificador; no crea copias.

En Ajustes → Menú del día, **Subir foto** abre la galería y **Hacer foto**
abre la cámara (en web depende del navegador/dispositivo). Se prepara un JPEG
con orientación corregida, proporción original y hasta 4096 px por lado;
si supera 5 MB se pide otra imagen. La aplicación usa las dependencias Expo
existentes, sin claves de Vertex en el cliente.

**Transcribir menú** muestra el Markdown extraído y las advertencias.
**Usar este texto** sustituye el editor; el documento solo se publica con
**Guardar**. Se pueden corregir nombres y precios o escribir manualmente.
Los errores y cancelaciones conservan el borrador. Ante un conflicto se puede
recargar la versión del servidor conservando el texto que se está editando.

El backend debe publicarse antes que esta aplicación. Los permisos de cámara
y fotos en español requieren una nueva compilación nativa; no basta con
publicar el export web. No se solicita permiso de micrófono.

## Comprobaciones

```bash
npm run typecheck
npm run lint
npm run export:web
```

## APK privada de Android

El proyecto incluye un único perfil EAS de producción que genera una APK
instalable sin Google Play ni Android Studio:

```bash
npm run build:android:apk
```

La preparación inicial, actualización de versiones, descarga e instalación se
documentan en [docs/APK_PRIVADA_ANDROID.md](docs/APK_PRIVADA_ANDROID.md).

This is an [Expo](https://expo.dev) project created with [`create-expo-app`](https://www.npmjs.com/package/create-expo-app).

## Get started

1. Install dependencies

   ```bash
   npm install
   ```

2. Start the app

   ```bash
   npx expo start
   ```

In the output, you'll find options to open the app in a

- [development build](https://docs.expo.dev/develop/development-builds/introduction/)
- [Android emulator](https://docs.expo.dev/workflow/android-studio-emulator/)
- [iOS simulator](https://docs.expo.dev/workflow/ios-simulator/)
- [Expo Go](https://expo.dev/go), a limited sandbox for trying out app development with Expo

You can start developing by editing the files inside the **app** directory. This project uses [file-based routing](https://docs.expo.dev/router/introduction).

## Get a fresh project

When you're ready, run:

```bash
npm run reset-project
```

This command will move the starter code to the **app-example** directory and create a blank **app** directory where you can start developing.

### Other setup steps

- To set up ESLint for linting, run `npx expo lint`, or follow our guide on ["Using ESLint and Prettier"](https://docs.expo.dev/guides/using-eslint/)
- If you'd like to set up unit testing, follow our guide on ["Unit Testing with Jest"](https://docs.expo.dev/develop/unit-testing/)
- Learn more about the TypeScript setup in this template in our guide on ["Using TypeScript"](https://docs.expo.dev/guides/typescript/)

## Learn more

To learn more about developing your project with Expo, look at the following resources:

- [Expo documentation](https://docs.expo.dev/): Learn fundamentals, or go into advanced topics with our [guides](https://docs.expo.dev/guides).
- [Learn Expo tutorial](https://docs.expo.dev/tutorial/introduction/): Follow a step-by-step tutorial where you'll create a project that runs on Android, iOS, and the web.

## Join the community

Join our community of developers creating universal apps.

- [Expo on GitHub](https://github.com/expo/expo): View our open source platform and contribute.
- [Discord community](https://chat.expo.dev): Chat with Expo users and ask questions.

## Fechas y zonas horarias

Los instantes se persisten y transportan en UTC y se muestran en la zona del
dispositivo. Los horarios y entradas de reserva siguen el calendario del
restaurante. Véase [la política de fechas](../../docs/politica-fechas.md).

## Límites de reservas del asistente

La migración `a2c5d6e7f8b9` permite editar desde Configuración general (app) y Restaurantes → Configuración (administrador) el máximo inclusivo de personas por reserva del asistente (llamadas y WhatsApp; 0 desactiva el límite) y la antelación mínima de reserva automática en minutos. Desactivarla aplica 0 conservando los minutos. Se heredan las variables de entorno hasta la primera edición: el umbral histórico ASSISTANT_MAX_PARTY_SIZE=20 equivale a máximo 19. No cambia el máximo general del restaurante. Los ajustes se consultan en cada operación, se auditan y rechazan ediciones concurrentes. El personal y las solicitudes pendientes de aprobación mantienen sus reglas. Publicar migración/backend antes de las interfaces.

La migración `c4e7f8a9b0d1` permite ampliar el fondo más allá del lienzo,
con un máximo de 10000 unidades por lado. Permanece centrado y se recorta
visualmente lo que excede el plano; mesas, sillas y lienzo conservan su geometría.
Publicar primero migración y backend, después la aplicación.

La migración `d5f8a9b0c1e2` añade desplazamientos `plano_fondo_x/y`
(default 0). GET/PUT del plano exponen `fondo_x/y`, relativos al centro,
entre -10000 y 10000. Omitirlos conserva su valor; quitar el fondo los
restablece. El editor ofrece flechas para mover la imagen, Centrar fondo
y Ampliar vista del plano para ocupar el panel central conservando el
borrador y los controles. Guardar/Cancelar incluye el desplazamiento.

El área desplazable incluye la imagen completa, incluso aumentada o trasladada
fuera del rectángulo original del plano. Las posiciones guardadas de mesas y
fondo conservan sus coordenadas; Ajustar toma el ancho de toda el área visible.
La vista ampliada distribuye la altura entre controles y lienzo sin reservar
un margen inferior fijo.

Los selectores de horario de Mesas y reservas ocultan las horas pasadas según
la zona horaria del restaurante. Se actualizan cada 30 segundos y al volver a
la aplicación. Mesas conserva Ahora; las flechas laterales permiten recorrer
los horarios sin cambiar la selección. Al cambiar de día, la lista empieza
por el primer horario disponible.

## Pedidos

Los restaurantes con soporte de Pedidos disponen de Ajustes → Carta para pedidos.
Avisos muestra reservas y pedidos con acciones basadas en su estado vigente;
Por gestionar reúne el trabajo pendiente. La aceptación de reservas desde la
bandeja usa asignación automática y comprueba disponibilidad; el rechazo conserva
el motivo obligatorio. Una colisión refresca la entidad sin repetir su decisión.
La ficha de Pedido destaca la comanda y el pago presencial, con dirección solo
en domicilio. Los enlaces push web y nativos abren la ficha correspondiente.
El backend y sus migraciones deben preceder la activación; distribuir también
una compilación nativa actualizada cuando se use Android/iOS.


## Carta y disponibilidad para pedidos

La carta puede incluir productos que no se sirven para recogida ni domicilio.
`activo` indica que el producto sigue vigente; `disponible_para_pedidos` permite
incluirlo en pedidos únicamente si también está activo. En Ajustes → Carta se
editan ambos indicadores por separado. Los productos nuevos tienen el segundo
desmarcado; la migración `b9d2e3f4a5c6` habilita los existentes para conservar su
comportamiento. Editar desde un cliente anterior que omite el campo conserva
su valor. El asistente solo consulta productos habilitados y el backend vuelve
a comprobarlos al registrar. Desmarcar un producto no cambia pedidos históricos.
Publicar la migración global antes del backend y después la aplicación.
