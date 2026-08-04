import React from "react";
import Navbar from "@/components/Navbar";
import Hero from "@/components/Hero";
import ProblemSection from "@/components/ProblemSection";
import RoiCalculator from "@/components/RoiCalculator";
import HowItWorks from "@/components/HowItWorks";
import FeaturesGrid from "@/components/FeaturesGrid";
import ReservationEngine from "@/components/ReservationEngine";
import InteractiveDemo from "@/components/InteractiveDemo";
import VoiceAudition from "@/components/VoiceAudition";
import ProcessTimeline from "@/components/ProcessTimeline";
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
      <RoiCalculator />

      {/* Acto II: El Mecanismo y la Demostración Tangible */}
      <HowItWorks />
      <FeaturesGrid />
      <ReservationEngine />
      <VoiceAudition />
      <InteractiveDemo />

      {/* Acto III: Integraciones, Proceso y Confianza */}
      <ProcessTimeline />

      {/* Acto IV: Eliminación de Dudas y Acción Comercial */}
      <ContactForm />
      <FinalCta />
    </main>
  );
}
