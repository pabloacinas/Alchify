"use client";

import React, { useState } from "react";
import Link from "next/link";
import { SHOW_PUBLIC_COMMERCIAL_INFO } from "@/lib/public-commercial";
import { Send, CheckCircle2, User, Mail, Phone, MapPin, MessageCircle } from "lucide-react";

// Keep the privacy notice available without blocking the form while hidden.
const showPrivacyNotice = false;

export default function ContactForm() {
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [loading, setLoading] = useState(false);
  const [privacyRead, setPrivacyRead] = useState(false);

  const [formData, setFormData] = useState({
    fullName: "",
    city: "",
    email: "",
    phone: "",
  });

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const response = await fetch("https://formsubmit.co/ajax/contacto@alchify.co", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          Nombre: formData.fullName,
          Email: formData.email,
          Ciudad: formData.city,
          Telefono: formData.phone || "No especificado",
          _subject: `Nueva solicitud de información - ${formData.fullName}`,
          _template: "table",
          _captcha: "false",
        }),
      });

      if (!response.ok) {
        throw new Error("No se pudo completar el envío en este momento");
      }

      const result = await response.json();
      if (result.success !== true && result.success !== "true") {
        throw new Error("El servicio no ha confirmado el envío");
      }
      setSubmitted(true);
    } catch (err) {
      console.error("Error al enviar el formulario:", err);
      setError("No hemos podido enviar la solicitud. Inténtalo de nuevo o escríbenos a contacto@alchify.co.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section id="contacto" className="conversion-contact py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">

        <div className="contact-v2-shell max-w-5xl mx-auto bg-white rounded-3xl border border-stone-300 shadow-xl overflow-hidden grid grid-cols-1 lg:grid-cols-12">

          {/* Left Column: Context & Direct Contact Info (5 cols) */}
          <div className="contact-v2-copy lg:col-span-5 bg-[#f3efe8] p-8 sm:p-12 border-b lg:border-b-0 lg:border-r border-stone-300 flex flex-col justify-between space-y-8 relative">
            <div className="space-y-6">
              {/* Headline */}
              <h2 className="font-['Outfit'] text-3xl sm:text-4xl font-extrabold text-stone-900 leading-tight">
                Hablemos de tu restaurante.
              </h2>

              <p className="text-stone-700 text-sm sm:text-base leading-relaxed">
                Solicita información sobre Alchify o contacta directamente con nosotros. Te ayudaremos a resolver tus dudas.
              </p>
            </div>

            <div className="contact-direct" aria-label="Contacto directo">
              <h3>Contacta con nosotros</h3>
              <a className="contact-direct-link" href="mailto:contacto@alchify.co">
                <Mail aria-hidden="true" />
                <span>contacto@alchify.co</span>
              </a>
              <a className="contact-direct-link" href="tel:+34684633443">
                <Phone aria-hidden="true" />
                <span>+34 684 633 443</span>
              </a>
              <a className="contact-whatsapp" href="https://wa.me/34684633443" target="_blank" rel="noopener noreferrer">
                <MessageCircle aria-hidden="true" />
                Contactar por WhatsApp
              </a>
              {SHOW_PUBLIC_COMMERCIAL_INFO && <p>30 días sin riesgo · Sin permanencia</p>}
            </div>
          </div>

          {/* Right Column: Lead Collector Form (7 cols) */}
          <div className="contact-v2-form lg:col-span-7 p-8 sm:p-12 bg-white relative flex flex-col justify-between">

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
                    Muchas gracias, <strong>{formData.fullName}</strong>. Hemos recibido tu solicitud de información.
                  </p>
                  <div className="p-4 bg-amber-50 rounded-xl border border-amber-200 mt-4 text-amber-900 font-bold text-sm">
                    Recibirás una respuesta personalizada en menos de 24 horas.
                  </div>
                </div>
                <button
                  onClick={() => {
                    setSubmitted(false);
                    setPrivacyRead(false);
                    setFormData({
                      fullName: "",
                      city: "",
                      email: "",
                      phone: "",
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
                  Solicitar información
                </h3>

                {/* Nombre y apellidos */}
                <div className="grid grid-cols-1 gap-5">
                  <div className="space-y-1.5">
                    <label htmlFor="contact-full-name" className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Nombre y Apellidos *
                    </label>
                    <div className="relative">
                      <User className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        id="contact-full-name"
                        type="text"
                        name="fullName"
                        autoComplete="name"
                        required
                        value={formData.fullName}
                        onChange={handleChange}
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>

                </div>

                {/* Email & City */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <div className="space-y-1.5">
                    <label htmlFor="contact-email" className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Correo Electrónico *
                    </label>
                    <div className="relative">
                      <Mail className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        id="contact-email"
                        type="email"
                        name="email"
                        autoComplete="email"
                        required
                        value={formData.email}
                        onChange={handleChange}
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <label htmlFor="contact-city" className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                      Ciudad / Provincia *
                    </label>
                    <div className="relative">
                      <MapPin className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                      <input
                        id="contact-city"
                        type="text"
                        name="city"
                        autoComplete="address-level2"
                        required
                        value={formData.city}
                        onChange={handleChange}
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
                      />
                    </div>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="contact-phone" className="block text-xs font-bold text-stone-700 uppercase tracking-wider">
                    Teléfono Directo <span className="text-stone-400 font-normal">(Opcional)</span>
                  </label>
                  <div className="relative">
                    <Phone className="absolute left-3.5 top-3 w-4 h-4 text-stone-400" />
                    <input
                      id="contact-phone"
                      type="tel"
                      name="phone"
                      autoComplete="tel"
                      value={formData.phone}
                      onChange={handleChange}
                      className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-stone-50 border border-stone-300 focus:border-amber-600 focus:bg-white focus:ring-1 focus:ring-amber-600 text-sm text-stone-900 outline-none transition-all"
                    />
                  </div>
                </div>

                {showPrivacyNotice && <div className="contact-privacy-notice">
                  <div className="contact-privacy-check">
                    <input
                      id="privacy-read"
                      name="privacyRead"
                      type="checkbox"
                      required
                      checked={privacyRead}
                      onChange={(event) => setPrivacyRead(event.target.checked)}
                    />
                    <label htmlFor="privacy-read">
                      He leído la <Link href="/aviso-legal#privacidad">Política de privacidad</Link>. *
                    </label>
                  </div>
                  <p>
                    <strong>Responsable:</strong> Pablo Acinas Suárez (Alchify).{" "}
                    <strong>Finalidad:</strong> atender tu solicitud de información.{" "}
                    <strong>Base jurídica:</strong> medidas precontractuales solicitadas por ti. Puedes ejercer tus derechos escribiendo a{" "}
                    <a href="mailto:contacto@alchify.co">contacto@alchify.co</a>.
                  </p>
                </div>}

                {error && <p role="alert" className="proposal-error">{error}</p>}

                {/* Submit Button */}
                <div className="pt-2">
                  <button
                    type="submit"
                    disabled={loading}
                    className="contact-submit w-full py-4 px-8 rounded-xl bg-amber-500 hover:bg-amber-400 text-amber-950 font-bold text-base shadow-lg shadow-amber-950/20 flex items-center justify-center gap-3 transition-all duration-200 disabled:opacity-50 hover:scale-[1.01]"
                  >
                    {loading ? (
                      <span>Enviando solicitud...</span>
                    ) : (
                      <>
                        <span>Solicitar información</span>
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
