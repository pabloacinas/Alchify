import type { Metadata } from "next";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import FinalCta from "@/components/FinalCta";

export const metadata: Metadata = {
  title: "Aviso legal | Alchify",
  description:
    "Información legal e identificativa del titular del sitio web Alchify.",
  alternates: { canonical: "https://www.alchify.co/aviso-legal" },
  robots: { index: true, follow: true },
};

export default function LegalNoticePage() {
  return (
    <main className="flex min-h-screen w-full flex-col bg-[#fffaf3] text-[#11100f] selection:bg-[#ff5a1f] selection:text-[#11100f]">
      <Navbar />

      <article className="w-full flex-1 border-b border-[#11100f]">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8 lg:py-24">
          <div className="max-w-3xl">
            <h1 className="font-['Outfit'] text-4xl font-extrabold tracking-[-0.04em] sm:text-5xl lg:text-6xl">
              Aviso legal
            </h1>
            <p className="mt-6 max-w-[68ch] text-base leading-7 text-[#11100f]/75 sm:text-lg">
              Información identificativa del titular del sitio web alchify.co.
            </p>

            <div
              aria-labelledby="titular-heading"
              className="mt-12 border-y border-[#11100f] sm:mt-16"
            >
              <h2
                id="titular-heading"
                className="border-b border-[#11100f] py-5 font-['Outfit'] text-2xl font-bold tracking-[-0.03em] sm:text-3xl"
              >
                Datos del titular
              </h2>
              <dl className="divide-y divide-[#11100f]/20">
                <div className="grid gap-2 py-5 sm:grid-cols-[12rem_1fr] sm:gap-6">
                  <dt className="font-bold">Titular</dt>
                  <dd>Pablo Acinas Suárez</dd>
                </div>
                <div className="grid gap-2 py-5 sm:grid-cols-[12rem_1fr] sm:gap-6">
                  <dt className="font-bold">Nombre comercial</dt>
                  <dd>Alchify</dd>
                </div>
                <div className="grid gap-2 py-5 sm:grid-cols-[12rem_1fr] sm:gap-6">
                  <dt className="font-bold">Condición</dt>
                  <dd>Empresario individual / trabajador autónomo</dd>
                </div>
                <div className="grid gap-2 py-5 sm:grid-cols-[12rem_1fr] sm:gap-6">
                  <dt className="font-bold">Web</dt>
                  <dd>
                    <Link
                      href="https://alchify.co"
                      className="font-semibold text-[#d83c08] underline underline-offset-4 hover:text-[#11100f] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#ff5a1f]"
                    >
                      https://alchify.co
                    </Link>
                  </dd>
                </div>
              </dl>
            </div>

            <p className="mt-8 max-w-[68ch] text-base leading-7 text-[#11100f]/75">
              Alchify es el nombre comercial bajo el que Pablo Acinas Suárez,
              como empresario individual, opera este sitio web.
            </p>
          </div>
        </div>
      </article>

      <FinalCta />
    </main>
  );
}
