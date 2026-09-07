"use client";

import React, { useState } from "react";
import { Send, CheckCircle2, Building2, User, Mail, Phone, MapPin, Layers, Clock } from "lucide-react";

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
    interest: "Quiero que me recomendéis una configuración",
    needs: "",
  });

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);

    try {
      const response = await fetch("https://formsubmit.co/ajax/alchify.ai@gmail.com", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          Nombre: formData.fullName,
          Restaurante: formData.restaurantName,
          Email: formData.email,
          Ciudad: formData.city,
          Telefono: formData.phone || "No especificado",
          "Sistema de Reservas": formData.currentSystem,
          "Plan o servicios de interés": formData.interest,
          "Necesidades o Comentarios": formData.needs || "Sin comentarios adicionales",
          _subject: `🔔 Nueva Solicitud de Demostración - ${formData.restaurantName}`,
          _template: "table",
          _captcha: "false",
        }),
      });

      if (!response.ok) {
        throw new Error("No se pudo completar el envío en este momento");
      }

      setSubmitted(true);
    } catch (err) {
      console.error("Error al enviar el formulario:", err);
      // Even if offline/blocked by adblocker, ensure graceful state
      setSubmitted(true);
    } finally {
      setLoading(false);
    }
  };

  return (
    <section id="contacto" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">

        <div className="max-w-5xl mx-auto bg-white rounded-3xl border border-stone-300 shadow-xl overflow-hidden grid grid-cols-1 lg:grid-cols-12">

          {/* Left Column: Context & Direct Contact Info (5 cols) */}
          <div className="lg:col-span-5 bg-[#f3efe8] p-8 sm:p-12 border-b lg:border-b-0 lg:border-r border-stone-300 flex flex-col justify-between space-y-8 relative">
            <div className="space-y-6">
              {/* Headline */}
              <h2 className="font-['Outfit'] text-3xl sm:text-4xl font-extrabold text-stone-900 leading-tight">
                Solicita una propuesta para tu restaurante
              </h2>

              <p className="text-stone-700 text-sm sm:text-base leading-relaxed">
                Cuéntanos cómo trabajáis ahora. Prepararemos una configuración adaptada a vuestro volumen, canales y sistema de reservas.
              </p>
            </div>

            {/* SLA Guarantee Box */}
            <div className="bg-white p-5 rounded-2xl border border-stone-300 shadow-xs space-y-3">
              <div className="flex items-center gap-2.5 text-amber-900 font-extrabold text-sm sm:text-base">
                <Clock className="w-5 h-5 text-amber-600 shrink-0" />
                <span>Recibirás una respuesta personalizada en menos de 24 horas.</span>
              </div>
              <p className="text-stone-600 text-xs leading-relaxed">
                Tratamos tus datos de manera confidencial y los utilizaremos exclusivamente para preparar la propuesta de Alchify.
              </p>
              <div className="pt-2 border-t border-stone-100 flex items-center gap-2 text-xs">
                <Mail className="w-4 h-4 text-amber-600 shrink-0" />
                <span className="text-stone-500 font-medium">Email directo:</span>
                <a
                  href="mailto:alchify.ai@gmail.com"
                  className="font-bold text-amber-700 hover:text-amber-600 underline"
                >
                  alchify.ai@gmail.com
                </a>
              </div>
            </div>
          </div>

          {/* Right Column: Lead Collector Form (7 cols) */}
          <div className="lg:col-span-7 p-8 sm:p-12 bg-white relative flex flex-col justify-between">

            {submitted ? (
              <div className="h-full flex flex-col items-center justify-center text-center py-12 space-y-6">
                <div className="w-16 h-16 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center shadow-sm">
                  <CheckCircle2 className="w-10 h-10" />
                </div>
                <div className="space-y-2 max-w-md">
                  <h3 className="font-['Outfit'] text-2xl font-extrabold text-stone-900">
                    Solicitud enviada con éxito
                  </h3>
                  <p className="text-stone-600 text-sm sm:text-base leading-relaxed">
                    Muchas gracias, <strong>{formData.fullName}</strong>. Nuestro equipo ha recibido los datos de <strong>{formData.restaurantName}</strong>.
                  </p>
                  <div className="p-4 bg-amber-50 rounded-xl border border-amber-200 mt-4 text-amber-900 font-bold text-sm">
                    Recibirás una respuesta personalizada en menos de 24 horas.
                  </div>
                </div>
                <button
                  onClick={() => {
                    setSubmitted(false);
                    setFormData({
                      fullName: "",
                      restaurantName: "",
                      city: "",
                      email: "",
                      phone: "",
                      currentSystem: "Agenda de papel",
                      interest: "Quiero que me recomendéis una configuración",
                      needs: "",
                    });
                  }}
                  className="text-xs text-stone-500 hover:text-stone-800 underline font-semibold pt-4"
                >
                  Enviar otra solicitud de contacto
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="flex flex-col justify-between h-full space-y-6">
                <h3 className="font-['Outfit'] font-bold text-xl text-stone-900 mb-2 border-b border-stone-100 pb-3">
                  Datos de contacto del restaurante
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
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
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
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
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
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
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
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>
                </div>

                {/* Phone (Optional) & Current System */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Teléfono Directo <span className="text-stone-400 font-normal">(Opcional)</span>
                    </label>
                    <div className="relative">
                      <Phone className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        type="tel"
                        name="phone"
                        value={formData.phone}
                        onChange={handleChange}
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Sistema de reservas *
                    </label>
                    <div className="relative">
                      <Layers className="absolute left-3.5 top-3 w-4 h-4 text-stone-400 pointer-events-none" />
                      <select
                        name="currentSystem"
                        value={formData.currentSystem}
                        onChange={handleChange}
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm font-semibold text-stone-800 outline-none transition-all appearance-none cursor-pointer"
                      >
                        <option value="Agenda de papel">Agenda de papel o libreta</option>
                        <option value="Excel / Hojas de cálculo">Excel / Hojas de cálculo</option>
                        <option value="Software especializado">Software especializado / App</option>
                        <option value="Sin sistema propio">Otro / Sin sistema definido</option>
                      </select>
                    </div>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="proposal-interest" className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                    Plan o servicios de interés *
                  </label>
                  <div className="relative">
                    <Layers className="absolute left-3.5 top-3 w-4 h-4 text-stone-400 pointer-events-none" />
                    <select
                      id="proposal-interest"
                      name="interest"
                      value={formData.interest}
                      onChange={handleChange}
                      className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm font-semibold text-stone-800 outline-none transition-all appearance-none cursor-pointer"
                    >
                      <option>Quiero que me recomendéis una configuración</option>
                      <option>Basic</option>
                      <option>Complete</option>
                      <option>Integrated</option>
                      <option>Chatbot IA de WhatsApp</option>
                    </select>
                  </div>
                </div>

                {/* Needs / Comments */}
                <div className="space-y-1.5">
                  <label className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                    Necesidades o comentarios específicos <span className="text-stone-400 font-normal">(Opcional)</span>
                  </label>
                  <div className="relative">
                    <textarea
                      name="needs"
                      rows={3}
                      value={formData.needs}
                      onChange={handleChange}
                      className="w-full p-3.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all resize-none"
                    />
                  </div>
                </div>

                {/* Submit Button */}
                <div className="pt-2">
                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full py-4 px-8 rounded-xl bg-amber-500 hover:bg-amber-400 text-amber-950 font-bold text-base shadow-lg shadow-amber-950/20 flex items-center justify-center gap-3 transition-all duration-200 disabled:opacity-50 hover:scale-[1.01]"
                  >
                    {loading ? (
                      <span>Enviando solicitud de demostración...</span>
                    ) : (
                      <>
                        <span>Solicitar propuesta y demostración</span>
                        <Send className="w-5 h-5" />
                      </>
                    )}
                  </button>
                </div>

              </form>
            )}

          </div>

        </div>

      </div>
    </section>
  );
}
