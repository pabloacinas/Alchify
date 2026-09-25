"use client";
import dynamic from "next/dynamic";
import { useState } from "react";
import CallDemo from "./CallDemo";
import DemoContact from "./DemoContact";

const VoiceAudition = dynamic(() => import("./VoiceAudition"));

export default function CallExperience() {
  const [voices, setVoices] = useState(true);

  return (
    <>
      <DemoContact />
      <CallDemo />
      <details
        className="voice-disclosure"
        open
        onToggle={(e) => setVoices(e.currentTarget.open)}
      >
        <summary>Prueba las voces disponibles para el asistente</summary>
        {voices && <VoiceAudition />}
      </details>
    </>
  );
}
