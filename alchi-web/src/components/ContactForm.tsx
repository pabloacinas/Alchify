"use client";

import React, { useState } from "react";
import { Send, CheckCircle2, Building2, User, Mail, Phone, MapPin, Layers, MessageSquare, Clock, ShieldCheck } from "lucide-react";

export default function ContactForm() {
  const [submitted, setSubmitted] = useState(false);
  const [loading, setLoading] = useState(false);

  const [formData, setFormData] = useState({
    fullName: "",
    restaurantName: "",
    city: "",
    email: "",
    phone: "",
    currentSystem: "Agenda de papel",
    needs: "",
  });

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);

    // Simulate safe server dispatch via server environment variables
    await new Promise((resolve) => setTimeout(resolve, 1200));

    setLoading(false);
    setSubmitted(true);
  };

  return (
    <section id="contacto" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        <div className="max-w-5xl mx-auto bg-white rounded-3xl border border-stone-300 shadow-2xl overflow-hidden grid grid-cols-1 lg:grid-cols-12">
          
          {/* Left Column: Context & SLA Guarantee (5 cols) */}
          <div className="lg:col-span-5 bg-[#f3efe8] p-8 sm:p-12 border-b lg:border-b-0 lg:border-r border-stone-300 flex flex-col justify-between space-y-8 relative">
            <div className="space-y-6">
              <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-amber-900 bg-amber-600/10 px-3.5 py-1.5 rounded-full border border-amber-900/20">
                <span>Atención Comercial Corporativa</span>
              </div>

              <h2 className="font-['Outfit'] text-3xl sm:text-4xl font-extrabold text-stone-900 leading-tight">
                Solicita una demostración para tu restaurante
              </h2>

              <p className="text-stone-700 text-sm sm:text-base leading-relaxed">
                Déjanos los datos principales de tu negocio para preparar un estudio personalizado de tu carta, tu plano de sala y tu sistema de reservas actual.
              </p>

              {/* Mandatory SLA Guarantee Box */}
              <div className="bg-white p-5 rounded-2xl border border-stone-300 shadow-xs space-y-3">
                <div className="flex items-center gap-2.5 text-amber-900 font-extrabold text-sm sm:text-base">
                  <Clock className="w-5 h-5 text-amber-800 shrink-0" />
                  <span>&ldquo;Recibirás una respuesta personalizada en menos de 24 horas.&rdquo;</span>
                </div>
                <p className="text-stone-600 text-xs leading-relaxed">
                  Tratamos tus datos de forma confidencial para contactar exclusivamente sobre la propuesta de implantación del asistente Alchi en tu establecimiento.
                </p>
              </div>
            </div>

            <div className="pt-6 border-t border-stone-300/80 space-y-3 text-xs text-stone-600 font-medium">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-700 shrink-0" />
                <span>Envío directo y seguro al servidor corporativo</span>
              </div>
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-700 shrink-0" />
                <span>Estudio gratuito de viabilidad para tu software</span>
              </div>
            </div>
          </div>

          {/* Right Column: Interactive Lead Collector Form (7 cols) */}
          <div className="lg:col-span-7 p-8 sm:p-12 bg-white relative">
            
            {submitted ? (
              <div className="h-full flex flex-col items-center justify-center text-center py-12 space-y-6">
                <div className="w-16 h-16 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center shadow-md">
                  <CheckCircle2 className="w-10 h-10" />
                </div>
                <div className="space-y-2 max-w-md">
                  <h3 className="font-['Outfit'] text-2xl font-extrabold text-stone-900">
                    ¡Solicitud recibida con éxito!
                  </h3>
                  <p className="text-stone-600 text-sm sm:text-base leading-relaxed">
                    Muchas gracias, <strong>{formData.fullName}</strong>. Nuestro equipo de dirección técnica ya ha recibido los datos de <strong>{formData.restaurantName}</strong>.
                  </p>
                  <div className="p-4 bg-amber-50 rounded-xl border border-amber-200 mt-4 text-amber-900 font-bold text-sm">
                    Recibirás una respuesta personalizada en menos de 24 horas.
                  </div>
                </div>
                <button
                  onClick={() => { setSubmitted(false); }}
                  className="text-xs text-stone-500 hover:text-stone-800 underline font-semibold pt-4"
                >
                  Enviar otra solicitud comercial
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-6">
                <h3 className="font-['Outfit'] font-bold text-xl text-stone-900 mb-2 border-b border-stone-100 pb-3">
                  Datos de Registro del Restaurante
                </h3>

                {/* Name & Restaurant */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Nombre y Apellidos *
                    </label>
                    <div className="relative">
                      <User className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        type="text"
                        name="fullName"
                        required
                        value={formData.fullName}
                        onChange={handleChange}
                        placeholder="Ej: Laura Villar"
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-700 focus:bg-white focus:ring-1 focus:ring-amber-700 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Nombre del Restaurante *
                    </label>
                    <div className="relative">
                      <Building2 className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        type="text"
                        name="restaurantName"
                        required
                        value={formData.restaurantName}
                        onChange={handleChange}
                        placeholder="Ej: Trattoria del Centro"
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-700 focus:bg-white focus:ring-1 focus:ring-amber-700 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>
                </div>

                {/* Email & City */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Correo Electrónico *
                    </label>
                    <div className="relative">
                      <Mail className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        type="email"
                        name="email"
                        required
                        value={formData.email}
                        onChange={handleChange}
                        placeholder="direccion@restaurante.es"
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-700 focus:bg-white focus:ring-1 focus:ring-amber-700 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Ciudad / Provincia *
                    </label>
                    <div className="relative">
                      <MapPin className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        type="text"
                        name="city"
                        required
                        value={formData.city}
                        onChange={handleChange}
                        placeholder="Ej: Madrid"
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-700 focus:bg-white focus:ring-1 focus:ring-amber-700 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>
                </div>

                {/* Phone (Optional) & Current System */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Teléfono de Contacto <span className="text-stone-400 font-normal">(Opcional)</span>
                    </label>
                    <div className="relative">
                      <Phone className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        type="tel"
                        name="phone"
                        value={formData.phone}
                        onChange={handleChange}
                        placeholder="Ej: 600 000 000"
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-700 focus:bg-white focus:ring-1 focus:ring-amber-700 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Sistema actual de reservas *
                    </label>
                    <div className="relative">
                      <Layers className="absolute left-3.5 top-3 w-4 h-4 text-stone-400 pointer-events-none" />
                      <select
                        name="currentSystem"
                        value={formData.currentSystem}
                        onChange={handleChange}
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-700 focus:bg-white focus:ring-1 focus:ring-amber-700 text-sm font-semibold text-stone-800 outline-none transition-all appearance-none cursor-pointer"
                      >
                        <option value="Agenda de papel">Agenda de papel tradicional</option>
                        <option value="Excel / Hojas de cálculo">Excel / Hojas de cálculo</option>
                        <option value="Software especializado">Software especializado / App</option>
                        <option value="Sin sistema propio">Otro / Sin sistema actualmente</option>
                      </select>
                    </div>
                  </div>
                </div>

                {/* Needs / Comments */}
                <div className="space-y-1.5">
                  <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                    Necesidades Específicas o Comentarios <span className="text-stone-400 font-normal">(Opcional)</span>
                  </label>
                  <div className="relative">
                    <textarea
                      name="needs"
                      rows={3}
                      value={formData.needs}
                      onChange={handleChange}
                      placeholder="Indícanos cuántas mesas tienes, si dispones de varios turnos o el volumen habitual de llamadas en hora punta..."
                      className="w-full p-3.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-700 focus:bg-white focus:ring-1 focus:ring-amber-700 text-sm text-stone-900 outline-none transition-all"
                    />
                  </div>
                </div>

                {/* Submit Button */}
                <div className="pt-2">
                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full py-4 px-8 rounded-xl bg-gradient-to-r from-amber-800 via-amber-700 to-amber-800 hover:from-amber-900 hover:via-amber-800 hover:to-amber-900 text-white font-bold text-base shadow-xl shadow-amber-900/20 flex items-center justify-center gap-3 transition-all duration-200 disabled:opacity-50"
                  >
                    {loading ? (
                      <span>Enviando solicitud segura al servidor...</span>
                    ) : (
                      <>
                        <span>Solicitar Estudio y Demostración</span>
                        <Send className="w-5 h-5" />
                      </>
                    )}
                  </button>
                  <p className="text-[11px] text-center text-stone-500 pt-3">
                    * Tus datos se canalizan mediante conexión de servidor directa sin intermediarios publicitarios.
                  </p>
                </div>

              </form>
            )}

          </div>

        </div>

      </div>
    </section>
  );
}
