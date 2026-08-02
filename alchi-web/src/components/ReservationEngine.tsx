"use client";

import React, { useState } from "react";
import { Database, Calendar, Users, Phone, CheckCircle, Clock, RefreshCcw, XCircle, MessageSquare, ShieldCheck, Layers } from "lucide-react";

type StatusType = "ALL" | "CONFIRMADA" | "PENDIENTE" | "MODIFICADA" | "CANCELADA";

export default function ReservationEngine() {
  const [activeFilter, setActiveFilter] = useState<StatusType>("ALL");

  const simulatedReservations = [
    {
      id: "RES-9402",
      name: "Carlos Mendoza",
      phone: "+34 620 ••• 145",
      date: "Hoy, Viernes",
      time: "21:30h",
      guests: "4 personas",
      tables: "Mesa 4 (Comedor Sur)",
      status: "CONFIRMADA",
      channel: "WhatsApp Confirmada ✓",
      note: "Asignación directa sin solapamiento",
    },
    {
      id: "RES-9405",
      name: "Elena Rostova",
      phone: "+34 689 ••• 882",
      date: "Hoy, Viernes",
      time: "22:00h",
      guests: "8 personas",
      tables: "Mesa 2 + Mesa 3 (Unidas)",
      status: "CONFIRMADA",
      channel: "SMS Confirmado ✓",
      note: "Asignación multi-mesa inteligente",
    },
    {
      id: "RES-9408",
      name: "Javier Gómez",
      phone: "+34 611 ••• 309",
      date: "Mañana, Sábado",
      time: "14:00h",
      guests: "2 personas",
      tables: "Mesa 12 (Terraza)",
      status: "PENDIENTE",
      channel: "WhatsApp Enviado (Esperando respuesta)",
      note: "Solicitud registrada por voz en madrugada",
    },
    {
      id: "RES-9410",
      name: "Marta Albeniz",
      phone: "+34 644 ••• 721",
      date: "Mañana, Sábado",
      time: "21:15h (Antes 20:30h)",
      guests: "6 personas",
      tables: "Mesa 6 (Salón Privado)",
      status: "MODIFICADA",
      channel: "Modificada en llamada telefónica",
      note: "Propuesta hora alternativa aceptada",
    },
    {
      id: "RES-9398",
      name: "Rodrigo Villar",
      phone: "+34 670 ••• 551",
      date: "Hoy, Viernes",
      time: "20:45h",
      guests: "3 personas",
      tables: "Mesa Liberada al momento",
      status: "CANCELADA",
      channel: "Cancelada vía respuesta WhatsApp",
      note: "Mesa reabierta a nueva disponibilidad",
    },
  ];

  const filteredData = activeFilter === "ALL" 
    ? simulatedReservations 
    : simulatedReservations.filter((r) => r.status === activeFilter);

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "CONFIRMADA":
        return <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-300 text-xs font-bold"><CheckCircle className="w-3.5 h-3.5" /> Confirmada</span>;
      case "PENDIENTE":
        return <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-100 text-amber-900 border border-amber-300 text-xs font-bold"><Clock className="w-3.5 h-3.5 animate-spin" /> Pendiente</span>;
      case "MODIFICADA":
        return <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-blue-100 text-blue-800 border border-blue-300 text-xs font-bold"><RefreshCcw className="w-3.5 h-3.5" /> Modificada</span>;
      case "CANCELADA":
        return <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-stone-200 text-stone-700 border border-stone-300 text-xs font-bold"><XCircle className="w-3.5 h-3.5" /> Cancelada</span>;
      default:
        return null;
    }
  };

  return (
    <section className="py-24 sm:py-32 bg-white text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header & Explicit Honesty Rule */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-amber-800 bg-amber-600/10 px-3.5 py-1.5 rounded-full border border-amber-800/20">
            <Database className="w-3.5 h-3.5 text-amber-800" />
            <span>Motor Lógico de Reservas</span>
          </div>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Gestión Real en Base de Datos <span className="text-amber-800">Nativa</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            Alchi no es solo una voz simpática; alberga un riguroso sistema de gestión informático que administra tus turnos al milímetro en tiempo real.
          </p>

          {/* Highlighted Honesty Box */}
          <div className="bg-[#faf8f5] p-4 rounded-xl border border-amber-700/30 text-stone-800 font-semibold text-sm sm:text-base shadow-sm inline-block max-w-2xl mx-auto mt-2">
            <div className="flex items-center gap-2 justify-center text-amber-900">
              <ShieldCheck className="w-5 h-5 text-amber-700 shrink-0" />
              <span>&ldquo;Comprueba la disponibilidad y evita asignaciones incompatibles dentro del sistema.&rdquo;</span>
            </div>
          </div>
        </div>

        {/* Interactive Database Simulation Table Card */}
        <div className="bg-[#fcfaf7] rounded-2xl border border-stone-300 shadow-xl overflow-hidden max-w-6xl mx-auto">
          
          {/* Controls Bar / Filters */}
          <div className="p-6 bg-stone-100/80 border-b border-stone-200 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <Layers className="w-5 h-5 text-amber-800" />
              <span className="font-['Outfit'] font-bold text-stone-900 text-lg">Libro Digital de Sala (Simulacro en Vivo)</span>
            </div>

            {/* Filter Pills */}
            <div className="flex flex-wrap gap-2">
              {[
                { label: "Todas (5)", value: "ALL" },
                { label: "Confirmadas", value: "CONFIRMADA" },
                { label: "Pendientes", value: "PENDIENTE" },
                { label: "Modificadas", value: "MODIFICADA" },
                { label: "Canceladas", value: "CANCELADA" },
              ].map((filter) => (
                <button
                  key={filter.value}
                  onClick={() => setActiveFilter(filter.value as StatusType)}
                  className={`text-xs font-bold px-3.5 py-1.5 rounded-full transition-all duration-200 ${
                    activeFilter === filter.value
                      ? "bg-amber-800 text-white shadow-md shadow-amber-900/20"
                      : "bg-white text-stone-600 border border-stone-300 hover:border-amber-700/40"
                  }`}
                >
                  {filter.label}
                </button>
              ))}
            </div>
          </div>

          {/* Table Matrix */}
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse min-w-[800px]">
              <thead>
                <tr className="bg-stone-200/50 text-stone-600 uppercase text-[11px] tracking-wider font-bold border-b border-stone-300">
                  <th className="py-4 px-6">ID & Estado</th>
                  <th className="py-4 px-6">Comensal & Teléfono</th>
                  <th className="py-4 px-6">Fecha & Hora</th>
                  <th className="py-4 px-6">Mesa Asignada</th>
                  <th className="py-4 px-6">Canal & Lógica Operativa</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-200 text-sm font-medium">
                {filteredData.map((row) => (
                  <tr key={row.id} className="hover:bg-amber-50/40 transition-colors duration-150">
                    
                    {/* ID & Status */}
                    <td className="py-4 px-6 space-y-1">
                      <div className="font-mono font-bold text-xs text-stone-500">{row.id}</div>
                      <div>{getStatusBadge(row.status)}</div>
                    </td>

                    {/* Name & Phone */}
                    <td className="py-4 px-6">
                      <div className="font-bold text-stone-900 text-base">{row.name}</div>
                      <div className="flex items-center gap-1 text-stone-500 text-xs mt-0.5 font-mono">
                        <Phone className="w-3 h-3 text-amber-700" />
                        <span>{row.phone}</span>
                      </div>
                    </td>

                    {/* Date & Time */}
                    <td className="py-4 px-6">
                      <div className="flex items-center gap-1.5 font-semibold text-stone-900">
                        <Calendar className="w-4 h-4 text-amber-800" />
                        <span>{row.date} · {row.time}</span>
                      </div>
                      <div className="flex items-center gap-1.5 text-stone-600 text-xs mt-0.5">
                        <Users className="w-3.5 h-3.5 text-amber-800" />
                        <span>{row.guests}</span>
                      </div>
                    </td>

                    {/* Table assignment */}
                    <td className="py-4 px-6">
                      <span className="bg-amber-100/60 text-amber-950 font-extrabold px-3 py-1 rounded-lg text-xs border border-amber-300 inline-block shadow-2xs">
                        {row.tables}
                      </span>
                    </td>

                    {/* Channel & Note */}
                    <td className="py-4 px-6 space-y-1">
                      <div className="text-xs font-bold text-stone-800 flex items-center gap-1.5">
                        <MessageSquare className="w-3.5 h-3.5 text-emerald-700" />
                        <span>{row.channel}</span>
                      </div>
                      <div className="text-[11px] text-stone-500 italic">
                        {row.note}
                      </div>
                    </td>

                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Footer Explanatory Note */}
          <div className="bg-[#faf8f5] p-5 border-t border-stone-200 flex flex-col sm:flex-row items-center justify-between text-xs text-stone-500 gap-3">
            <span>
              ✓ <strong>Detección de solapamientos activa:</strong> Si el salón supera el aforo, Alchi propone horas alternativas antes de asignar mesa.
            </span>
            <span className="font-mono bg-stone-200 text-stone-800 px-2.5 py-1 rounded font-semibold">
              Sin dobles reservas ni incompatibilidades
            </span>
          </div>

        </div>

      </div>
    </section>
  );
}
