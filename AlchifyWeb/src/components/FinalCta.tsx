import Image from "next/image";
import Link from "next/link";
import { SHOW_PUBLIC_COMMERCIAL_INFO } from "@/lib/public-commercial";

export default function FinalCta() {
  return (
    <footer className="site-footer">
      <div className="site-container footer-grid">
        <div className="footer-brand">
          <Link href="/#inicio" className="brand" aria-label="Alchify, inicio">
            <Image src="/LogoCircular.png" alt="" width={34} height={34} />
            <span>Alchi<span className="brand-accent">fy</span></span>
          </Link>
          <p>Gestión de reservas automatizada con inteligencia artificial.</p>
          <span>Llamadas · WhatsApp · Reservas · Mesas</span>
        </div>
        <nav aria-label="Navegación del pie">
          <Link href="/#como-funciona">Producto</Link>
          <Link href="/#demo-llamada">Asistente de llamadas</Link>
          <Link href="/#demo-whatsapp">WhatsApp</Link>
          <Link href="/#demo-app">Alchify App</Link>
          <Link href="/#demostracion">Demostración</Link>
          {SHOW_PUBLIC_COMMERCIAL_INFO && <Link href="/#planes">Planes</Link>}
          <Link href="/#faq">Preguntas frecuentes</Link>
          <Link href="/#contacto">Contacto</Link>
        </nav>
        <div className="footer-legal">
          <p>Alchify es una marca operada por <strong>Pablo Acinas Suárez</strong>.</p>
          <span>© 2026 Alchify. Todos los derechos reservados.</span>
          <Link href="/aviso-legal#aviso-legal">Aviso legal</Link>
          <Link href="/aviso-legal#privacidad">Política de privacidad</Link>
        </div>
      </div>
    </footer>
  );
}
