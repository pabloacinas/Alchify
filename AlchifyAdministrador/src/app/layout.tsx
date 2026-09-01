import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: { default: 'Alchify Administrador', template: '%s · Alchify Admin' },
  description: 'Gestión interna de planes, suscripciones y consumo de Alchify.',
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body>
        {children}
      </body>
    </html>
  );
}
