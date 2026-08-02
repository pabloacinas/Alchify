import React from "react";
import Navbar from "@/components/Navbar";
import Hero from "@/components/Hero";
import ProblemSection from "@/components/ProblemSection";
import HowItWorks from "@/components/HowItWorks";
import FeaturesGrid from "@/components/FeaturesGrid";
import ReservationEngine from "@/components/ReservationEngine";
import InteractiveDemo from "@/components/InteractiveDemo";
import Personalization from "@/components/Personalization";
import IntegrationsSection from "@/components/IntegrationsSection";
import ProcessTimeline from "@/components/ProcessTimeline";
import FaqAccordion from "@/components/FaqAccordion";
import ContactForm from "@/components/ContactForm";
import FinalCta from "@/components/FinalCta";

export default function Home() {
  return (
    <main className="w-full min-h-screen flex flex-col selection:bg-amber-500/20 selection:text-amber-900">
      {/* Top sticky navigation */}
      <Navbar />

      {/* Acto I: Enganche y Promesa de Valor */}
      <Hero />
      <ProblemSection />

      {/* Acto II: El Mecanismo y la Demostración Tangible */}
      <HowItWorks />
      <FeaturesGrid />
      <ReservationEngine />
      <InteractiveDemo />

      {/* Acto III: Adaptabilidad a cada Local y Confianza */}
      <Personalization />
      <IntegrationsSection />
      <ProcessTimeline />

      {/* Acto IV: Eliminación de Dudas y Acción Comercial */}
      <FaqAccordion />
      <ContactForm />
      <FinalCta />
    </main>
  );
}
