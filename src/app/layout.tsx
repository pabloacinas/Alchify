import type { Metadata } from "next";
import { Geist, Geist_Mono, Outfit } from "next/font/google";
import "./globals.css";
import "./product.css";
import "./conversion.css";
import "./phase2.css";
import "./phase3.css";
import "./legal.css";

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
  title: "Alchify - Gestión y automatización de reservas",
  description:
    "Sistema de gestión de reservas para restaurantes con asistente de llamadas con IA, Alchify App y chatbot de WhatsApp.",
  openGraph: {
    title: "Alchify - Todas tus reservas, una sola operación",
    description: "Automatiza llamadas, reservas y mesas desde un único sistema conectado con Alchify App y WhatsApp.",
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
      <body className="min-h-full flex flex-col font-sans bg-[#fffaf3] text-[#11100f] selection:bg-[#ff5a1f] selection:text-[#11100f]">
        {children}
      </body>
    </html>
  );
}
