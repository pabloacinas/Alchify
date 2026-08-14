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
  icons: {
    icon: "/LogoCircular.png",
    shortcut: "/LogoCircular.png",
    apple: "/LogoCircular.png",
  },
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
  const impeccableContract = `<!--
THESIS: Alchify eliminates missed restaurant phone calls and automates reservations with natural voice AI and real-time database logic, replacing rigid IVR menus with hospitality calm.
OWN-WORLD: Obsidian night dining atmosphere and warm ivory informational spaces, accented with hospitality copper (#b45309) and ambient amber. Zero cyber-AI clichés.
STORY: Restaurant decision-makers witness an interactive voice-to-table demo, verify logical table constraints and custom integrations, and request a personalized proposal.
FIRST VIEWPORT: Dark obsidian hero featuring a real-time conversational acoustic wave alongside an automated WhatsApp reservation confirmation badge and direct demo CTA.
FORM: Assigned candidate 3 (Hostess Podium & Real-Time Waveform Center, seed key 17ee7f6a).
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, and DESIGN.md
-->`;

  return (
    <html
      lang="es"
      className={`${geistSans.variable} ${geistMono.variable} ${outfit.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col font-sans bg-[#faf8f5] text-[#1c1b18] selection:bg-amber-500/20 selection:text-amber-900">
        <div dangerouslySetInnerHTML={{ __html: impeccableContract }} />
        {children}
      </body>
    </html>
  );
}
