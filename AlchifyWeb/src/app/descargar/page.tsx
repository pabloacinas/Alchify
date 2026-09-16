import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import {
  ArrowLeft,
  Check,
  Download,
  FileDown,
  Settings,
  ShieldCheck,
  Smartphone,
} from "lucide-react";
import Navbar from "@/components/Navbar";
import FinalCta from "@/components/FinalCta";
import release from "@/data/android-release.json";

export const metadata: Metadata = {
  title: "Descargar Alchify para Android",
  description: "Descarga e instala la aplicación privada de Alchify para Android.",
  alternates: { canonical: "https://www.alchify.co/descargar" },
};

function formatSize(bytes: number) {
  return `${Math.round(bytes / 1024 / 1024)} MB`;
}

const steps = [
  {
    icon: Download,
    title: "Descarga el APK",
    body: "Pulsa el botón y espera a que termine. Encontrarás el archivo en Descargas o en la notificación del navegador.",
  },
  {
    icon: Smartphone,
    title: "Abre el instalador",
    body: "Toca el archivo descargado. Android abrirá el instalador de la aplicación de forma automática.",
  },
  {
    icon: Settings,
    title: "Autoriza esta fuente",
    body: "Si Android lo solicita, permite instalar apps desconocidas solo desde el navegador o gestor de archivos que estés usando.",
  },
  {
    icon: ShieldCheck,
    title: "Instala y entra",
    body: "Pulsa Instalar. Cuando termine, abre Alchify e inicia sesión con las credenciales de tu restaurante.",
  },
];

export default function DownloadPage() {
  return (
    <>
      <Navbar />
      <main className="android-download-page">
        <section className="android-download-hero">
          <div className="site-container android-download-hero-grid">
            <div className="android-download-copy">
              <Link href="/" className="back-link">
                <ArrowLeft size={15} /> Volver a Alchify
              </Link>
              <h1>
                Tu sala,
                <br />
                también en Android.
              </h1>
              <p>
                Descarga la aplicación oficial de Alchify para consultar la agenda,
                las reservas y las mesas desde tu teléfono.
              </p>
              <a className="button button-dark android-download-button" href={release.downloadUrl}>
                <FileDown size={20} aria-hidden="true" /> Descargar app
              </a>
              <div
                className="android-release-meta"
                role="group"
                aria-label="Datos de la versión"
              >
                <span>Versión {release.version}</span>
                <span>Compilación {release.buildNumber}</span>
                <span>{formatSize(release.sizeBytes)}</span>
              </div>
            </div>
            <div className="android-mark" aria-hidden="true">
              <div className="android-mark-topline">
                <span>ALCHIFY APP</span>
                <span>ANDROID</span>
              </div>
              <div className="android-mark-logo">
                <Image src="/LogoCircular.png" width={94} height={94} alt="" priority />
              </div>
              <div className="android-mark-copy">
                <strong>Agenda, reservas<br />y mesas.</strong>
                <span>Todo el servicio, en una sola vista.</span>
              </div>
            </div>
          </div>
        </section>

        <section className="android-install-section">
          <div className="site-container">
            <div className="android-install-heading">
              <span className="alchify-rule-label">Instalación</span>
              <h2>Instálala con tranquilidad.</h2>
              <p>El proceso es sencillo. Los nombres de los menús pueden cambiar ligeramente según tu móvil.</p>
            </div>
            <ol className="android-install-steps">
              {steps.map(({ icon: Icon, title, body }, index) => (
                <li key={title}>
                  <span className="android-step-number">0{index + 1}</span>
                  <Icon size={28} aria-hidden="true" />
                  <h3>{title}</h3>
                  <p>{body}</p>
                </li>
              ))}
            </ol>
            <div className="android-safety-note">
              <Check size={24} aria-hidden="true" />
              <div>
                <strong>Instala solo desde esta página oficial.</strong>
                <p>
                  El permiso para instalar desde fuentes desconocidas debe aplicarse únicamente
                  al navegador o gestor de archivos utilizado. Puedes retirarlo al terminar.
                </p>
              </div>
            </div>
            <div className="android-play-protect-note">
              <ShieldCheck size={28} aria-hidden="true" />
              <div>
                <span className="alchify-rule-label">Si aparece Play Protect</span>
                <h3>Es una advertencia habitual al instalar una APK.</h3>
                <p>
                  Comprueba que la descarga procede de Alchify. Después, abre <strong>“Más detalles”</strong> y
                  selecciona <strong>“Instalar de todos modos”</strong> o la opción equivalente de tu dispositivo.
                </p>
              </div>
            </div>
          </div>
        </section>
      </main>
      <FinalCta />
    </>
  );
}
