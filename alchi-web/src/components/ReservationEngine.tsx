"use client";

import React, { useState } from "react";
import { Database, Calendar, Users, Phone, CheckCircle, Clock, RefreshCcw, XCircle, MessageSquare } from "lucide-react";

type StatusType = "ALL" | "CONFIRMADA" | "PENDIENTE" | "MODIFICADA" | "CANCELADA";

export default function ReservationEngine() {
  const [activeFilter, setActiveFilter] = useState<StatusType>("ALL");

  const simulatedReservations = [
    {
      id: "REF-9402",
      name: "Carlos Mendoza",
      phone: "+34 620 ••• 145",
      date: "Hoy, Viernes",
      time: "21:30h",
      guests: "4 comensales",
      tables: "Mesa 4 (Comedor Sur)",
      status: "CONFIRMADA",
      channel: "WhatsApp enviada",
      note: "Mesa asignada al primer turno",
    },
    {
      id: "REF-9405",
      name: "Elena Rostova",
      phone: "+34 689 ••• 882",
      date: "Hoy, Viernes",
      time: "22:00h",
      guests: "8 comensales",
      tables: "Mesa 2 + Mesa 3 unidas",
      status: "CONFIRMADA",
      channel: "SMS enviado",
      note: "Asignación de dos mesas colindantes",
    },
    {
      id: "REF-9408",
      name: "Javier Gómez",
      phone: "+34 611 ••• 309",
      date: "Mañana, Sábado",
      time: "14:00h",
      guests: "2 comensales",
      tables: "Mesa 12 (Terraza)",
      status: "PENDIENTE",
      channel: "WhatsApp pendiente de respuesta",
      note: "Opción a confirmar o cancelar por chat",
    },
    {
      id: "REF-9410",
      name: "Marta Albéniz",
      phone: "+34 644 ••• 721",
      date: "Mañana, Sábado",
      time: "21:15h",
      guests: "6 comensales",
      tables: "Mesa 6 (Salón Principal)",
      status: "MODIFICADA",
      channel: "Cambio realizado en llamada",
      note: "Hora original modificada de las 20:30h",
    },
    {
      id: "REF-9398",
      name: "Rodrigo Villar",
      phone: "+34 670 ••• 551",
      date: "Hoy, Viernes",
      time: "20:45h",
      guests: "3 comensales",
      tables: "Mesa liberada en sistema",
      status: "CANCELADA",
      channel: "Cancelada por respuesta WhatsApp",
      note: "Mesa reabierta para nuevas reservas",
    },
  ];

  const filteredData = activeFilter === "ALL" 
    ? simulatedReservations 
    : simulatedReservations.filter((r) => r.status === activeFilter);

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "CONFIRMADA":
        return <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-300 text-[11px] font-bold"><CheckCircle className="w-3.5 h-3.5" /> Confirmada</span>;
      case "PENDIENTE":
        return <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-900 border border-amber-300 text-[11px] font-bold"><Clock className="w-3.5 h-3.5" /> Pendiente</span>;
      case "MODIFICADA":
        return <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-blue-100 text-blue-800 border border-blue-300 text-[11px] font-bold"><RefreshCcw className="w-3.5 h-3.5" /> Modificada</span>;
      case "CANCELADA":
        return <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-stone-200 text-stone-700 border border-stone-300 text-[11px] font-bold"><XCircle className="w-3.5 h-3.5" /> Cancelada</span>;
      default:
        return null;
    }
  };

  return (
    <section className="py-24 sm:py-32 bg-white text-[#1c1b18] border-b border-stone-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header (No kicker above title) */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Gestión de reservas en <span className="text-amber-500">base de datos propia</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            <span className="font-['Outfit'] font-bold">Alchi<span className="text-amber-500">fy</span></span> incluye de serie una base de datos propia para organizar y centralizar en tiempo real todas las solicitudes recibidas tanto de día como de noche.
          </p>

          {/* Mandatory exact honesty pledge */}
          <div className="pt-2">
            <p className="font-semibold text-stone-800 text-sm sm:text-base bg-[#faf8f5] py-3 px-5 rounded-xl border border-stone-300 inline-block">
              Comprueba la disponibilidad y evita asignaciones incompatibles dentro del sistema.
            </p>
          </div>
        </div>

        {/* Database Interactive Table */}
        <div className="bg-[#fcfaf7] rounded-2xl border border-stone-300 shadow-lg overflow-hidden max-w-6xl mx-auto">
          
          {/* Top filter control bar */}
          <div className="p-6 bg-stone-100/80 border-b border-stone-200 flex flex-wrap items-center justify-between gap-4">
            <span className="font-['Outfit'] font-bold text-stone-900 text-base sm:text-lg">
              Libro digital de reservas y disponibilidad
            </span>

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
                  className={`text-xs font-semibold px-3.5 py-1.5 rounded-full transition-colors duration-200 ${
                    activeFilter === filter.value
                      ? "bg-amber-800 text-white font-bold"
                      : "bg-white text-stone-700 border border-stone-300 hover:bg-stone-50"
                  }`}
                >
                  {filter.label}
                </button>
              ))}
            </div>
          </div>

          {/* Data list Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse min-w-[750px]">
              <thead>
                <tr className="bg-stone-200/60 text-stone-700 uppercase text-[11px] tracking-wider font-bold border-b border-stone-300">
                  <th className="py-3.5 px-6">Referencia y Estado</th>
                  <th className="py-3.5 px-6">Comensal y Teléfono</th>
                  <th className="py-3.5 px-6">Fecha y Turno</th>
                  <th className="py-3.5 px-6">Asignación de Mesa</th>
                  <th className="py-3.5 px-6">Canal y Observaciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-200 text-sm font-medium">
                {filteredData.map((row) => (
                  <tr key={row.id} className="hover:bg-amber-50/30 transition-colors">
                    
                    {/* Ref & Status */}
                    <td className="py-4 px-6 space-y-1.5">
                      <div className="font-mono text-xs text-stone-500">{row.id}</div>
                      <div>{getStatusBadge(row.status)}</div>
                    </td>

                    {/* Name & Phone */}
                    <td className="py-4 px-6">
                      <div className="font-bold text-stone-900">{row.name}</div>
                      <div className="flex items-center gap-1.5 text-stone-500 text-xs mt-0.5 font-mono">
                        <Phone className="w-3 h-3 text-amber-800" />
                        <span>{row.phone}</span>
                      </div>
                    </td>

                    {/* Date & Time */}
                    <td className="py-4 px-6">
                      <div className="font-semibold text-stone-900">
                        {row.date} · {row.time}
                      </div>
                      <div className="text-stone-600 text-xs mt-0.5">
                        {row.guests}
                      </div>
                    </td>

                    {/* Table allocation */}
                    <td className="py-4 px-6">
                      <span className="bg-amber-100 text-amber-950 font-bold px-3 py-1 rounded text-xs border border-amber-300 inline-block">
                        {row.tables}
                      </span>
                    </td>

                    {/* Channel & Note */}
                    <td className="py-4 px-6 space-y-1">
                      <div className="text-xs font-bold text-stone-800 flex items-center gap-1.5">
                        <MessageSquare className="w-3.5 h-3.5 text-emerald-700" />
                        <span>{row.channel}</span>
                      </div>
                      <div className="text-xs text-stone-500 font-normal">
                        {row.note}
                      </div>
                    </td>

                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Footer note */}
          <div className="bg-stone-100/60 p-4 border-t border-stone-200 text-center text-xs text-stone-600 font-normal">
            Registro con comprobación automática de aforo: evita asignaciones solapadas en comedores, reservados o terrazas.
          </div>

        </div>

      </div>
    </section>
  );
}
