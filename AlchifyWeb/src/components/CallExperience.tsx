"use client";
import dynamic from "next/dynamic";
import { useState } from "react";
import CallDemo from "./CallDemo";
import DemoContact from "./DemoContact";
const VoiceAudition = dynamic(() => import("./VoiceAudition"));
export default function CallExperience() {
  const [voices, setVoices] = useState(false);
  return (
    <>
      <CallDemo />
      <DemoContact />
      <details
        className="voice-disclosure"
        onToggle={(e) => setVoices(e.currentTarget.open)}
      >
        <summary>También puedes escuchar los saludos de ejemplo</summary>
        {voices && <VoiceAudition />}
      </details>
    </>
  );
}
