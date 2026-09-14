# APK privada de Android

Alchify se compila como una aplicación Android de producción instalable
directamente, sin Google Play y sin herramientas de desarrollo dentro de la
aplicación. La compilación se realiza en la nube con Expo Application Services
(EAS), por lo que no hace falta instalar Android Studio.

El perfil `internal` de `eas.json` genera un archivo `.apk` instalable
directamente. Está optimizado para teléfonos Android ARM de 64 bits
(`arm64-v8a`), que son los dispositivos Android actuales; no es compatible con
emuladores x86 ni con teléfonos ARM de 32 bits antiguos. El perfil `production`
genera un `.aab` para Google Play.
EAS conserva la clave de firma de Android y aumenta automáticamente el
`versionCode` interno en cada compilación. Esto permite instalar una APK nueva
encima de la anterior sin borrar la sesión ni los datos locales.

## Preparación inicial (una sola vez)

1. Solicita acceso al equipo `alchifys-team` en Expo si todavía no lo tienes.
2. Abre PowerShell en la raíz del repositorio y entra en el cliente:

   ```powershell
   cd AlchifyAplicacion\Web
   npm install
   ```

3. Inicia sesión en Expo. El comando abre el navegador:

   ```powershell
   npm run eas:login
   ```

4. Ejecuta la primera compilación:

   ```powershell
   npm run build:android:apk
   ```

El proyecto ya está vinculado a
`@alchifys-team/alchify-aplicacion` y su clave de firma está guardada en EAS.
Si un comando futuro propone crear otro proyecto EAS o generar otra clave,
responde **No** y comprueba que has iniciado sesión con una cuenta perteneciente
al equipo.

No crees otro proyecto EAS ni otra clave de firma para futuras compilaciones de
esta misma aplicación. Android solo permite actualizar una aplicación cuando
el nombre de paquete (`co.alchify.app`) y la firma coinciden.

## Generar una APK después de modificar el código

Desde la raíz del repositorio:

```powershell
cd AlchifyAplicacion\Web
npm install
npm run typecheck
npm test
npm run lint
npm run build:android:apk
```

El último comando sube el código a EAS, compila una versión de producción y
descarga automáticamente el resultado en `AlchifyAplicacion/Web/builds/`. El
nombre incluye la versión visible y el número interno, por ejemplo
`Alchify-1.0.0-build-3.apk`. Al terminar también muestra la huella SHA-256, que
permite comprobar que el archivo no se ha alterado al compartirlo.

Las URLs `EXPO_PUBLIC_*` se incorporan al bundle durante la compilación. El
perfil de producción usa por defecto las URLs directas actuales de Cloud Run
definidas en `src/config/restaurants.ts`; si se configura un override en EAS,
debe verificarse antes de compilar porque una APK ya generada no cambia su URL
sin una nueva compilación.

La APK se limita a `arm64-v8a` y activa minificación, reducción de recursos y
compresión del bundle JavaScript para evitar incluir los binarios de emulador y
de arquitecturas antiguas. Para distribuir mediante Google Play, crea el AAB:

```powershell
npm run build:android:aab
```

Google Play genera desde ese AAB una descarga adaptada al dispositivo. El AAB
no se puede instalar directamente ni se publica en Vercel Blob.

Después, el mismo comando sube el archivo a Vercel Blob y actualiza los datos
de la página pública `/descargar` de AlchifyWeb. Para que esa nueva versión se
vea en `alchify.co`, publica los cambios resultantes con `$build` o pide
directamente `$build apk`, que realiza el ciclo completo.

El Blob usa una única ruta canónica (`android/Alchify.apk`): cada compilación
la sobrescribe con la APK nueva. Por ello no se acumulan copias antiguas en el
almacenamiento y el enlace de descarga permanece estable.

La sincronización requiere haber iniciado sesión en la cuenta de Vercel que
gestiona `alchify-web`. Si hiciera falta renovar la sesión:

```powershell
cd AlchifyWeb
npx vercel@latest login
```
El script limita la subida a este cliente; no envía el backend, las webs ni los
demás proyectos que comparten el repositorio.

El `versionCode` aumenta automáticamente en EAS. Si quieres que el usuario vea
un número comercial nuevo, por ejemplo `1.1.0`, cambia además el campo
`expo.version` de `app.json` antes de compilar. Debe seguir el formato de tres
números: `MAYOR.MENOR.PARCHE`.

## Instalar o actualizar la aplicación

1. Descarga el APK en el teléfono o envíalo por un canal privado.
2. Android puede pedir autorización para **instalar aplicaciones desconocidas**
   desde el navegador o gestor de archivos utilizado.
3. Abre el APK y pulsa **Instalar**. Si ya existe una versión anterior firmada
   por el mismo proyecto EAS, Android ofrecerá actualizarla y conservará sus
   datos.

Si Android muestra que el paquete no es compatible o que la firma no coincide,
no desinstales la app de inmediato: comprueba que la APK se generó desde el
mismo proyecto EAS y con su clave original. Desinstalar elimina los datos
locales de la aplicación.

La URL de instalación de EAS es temporal y puede abrirla cualquiera que la
conozca. Conserva el APK descargado en `builds/` y comparte únicamente ese
archivo por vuestro canal interno. La carpeta está excluida de Git y de las
siguientes subidas a EAS porque los binarios no deben guardarse en el código
fuente.

## Notificaciones push

La APK funciona sin Google Play Console. Las notificaciones push nativas de
Android, sin embargo, requieren configurar Firebase Cloud Messaging (FCM) en
el proyecto EAS. La agenda, reservas, mesas y el centro de avisos siguen
funcionando aunque FCM todavía no esté configurado; lo que no llegará serán los
avisos push con la aplicación cerrada.

## Consultar compilaciones anteriores

Las compilaciones y sus enlaces de descarga están disponibles en
<https://expo.dev/builds>. También pueden listarse desde PowerShell:

```powershell
npx eas-cli@latest build:list --platform android
```

Documentación oficial:

- <https://docs.expo.dev/build/setup/>
- <https://docs.expo.dev/build-reference/apk/>
- <https://docs.expo.dev/build-reference/app-versions/>
