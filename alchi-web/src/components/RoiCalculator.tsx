"use client";

import React, { useState } from "react";
import { Calculator, TrendingUp, PhoneMissed, Euro, Clock, ArrowRight, Sparkles, ShieldCheck, Plus, Minus, Info } from "lucide-react";

export default function RoiCalculator() {
  const [llamadasMes, setLlamadasMes] = useState<number>(500);
  const [porcentajeNoAtendido, setPorcentajeNoAtendido] = useState<number>(20);
  const [ticketMedio, setTicketMedio] = useState<number>(75);
  const [ratioReservas, setRatioReservas] = useState<number>(50); // % de llamadas que son para reservar

  // Manejadores seguros para inputs numéricos
  const handleLlamadasChange = (val: number) => {
    setLlamadasMes(Math.max(50, Math.min(1500, isNaN(val) ? 0 : val)));
  };

  const handlePorcentajeChange = (val: number) => {
    setPorcentajeNoAtendido(Math.max(1, Math.min(50, isNaN(val) ? 0 : val)));
  };

  const handleTicketChange = (val: number) => {
    setTicketMedio(Math.max(5, Math.min(200, isNaN(val) ? 0 : val)));
  };

  // Cálculos dinámicos de impacto
  const llamadasPerdidas = Math.round((llamadasMes * porcentajeNoAtendido) / 100);
  const mesasPerdidas = Math.round((llamadasPerdidas * ratioReservas) / 100);
  const perdidaMensual = mesasPerdidas * ticketMedio;
  const perdidaAnual = perdidaMensual * 12;

  // Tiempo ahorrado en las llamadas que SÍ se contestarían por IA (estimando 2 min por llamada atendida de media)
  const horasAhorradas = Math.round((llamadasMes * 2) / 60);

  const scrollToContact = () => {
    const el = document.getElementById("contacto");
    if (el) el.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <section id="calculadora-roi" className="py-24 sm:py-32 bg-[#121216] text-stone-100 border-t border-b border-stone-800 relative overflow-hidden">
      
      {/* Resplandor ambiental de iluminación hospitalario */}
      <div className="absolute top-1/3 right-1/4 w-[500px] h-[500px] bg-amber-600/10 rounded-full blur-[160px] pointer-events-none" />
      <div className="absolute bottom-10 left-10 w-[350px] h-[350px] bg-amber-800/10 rounded-full blur-[140px] pointer-events-none" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        
        {/* Encabezado sin kickers sobre el título */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-white leading-tight">
            Calcula cuánto dinero puede estar <span className="text-amber-500">perdiendo tu restaurante</span> cada mes
          </h2>
          <p className="text-stone-300 text-base sm:text-lg leading-relaxed pt-2">
            Ajusta los parámetros con la realidad operativa de tu sala y descubre el impacto económico y el tiempo de camareros que recuperas al automatizar la línea telefónica con <strong className="text-stone-100 font-semibold">Alchi</strong>.
          </p>
        </div>

        {/* Estructura en dos columnas: Inputs de Control + Terminal de Retorno Económico */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start max-w-6xl mx-auto">
          
          {/* Columna Izquierda: Parámetros del Restaurante (7 cols) */}
          <div className="lg:col-span-7 bg-[#0c0c0e] border border-stone-800/90 rounded-3xl p-6 sm:p-10 shadow-2xl space-y-8">
            
            <div className="flex items-center justify-between border-b border-stone-800 pb-5">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400 shrink-0">
                  <Calculator className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-['Outfit'] text-xl font-bold text-white">
                    Variables operativas de tu local
                  </h3>
                  <span className="text-xs text-stone-400 font-normal">
                    Desliza los controles o introduce directamente tus cifras
                  </span>
                </div>
              </div>
              <span className="text-xs font-mono font-bold bg-stone-900 text-amber-400 border border-stone-800 px-3 py-1.5 rounded-full hidden sm:inline-block">
                Simulador en Tiempo Real
              </span>
            </div>

            {/* Campo 1: Llamadas recibidas al mes */}
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <label htmlFor="llamadas-mes" className="text-sm font-bold text-stone-200 flex items-center gap-2">
                  <PhoneMissed className="w-4 h-4 text-amber-400" />
                  <span>Llamadas telefónicas recibidas al mes</span>
                </label>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setLlamadasMes(prev => Math.max(50, prev - 50))}
                    aria-label="Reducir llamadas"
                    className="w-8 h-8 rounded-lg bg-stone-900 border border-stone-800 text-stone-300 hover:bg-stone-800 hover:text-white flex items-center justify-center font-bold transition-colors shadow-inner"
                  >
                    <Minus className="w-3.5 h-3.5" />
                  </button>
                  <input
                    id="llamadas-mes"
                    type="number"
                    min="50"
                    max="1500"
                    value={llamadasMes}
                    onChange={(e) => handleLlamadasChange(parseInt(e.target.value) || 0)}
                    className="w-24 bg-stone-900 border border-stone-700 rounded-lg py-1.5 text-center font-mono font-bold text-amber-400 focus:outline-none focus:border-amber-500 text-sm shadow-inner"
                  />
                  <button
                    type="button"
                    onClick={() => setLlamadasMes(prev => Math.min(1500, prev + 50))}
                    aria-label="Aumentar llamadas"
                    className="w-8 h-8 rounded-lg bg-stone-900 border border-stone-800 text-stone-300 hover:bg-stone-800 hover:text-white flex items-center justify-center font-bold transition-colors shadow-inner"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              <input
                type="range"
                min="100"
                max="1500"
                step="50"
                value={llamadasMes}
                onChange={(e) => handleLlamadasChange(parseInt(e.target.value) || 0)}
                aria-label="Deslizador de llamadas telefónicas al mes"
                className="w-full h-2.5 bg-stone-800 rounded-lg appearance-none cursor-pointer accent-amber-500"
              />
              <div className="flex justify-between text-[11px] font-semibold text-stone-500 px-1">
                <span>100 llamadas</span>
                <span>500 (Por defecto)</span>
                <span>1.500 llamadas</span>
              </div>
            </div>

            {/* Campo 2: Porcentaje de llamadas no atendidas */}
            <div className="space-y-4 pt-2 border-t border-stone-800/80">
              <div className="flex items-center justify-between">
                <label htmlFor="porcentaje-perdidas" className="text-sm font-bold text-stone-200 flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-amber-400" />
                  <span>Porcentaje de llamadas no atendidas</span>
                </label>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setPorcentajeNoAtendido(prev => Math.max(5, prev - 5))}
                    aria-label="Reducir porcentaje perdidas"
                    className="w-8 h-8 rounded-lg bg-stone-900 border border-stone-800 text-stone-300 hover:bg-stone-800 flex items-center justify-center font-bold transition-colors"
                  >
                    <Minus className="w-3.5 h-3.5" />
                  </button>
                  <div className="relative">
                    <input
                      id="porcentaje-perdidas"
                      type="number"
                      min="1"
                      max="50"
                      value={porcentajeNoAtendido}
                      onChange={(e) => handlePorcentajeChange(parseInt(e.target.value) || 0)}
                      className="w-20 bg-stone-900 border border-stone-700 rounded-lg py-1.5 text-center font-mono font-bold text-amber-400 focus:outline-none focus:border-amber-500 text-sm pl-2 pr-6 shadow-inner"
                    />
                    <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-xs font-mono font-bold text-amber-500/80">%</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setPorcentajeNoAtendido(prev => Math.min(50, prev + 5))}
                    aria-label="Aumentar porcentaje perdidas"
                    className="w-8 h-8 rounded-lg bg-stone-900 border border-stone-800 text-stone-300 hover:bg-stone-800 flex items-center justify-center font-bold transition-colors"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              <input
                type="range"
                min="5"
                max="50"
                step="5"
                value={porcentajeNoAtendido}
                onChange={(e) => handlePorcentajeChange(parseInt(e.target.value) || 0)}
                aria-label="Deslizador de porcentaje de llamadas no atendidas"
                className="w-full h-2.5 bg-stone-800 rounded-lg appearance-none cursor-pointer accent-amber-500"
              />
              <div className="flex justify-between text-[11px] font-semibold text-stone-500 px-1">
                <span>5% (Bajo)</span>
                <span>20% (Por defecto)</span>
                <span>50% (Servicio saturado)</span>
              </div>
            </div>

            {/* Campo 3: Cuenta media por mesa */}
            <div className="space-y-4 pt-2 border-t border-stone-800/80">
              <div className="flex items-center justify-between">
                <label htmlFor="ticket-medio" className="text-sm font-bold text-stone-200 flex items-center gap-2">
                  <Euro className="w-4 h-4 text-amber-400" />
                  <span>Cuenta media de una mesa</span>
                </label>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setTicketMedio(prev => Math.max(10, prev - 5))}
                    aria-label="Reducir cuenta media"
                    className="w-8 h-8 rounded-lg bg-stone-900 border border-stone-800 text-stone-300 hover:bg-stone-800 flex items-center justify-center font-bold transition-colors"
                  >
                    <Minus className="w-3.5 h-3.5" />
                  </button>
                  <div className="relative">
                    <input
                      id="ticket-medio"
                      type="number"
                      min="10"
                      max="200"
                      value={ticketMedio}
                      onChange={(e) => handleTicketChange(parseInt(e.target.value) || 0)}
                      className="w-24 bg-stone-900 border border-stone-700 rounded-lg py-1.5 text-center font-mono font-bold text-amber-400 focus:outline-none focus:border-amber-500 text-sm pl-3 pr-6 shadow-inner"
                    />
                    <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs font-mono font-bold text-amber-500/80">€</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setTicketMedio(prev => Math.min(200, prev + 5))}
                    aria-label="Aumentar cuenta media"
                    className="w-8 h-8 rounded-lg bg-stone-900 border border-stone-800 text-stone-300 hover:bg-stone-800 flex items-center justify-center font-bold transition-colors"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              <input
                type="range"
                min="20"
                max="200"
                step="5"
                value={ticketMedio}
                onChange={(e) => handleTicketChange(parseInt(e.target.value) || 0)}
                aria-label="Deslizador de cuenta media de la mesa"
                className="w-full h-2.5 bg-stone-800 rounded-lg appearance-none cursor-pointer accent-amber-500"
              />
              <div className="flex justify-between text-[11px] font-semibold text-stone-500 px-1">
                <span>20 € (Informal)</span>
                <span>75 € (Por defecto)</span>
                <span>200 € (Alta cocina)</span>
              </div>
            </div>

            {/* Nota Explicativa Transparente (Ratio de intención de reserva) */}
            <div className="bg-stone-950 p-4 rounded-2xl border border-stone-800 flex items-start gap-3 text-xs text-stone-400">
              <Info className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
              <div>
                <strong className="text-stone-300 font-semibold">Cálculo honesto y realista:</strong> Este simulador asume que el <strong className="text-amber-400 font-bold">{ratioReservas}%</strong> de las llamadas entrantes tienen intención de reserva (promedio auditado en el sector gastronómico). El otro 50% son consultas sobre carta y horarios que Alchi también resuelve en automático.
              </div>
            </div>

          </div>

          {/* Columna Derecha: Terminal de Impacto Económico (5 cols) */}
          <div className="lg:col-span-5 bg-gradient-to-b from-stone-900/95 to-[#0c0c0e] border border-amber-500/30 rounded-3xl p-6 sm:p-8 shadow-2xl shadow-black/60 relative space-y-7">
            
            <div className="flex items-center justify-between pb-4 border-b border-stone-800">
              <span className="text-xs font-mono uppercase tracking-wider font-bold text-amber-400 flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5" />
                <span>Facturación en riesgo</span>
              </span>
              <span className="text-xs font-semibold text-stone-400">Estimación al mes / año</span>
            </div>

            {/* Tarjeta de Pérdida Mensual */}
            <div className="bg-[#0c0c0e] border border-stone-800 rounded-2xl p-6 relative overflow-hidden group hover:border-amber-500/40 transition-all">
              <div className="absolute top-0 right-0 w-32 h-32 bg-amber-500/5 rounded-full blur-xl pointer-events-none" />
              <span className="text-xs font-bold uppercase tracking-wider text-stone-400 block mb-2">
                Pérdida Mensual Estimada
              </span>
              <div className="flex items-baseline gap-2">
                <span className="font-['Outfit'] text-4xl sm:text-5xl font-extrabold text-white tracking-tight">
                  {perdidaMensual.toLocaleString("es-ES")} <span className="text-amber-400">€</span>
                </span>
                <span className="text-sm text-stone-400 font-medium">/ mes</span>
              </div>
              <p className="text-xs text-stone-400 mt-3 pt-3 border-t border-stone-900 flex items-center justify-between">
                <span>Llamadas sin atender al mes:</span>
                <strong className="text-stone-200 font-mono font-bold">{llamadasPerdidas} llamadas</strong>
              </p>
              <p className="text-xs text-stone-400 mt-1.5 flex items-center justify-between">
                <span>Mesas de reserva perdidas:</span>
                <strong className="text-amber-400 font-mono font-bold">{mesasPerdidas} mesas</strong>
              </p>
            </div>

            {/* Tarjeta de Pérdida Anual Proyectada (Alto Impacto) */}
            <div className="bg-gradient-to-r from-amber-950/40 via-stone-900 to-[#0c0c0e] border border-amber-500/50 rounded-2xl p-6 shadow-xl relative">
              <div className="absolute -right-6 -bottom-6 w-32 h-32 bg-amber-500/10 rounded-full blur-2xl pointer-events-none" />
              <span className="text-xs font-bold uppercase tracking-wider text-amber-300 block mb-1">
                Impacto Anual en tu Cuenta de Resultados
              </span>
              <div className="flex items-baseline gap-2 mt-2">
                <span className="font-['Outfit'] text-4xl sm:text-6xl font-extrabold text-amber-400 tracking-tight">
                  {perdidaAnual.toLocaleString("es-ES")} <span className="text-white">€</span>
                </span>
                <span className="text-sm text-stone-300 font-medium">/ año</span>
              </div>
              <p className="text-xs text-stone-300 mt-3 leading-relaxed">
                Este es el volumen de facturación que tu restaurante regala cada año a la competencia en tu misma zona por encontrar la línea comunicando o desatendida.
              </p>
            </div>

            {/* Ahorro en tiempo del personal de sala */}
            <div className="bg-stone-950 p-5 rounded-2xl border border-stone-800/80 flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-stone-900 border border-stone-800 flex items-center justify-center text-amber-400 shrink-0">
                  <Clock className="w-5 h-5" />
                </div>
                <div>
                  <span className="text-xs font-bold text-stone-400 uppercase tracking-wider block">
                    Tiempo de sala ahorrado
                  </span>
                  <span className="text-sm font-bold text-white block mt-0.5">
                    +{horasAhorradas} horas al mes en comedor
                  </span>
                </div>
              </div>
              <span className="text-[11px] text-stone-400 font-semibold bg-stone-900 px-2.5 py-1 rounded-lg border border-stone-800 text-right shrink-0">
                ~2 min / llamada
              </span>
            </div>

            {/* Botón de Acción Directa hacia Solicitud de Piloto */}
            <div className="pt-2">
              <button
                onClick={scrollToContact}
                className="w-full py-4 px-6 rounded-2xl bg-amber-500 hover:bg-amber-400 text-amber-950 font-extrabold text-base transition-all duration-200 shadow-xl shadow-amber-950/40 hover:scale-[1.01] flex items-center justify-center gap-2.5"
              >
                <ShieldCheck className="w-5 h-5 stroke-[2.5]" />
                <span>Recuperar este ingreso con Alchi</span>
                <ArrowRight className="w-4 h-4 stroke-[2.5]" />
              </button>
              <p className="text-[11px] text-stone-400 text-center mt-3">
                Implantación adaptada a tus horarios de cocina · Sin compromiso de permanencia obligatoria.
              </p>
            </div>

          </div>

        </div>

      </div>
    </section>
  );
}
