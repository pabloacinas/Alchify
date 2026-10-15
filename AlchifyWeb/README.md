This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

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

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
