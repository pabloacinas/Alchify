import type { Metadata } from "next";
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
    title: "Descarga la aplicación",
    body: "Pulsa el botón de descarga y espera a que termine. El archivo aparecerá en Descargas.",
  },
  {
    icon: Settings,
    title: "Permite esta instalación",
    body: "Si Android te lo pide, autoriza temporalmente a tu navegador o gestor de archivos para instalar apps desconocidas.",
  },
  {
    icon: ShieldCheck,
    title: "Abre el archivo e instala",
    body: "Toca la APK descargada, elige Instalar y abre Alchify cuando Android termine.",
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
                Alchify en
                <br />
                tu Android.
              </h1>
              <p>
                Instala la aplicación privada directamente en tu teléfono. No
                necesitas Google Play ni crear ninguna cuenta nueva.
              </p>
              <a className="button button-dark android-download-button" href={release.downloadUrl}>
                <FileDown size={20} aria-hidden="true" /> Descargar APK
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
              <Smartphone size={116} strokeWidth={1.25} />
              <span>ANDROID</span>
            </div>
          </div>
        </section>

        <section className="android-install-section">
          <div className="site-container">
            <div className="android-install-heading">
              <span className="alchify-rule-label">Instalación</span>
              <h2>Tres pasos y listo.</h2>
              <p>Android puede mostrar un aviso porque la aplicación no procede de Google Play.</p>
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
                <strong>Es una versión firmada de Alchify.</strong>
                <p>
                  Autoriza únicamente la app desde la que abras el archivo. Puedes
                  desactivar de nuevo ese permiso al terminar la instalación.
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
