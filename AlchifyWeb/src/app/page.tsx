import React from "react";
import Navbar from "@/components/Navbar";
import Hero from "@/components/Hero";
import RoiCalculator from "@/components/RoiCalculator";
import DemoHub from "@/components/DemoHub";
import VoiceAudition from "@/components/VoiceAudition";
import { SHOW_PUBLIC_COMMERCIAL_INFO } from "@/lib/public-commercial";
import PublicPlans from "@/components/PublicPlans";
import ContactForm from "@/components/ContactForm";
import FinalCta from "@/components/FinalCta";
import FaqAccordion from "@/components/FaqAccordion";
import {
  GuaranteeSection,
  OnboardingSection,
  ProblemSection,
  ProcessSection,
  RealSituationsSection,
} from "@/components/ConversionSections";

export default function Home() {
  return (
    <main className="home-v2 home-polished w-full min-h-screen flex flex-col selection:bg-[#ff5a1f] selection:text-[#11100f]">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify({
            "@context": "https://schema.org",
            "@type": "Organization",
            name: "Alchify",
            legalName: "Pablo Acinas Suárez",
            url: "https://www.alchify.co",
          }),
        }}
      />
      <Navbar />
      <Hero />
      <DemoHub />
      <VoiceAudition />
      <ProblemSection />
      <RoiCalculator />
      <ProcessSection />
      <RealSituationsSection />
      <OnboardingSection />
      {SHOW_PUBLIC_COMMERCIAL_INFO && <PublicPlans />}
      {SHOW_PUBLIC_COMMERCIAL_INFO && <GuaranteeSection />}
      <FaqAccordion />
      <ContactForm />
      <FinalCta />
    </main>
  );
}
