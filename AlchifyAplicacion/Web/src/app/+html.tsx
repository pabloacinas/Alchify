import { type PropsWithChildren } from 'react';
import { ScrollViewStyleReset } from 'expo-router/html';

const contract = `THESIS: Una agenda de sala donde el tiempo y los cambios de Alchify se leen de un vistazo; rechaza el dashboard de tarjetas. OWN-WORLD: carbón mate, papel marfil, cobre funcional, filas regladas y controles táctiles sobrios. STORY: el camarero identifica el turno, actúa sobre una reserva y vuelve a la agenda sin perder contexto. FIRST VIEWPORT: marca oscura, fecha y búsqueda, secuencia horaria dominante y alta siempre alcanzable. FORM: secuencia operativa, quinta dirección aterrizada por el brief, seed 1bca8cb5. FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, and DESIGN.md`;

export default function Root({ children }: PropsWithChildren) {
  return (
    <html lang="es">
      <head>
        <meta charSet="utf-8" />
        <meta httpEquiv="X-UA-Compatible" content="IE=edge" />
        <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
        <meta name="theme-color" content="#171513" />
        <meta name="description" content="Agenda operativa y reservas de Alchify" />
        <ScrollViewStyleReset />
      </head>
      <body>
        <script dangerouslySetInnerHTML={{ __html: `document.currentScript.before(document.createComment(${JSON.stringify(contract)}))` }} />
        {children}
      </body>
    </html>
  );
}

