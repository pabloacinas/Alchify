import React from "react";
import Navbar from "@/components/Navbar";
import Hero from "@/components/Hero";
import ProductOverview from "@/components/ProductOverview";
import RoiCalculator from "@/components/RoiCalculator";
import ServicesSection from "@/components/ServicesSection";
import DemoHub from "@/components/DemoHub";
import PlansSection from "@/components/PlansSection";
import ContactForm from "@/components/ContactForm";
import FinalCta from "@/components/FinalCta";

export default function Home() {
  return (
    <main className="w-full min-h-screen flex flex-col selection:bg-[#ff5a1f] selection:text-[#11100f]">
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
      <ProductOverview />
      <ServicesSection />
      <DemoHub />
      <RoiCalculator />
      <PlansSection />
      <ContactForm />
      <FinalCta />
    </main>
  );
}
