import type { Metadata } from "next";
import { Geist, Geist_Mono, Outfit } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

const outfit = Outfit({
  variable: "--font-outfit",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
});

export const metadata: Metadata = {
  title: "Alchify - Asistencia Telefónica Inteligente",
  description:
    "Atención telefónica 24/7 con conversación natural humana, gestión de reservas en tiempo real en base de datos propia y confirmaciones automáticas por WhatsApp y SMS para restaurantes.",
  openGraph: {
    title: "Alchify - Asistencia Telefónica Inteligente",
    description: "Nunca vuelvas a perder una llamada en hora punta. Automatización de reservas y atención al cliente por voz para hostelería.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="es"
      className={`${geistSans.variable} ${geistMono.variable} ${outfit.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col font-sans bg-[#faf8f5] text-[#1c1b18] selection:bg-amber-500/20 selection:text-amber-900">
        {children}
      </body>
    </html>
  );
}
