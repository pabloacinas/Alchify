"use client";

import React from "react";
import { Phone, CalendarCheck, LayoutDashboard, ArrowRight } from "lucide-react";

export default function ProductOverview() {
  return (
    <section
      id="producto"
      className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200 overflow-hidden"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">

        {/* Header */}
        <div className="text-center max-w-3xl mx-auto mb-20">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Un asistente telefónico que{" "}
            <span className="text-amber-500">gestiona reservas por ti</span>
          </h2>
        </div>

        {/* Block 1 — Hero feature: Image left, text right */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 lg:gap-16 items-center max-w-6xl mx-auto mb-24">
          <div className="relative rounded-2xl overflow-hidden shadow-xl aspect-[4/3]">
            <img
              src="/img-restaurant.png"
              alt="Interior de restaurante con iluminación cálida y teléfono en el podio de recepción"
              className="w-full h-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-stone-900/40 via-transparent to-transparent" />
            <div className="absolute bottom-5 left-5 flex items-center gap-2.5 bg-white/95 backdrop-blur-sm rounded-full px-4 py-2 shadow-lg">
              <div className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
              <span className="text-xs font-bold text-stone-800 tracking-wide">Atendiendo llamadas 24/7</span>
            </div>
          </div>

          <div className="space-y-6">
            <div className="w-12 h-12 rounded-xl bg-amber-50 border border-amber-200/80 flex items-center justify-center">
              <Phone className="w-6 h-6 text-amber-700" />
            </div>
            <h3 className="font-['Outfit'] text-2xl sm:text-3xl font-bold text-stone-900 leading-snug">
              Atiende cada llamada con voz natural
            </h3>
            <p className="text-stone-600 text-base sm:text-lg leading-relaxed max-w-lg">
              Alchi responde al teléfono de tu restaurante los 365 días del año.
              Resuelve dudas sobre carta, horarios y alérgenos como lo haría tu
              mejor empleado.
            </p>
            <a
              href="#voces"
              className="inline-flex items-center gap-2 text-amber-700 font-bold text-sm hover:text-amber-600 transition-colors group"
            >
              <span>Escuchar la voz de Alchi</span>
              <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
            </a>
          </div>
        </div>

        {/* Block 2 — Key value: Text left, image right */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 lg:gap-16 items-center max-w-6xl mx-auto mb-24">
          <div className="space-y-6 order-2 lg:order-1">
            <div className="inline-flex items-center gap-2 bg-amber-50 border border-amber-200/80 rounded-full px-4 py-1.5">
              <CalendarCheck className="w-4 h-4 text-amber-700" />
              <span className="text-xs font-bold text-amber-800 uppercase tracking-wider">Lo más importante</span>
            </div>
            <h3 className="font-['Outfit'] text-2xl sm:text-3xl font-bold text-stone-900 leading-snug">
              Reserva mesas de forma completamente autónoma
            </h3>
            <p className="text-stone-600 text-base sm:text-lg leading-relaxed max-w-lg">
              Comprueba disponibilidad en tiempo real, asigna dinámicamente una
              o varias mesas según el grupo, y registra la reserva en tu libro
              digital. Sin intervención humana.
            </p>
            <a
              href="#demostracion"
              className="inline-flex items-center gap-2 text-amber-700 font-bold text-sm hover:text-amber-600 transition-colors group"
            >
              <span>Ver demostración interactiva</span>
              <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
            </a>
          </div>

          <div className="relative rounded-2xl overflow-hidden shadow-xl aspect-[4/3] order-1 lg:order-2">
            <img
              src="/img-reservations.png"
              alt="Tablet mostrando un libro de reservas digital sobre mesa de madera"
              className="w-full h-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-stone-900/40 via-transparent to-transparent" />
          </div>
        </div>

        {/* Block 3 — App management: Full-width compact banner */}
        <div className="max-w-6xl mx-auto bg-[#121216] rounded-2xl p-8 sm:p-12 flex flex-col sm:flex-row items-center gap-8 shadow-xl">
          <div className="w-14 h-14 rounded-xl bg-amber-500/15 border border-amber-500/25 flex items-center justify-center shrink-0">
            <LayoutDashboard className="w-7 h-7 text-amber-400" />
          </div>
          <div className="flex-1 text-center sm:text-left">
            <h3 className="font-['Outfit'] text-xl sm:text-2xl font-bold text-stone-100 mb-2">
              Tu equipo consulta y gestiona desde la app de Alchify
            </h3>
            <p className="text-stone-400 text-sm sm:text-base leading-relaxed max-w-2xl">
              Los camareros acceden al libro de reservas online para ver,
              modificar o cancelar lo que ha gestionado el bot. Control total,
              cero papel.
            </p>
          </div>
          <a
            href="#contacto"
            className="shrink-0 inline-flex items-center gap-2 bg-amber-500 hover:bg-amber-400 text-amber-950 font-bold px-6 py-3 rounded-full shadow-lg transition-colors text-sm"
          >
            <span>Solicitar acceso</span>
            <ArrowRight className="w-4 h-4" />
          </a>
        </div>

      </div>
    </section>
  );
}
