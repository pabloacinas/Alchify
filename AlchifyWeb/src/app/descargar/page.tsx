import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, FileDown } from "lucide-react";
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

export default function DownloadPage() {
  return (
    <>
      <Navbar />
      <main className="android-download-page">
        <section id="descarga" className="android-download-section" aria-labelledby="download-title">
          <div className="site-container">
            <div className="android-download-content">
              <Link href="/#inicio" className="back-link">
                <ArrowLeft size={15} aria-hidden="true" /> Volver a Alchify
              </Link>
              <h1 id="download-title">Alchify para Android.</h1>
              <p className="android-download-description">
                Tu agenda, reservas y mesas, también en el móvil.
              </p>
              <a className="button button-dark android-download-button" href={release.downloadUrl}>
                <FileDown size={20} aria-hidden="true" /> Descargar app
              </a>
              <div className="android-release-meta" role="group" aria-label="Datos de la versión">
                <span>Versión {release.version}</span>
                <span>Compilación {release.buildNumber}</span>
                <span>{formatSize(release.sizeBytes)}</span>
              </div>
              <div className="android-install-guide">
                <h2>Cómo instalarla</h2>
                <ol>
                  <li>Descarga el APK y ábrelo desde Descargas o la notificación del navegador.</li>
                  <li>Si Android lo solicita, permite instalar aplicaciones desde ese navegador o gestor de archivos. Puedes retirar el permiso al terminar.</li>
                  <li>Pulsa Instalar, abre Alchify e inicia sesión con las credenciales de tu restaurante.</li>
                </ol>
              </div>
            </div>
          </div>
        </section>
      </main>
      <FinalCta />
    </>
  );
}
