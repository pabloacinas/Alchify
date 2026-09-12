import Image from "next/image";
import Link from "next/link";
import React from "react";

export default function FinalCta() {
  return (
    <footer className="w-full bg-[#0c0c0e] text-stone-100 border-t border-stone-800/80">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-6 text-xs text-stone-400">
          
          {/* Brand Info */}
          <div className="flex items-center gap-3">
            <Image src="/LogoCircular.png" alt="Alchify Logo" width={28} height={28} className="object-contain" />
            <span className="font-['Outfit'] font-bold text-stone-200 text-base tracking-tight">
              Alchi<span className="text-amber-500">fy</span>
            </span>
            <span className="text-stone-600">|</span>
            <span>Gestión y automatización de reservas</span>
          </div>

          {/* Copyright and legal links */}
          <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-[#fffaf3]">
            <span>Alchify es un nombre comercial de Pablo Acinas Suárez.</span>
            <span>© 2026 Alchify. Todos los derechos reservados.</span>
            <Link
              href="/aviso-legal"
              className="text-stone-400 underline decoration-stone-600 underline-offset-4 transition-colors hover:text-stone-200 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#ff5a1f]"
            >
              Aviso legal
            </Link>
          </div>

        </div>
      </div>
    </footer>
  );
}
