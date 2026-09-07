"use client";

import React, { useState } from "react";
import { Search, Filter, Calendar as CalendarIcon, Users, Phone, CheckCircle2, Clock, XCircle, MoreHorizontal, ArrowUpRight, Copy } from "lucide-react";

type StatusType = "ALL" | "confirmada" | "pendiente" | "cancelada";

export default function ReservationEngine() {
  const [activeFilter, setActiveFilter] = useState<StatusType>("ALL");

  // Simulated data strictly adhering to the schema.sql structure:
  // id, fecha, hora, personas, nombre, telefono, estado, codigo_confirmacion, confirmado_en, creado_en
  // Relación mesas: mesa_id, hora_inicio, hora_fin
  const reservations = [
    {
      id: 9402,
      fecha: "2026-09-12",
      hora: "21:30",
      personas: 4,
      nombre: "Daniel Álvarez",
      telefono: "+34 620 11 41 45",
      estado: "confirmada",
      mesa_id: "4",
      ubicacion: "Terraza",
      hora_inicio: "21:30",
      hora_fin: "23:00",
    },
    {
      id: 9405,
      fecha: "2026-09-12",
      hora: "22:00",
      personas: 8,
      nombre: "Laura Fernández",
      telefono: "+34 689 33 28 82",
      estado: "confirmada",
      mesa_id: "2 y 3 unidas",
      ubicacion: "Comedor Interior",
      hora_inicio: "22:00",
      hora_fin: "23:30",
    },
    {
      id: 9408,
      fecha: "2026-09-13",
      hora: "14:00",
      personas: 2,
      nombre: "Marcos García",
      telefono: "+34 611 99 53 09",
      estado: "pendiente",
      mesa_id: "12",
      ubicacion: "Terraza",
      hora_inicio: "14:00",
      hora_fin: "15:30",
    },
    {
      id: 9410,
      fecha: "2026-09-13",
      hora: "21:15",
      personas: 12,
      nombre: "Ana Suárez",
      telefono: "+34 644 22 87 21",
      estado: "confirmada",
      mesa_id: "6, 7 y 8 unidas",
      ubicacion: "Comedor Interior",
      hora_inicio: "21:15",
      hora_fin: "23:15",
    },
    {
      id: 9398,
      fecha: "2026-09-12",
      hora: "20:45",
      personas: 3,
      nombre: "Lucía Menéndez",
      telefono: "+34 670 88 15 51",
      estado: "cancelada",
      mesa_id: "9",
      ubicacion: "Comedor Interior",
      hora_inicio: "20:45",
      hora_fin: "22:15",
    },
  ];

  const filteredData = activeFilter === "ALL"
    ? reservations
    : reservations.filter((r) => r.estado === activeFilter);

  const StatusBadge = ({ status }: { status: string }) => {
    const configs: Record<string, { bg: string; icon: React.ReactNode; text: string }> = {
      confirmada: { bg: "bg-emerald-50 text-emerald-700 border-emerald-200", icon: <CheckCircle2 className="w-3.5 h-3.5" />, text: "Confirmada" },
      pendiente: { bg: "bg-amber-50 text-amber-700 border-amber-200", icon: <Clock className="w-3.5 h-3.5" />, text: "Pendiente" },
      cancelada: { bg: "bg-stone-100 text-stone-600 border-stone-200", icon: <XCircle className="w-3.5 h-3.5" />, text: "Cancelada" },
    };
    const config = configs[status];

    if (!config) return null;
    return (
      <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border text-[11px] font-semibold tracking-wide uppercase ${config.bg}`}>
        {config.icon}
        {config.text}
      </span>
    );
  };

  return (
    <section className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200 overflow-hidden">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header */}
        <div className="text-center max-w-3xl mx-auto mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight mb-5">
            Adiós al libro de <span className="text-amber-500">papel.</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed">
            El tradicional libro de reservas de tu restaurante se sustituye por un libro digital respaldado por una base de datos real. Todo tu equipo tiene acceso inmediato y sincronizado a través de la app de Alchify, asegurando que cada asignación es precisa y sin solapamientos.
          </p>
        </div>

        {/* Database UI Shell */}
        <div className="alchify-reservation-shell bg-white border-2 border-[#11100f] overflow-hidden max-w-[1100px] mx-auto font-sans flex flex-col h-[600px]">
          
          {/* App Header */}
          <div className="min-h-16 border-b-2 border-[#11100f] bg-[#11100f] text-white px-4 sm:px-5 flex items-center justify-between shrink-0">
            <div className="flex items-center gap-4">
              <div className="w-9 h-9 bg-[#ff5a1f] text-[#11100f] flex items-center justify-center font-bold font-['Outfit']">
                A
              </div>
              <div className="text-sm font-bold text-white">
                Libro de Reservas
              </div>
            </div>
            
            <div className="flex items-center gap-3">
              <div className="relative">
                <Search className="w-4 h-4 text-stone-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input 
                  type="text" 
                  placeholder="Buscar teléfono o nombre..." 
                  className="pl-9 pr-4 py-2 text-xs bg-white text-[#11100f] border-0 focus:outline-2 focus:outline-[#ff5a1f] w-64"
                />
              </div>
              <button className="p-1.5 text-stone-500 hover:text-stone-800 hover:bg-stone-100 rounded-md border border-transparent transition-colors">
                <Filter className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Sub-header Tabs */}
          <div className="px-4 sm:px-6 py-4 border-b-2 border-[#11100f] bg-[#ff5a1f] flex items-center gap-5 overflow-x-auto shrink-0">
            <button 
              onClick={() => setActiveFilter("ALL")}
              className={`text-sm font-semibold pb-4 -mb-4 border-b-2 transition-colors ${activeFilter === "ALL" ? "border-amber-500 text-amber-700" : "border-transparent text-stone-500 hover:text-stone-800"}`}
            >
              Todas las reservas
            </button>
            <button 
              onClick={() => setActiveFilter("confirmada")}
              className={`text-sm font-semibold pb-4 -mb-4 border-b-2 transition-colors ${activeFilter === "confirmada" ? "border-emerald-500 text-emerald-700" : "border-transparent text-stone-500 hover:text-stone-800"}`}
            >
              Confirmadas
            </button>
            <button 
              onClick={() => setActiveFilter("pendiente")}
              className={`text-sm font-semibold pb-4 -mb-4 border-b-2 transition-colors ${activeFilter === "pendiente" ? "border-amber-500 text-amber-700" : "border-transparent text-stone-500 hover:text-stone-800"}`}
            >
              Pendientes
            </button>
            <button 
              onClick={() => setActiveFilter("cancelada")}
              className={`text-sm font-semibold pb-4 -mb-4 border-b-2 transition-colors ${activeFilter === "cancelada" ? "border-stone-400 text-stone-700" : "border-transparent text-stone-500 hover:text-stone-800"}`}
            >
              Canceladas
            </button>
          </div>

          {/* Table Container */}
          <div className="flex-1 overflow-auto bg-[#fffaf3]">
            <table className="w-full text-left border-collapse min-w-[900px]">
              <thead className="sticky top-0 bg-[#11100f] text-white z-10">
                <tr className="text-[11px] font-bold text-white/65 tracking-[0.12em] uppercase">
                  <th className="px-6 py-3 font-medium">Estado</th>
                  <th className="px-6 py-3 font-medium">Fecha y Turno</th>
                  <th className="px-6 py-3 font-medium">Cliente</th>
                  <th className="px-6 py-3 font-medium">Asignación Mesa</th>
                  <th className="px-6 py-3 font-medium">Ubicación</th>
                  <th className="px-6 py-3 font-medium w-10"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {filteredData.map((row) => (
                  <tr key={row.id} className="hover:bg-orange-50 transition-colors group">
                    
                    {/* Status */}
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="flex flex-col gap-2">
                        <StatusBadge status={row.estado} />
                        <div className="text-[10px] font-mono text-stone-400 flex items-center gap-1">
                          ID: {row.id}
                        </div>
                      </div>
                    </td>

                    {/* Date & Time */}
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="flex flex-col gap-1">
                        <div className="flex items-center gap-1.5 text-sm font-semibold text-stone-900">
                          <CalendarIcon className="w-3.5 h-3.5 text-stone-400" />
                          {row.fecha}
                        </div>
                        <div className="flex items-center gap-3 text-xs text-stone-500">
                          <span className="flex items-center gap-1"><Clock className="w-3 h-3" /> {row.hora}h</span>
                          <span className="flex items-center gap-1"><Users className="w-3 h-3" /> {row.personas} pax</span>
                        </div>
                      </div>
                    </td>

                    {/* Client */}
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="flex flex-col gap-1">
                        <span className="text-sm font-semibold text-stone-900">{row.nombre}</span>
                        <div className="flex items-center gap-1.5 text-xs text-stone-500 font-mono">
                          <Phone className="w-3 h-3" />
                          {row.telefono}
                        </div>
                      </div>
                    </td>

                    {/* Table Assignment (reservas_mesas) */}
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="flex flex-col gap-1">
                        <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-stone-100 border border-stone-200 text-xs font-bold text-stone-700 w-fit">
                          MESA {row.mesa_id}
                        </span>
                        <span className="text-[11px] text-stone-500 flex items-center gap-1">
                          Bloqueo: {row.hora_inicio} - {row.hora_fin}
                        </span>
                      </div>
                    </td>

                    {/* Ubicacion */}
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className="text-stone-700 font-semibold text-xs bg-stone-100 px-2.5 py-1 rounded-md border border-stone-200">
                        {row.ubicacion}
                      </span>
                    </td>

                    {/* Actions */}
                    <td className="px-6 py-4 whitespace-nowrap text-right">
                      <button className="text-stone-400 hover:text-stone-900 transition-colors p-1 rounded-md hover:bg-stone-100 opacity-0 group-hover:opacity-100">
                        <MoreHorizontal className="w-5 h-5" />
                      </button>
                    </td>

                  </tr>
                ))}
              </tbody>
            </table>
            
            {filteredData.length === 0 && (
              <div className="flex flex-col items-center justify-center h-40 text-stone-400">
                <p className="text-sm">No hay reservas en este estado.</p>
              </div>
            )}
          </div>
          
          {/* Footer bar */}
          <div className="min-h-11 border-t-2 border-[#11100f] bg-[#ff5a1f] px-4 flex items-center justify-between shrink-0 text-[11px] font-semibold text-[#11100f]">
            <div className="flex items-center gap-4">
              <span className="flex items-center gap-1.5">
                <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                Agenda sincronizada en tiempo real
              </span>
              <span>5 reservas visibles</span>
            </div>
            <a href="#" className="flex items-center gap-1 hover:text-amber-600 transition-colors font-medium">
              Abrir libro de reservas <ArrowUpRight className="w-3 h-3" />
            </a>
          </div>

        </div>
      </div>
    </section>
  );
}
