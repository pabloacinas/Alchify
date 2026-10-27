# Alchify Web

Web pública Next.js/React, con portada, demos locales de producto, formulario de
información y descarga Android. No es el backend de reservas/pedidos ni el
administrador. La entrada principal es `src/app/page.tsx`; la dirección visual
vigente está en [DESIGN.md](DESIGN.md).

## Información comercial privada

`src/lib/public-commercial.ts` contiene el único indicador
`SHOW_PUBLIC_COMMERCIAL_INFO`, desactivado (`false`) por defecto. Controla la
sección de planes, precios, paquetes y extras, sus enlaces de navegación y los
textos comerciales de garantía y permanencia. Los componentes y los datos se
conservan para poder reactivarlos; con el indicador desactivado, la portada no
importa ni renderiza los componentes de planes y selección, evitando cargar sus
tarifas en el navegador. No se ocultan mediante CSS.

La web mantiene las demos, la calculadora de oportunidades, los precios del
restaurante ficticio y el formulario de información, que no solicita planes ni
envía presupuestos. No cambia la facturación ni las suscripciones del servicio.

Para volver a publicar la información comercial, cambiar el indicador a `true`,
ejecutar `npm run lint` y `npm run build`, y verificar planes, enlaces y FAQ antes
de publicar mediante el proceso de `../docs/build.md`. Es un ajuste de
compilación: requiere reconstruir y publicar la web; no es un interruptor en
tiempo de ejecución ni depende de parámetros de URL o del navegador. El formulario
seguirá solicitando información, sin incorporar una selección de plan.

## Desarrollo y comprobaciones

Desde `AlchifyWeb`:

```powershell
npm install
npm run dev
npm run lint
npm run build
node --experimental-strip-types --test tests/demo-data.test.mjs
```

Los scripts disponibles se definen en `package.json`. La publicación habitual
usa la integración Git de Vercel descrita en [build.md](../docs/build.md).
Los textos de ejemplo y datos de [DEMOS.md](DEMOS.md) no acreditan que una
función del backend esté incluida en las demos ni habilitada en un restaurante concreto:
consultar cada demo y el backend real por separado. Las demos de reservas no
constituyen una demo de pedidos ni escriben en PostgreSQL de producción.

`NEXT_PUBLIC_LIVE_CALL_PHONE` controla el enlace telefónico de la demo real.
Probar ese enlace puede iniciar una llamada real; no hacerlo como prueba de build.
`src/data/android-release.json` conserva los metadatos de la APK publicada;
la compilación y subida se realizan desde `AlchifyAplicacion/Web` y después se
publica esta web. No se versiona el binario en Git.

Consulta [PRODUCT.md](PRODUCT.md) para el contexto comercial y
[la arquitectura](../docs/arquitectura.md) para el sistema operativo completo.
