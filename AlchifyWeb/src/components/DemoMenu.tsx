"use client";

import { useState } from "react";
import { Camera, Check, FileText } from "lucide-react";

const exampleMenu =
  "Menú del día · El Alquimista\n\nPrimeros\nEnsalada de temporada\nCrema de calabaza\n\nSegundos\nMerluza al horno\nPollo con verduras\n\nPostres\nFlan casero\nFruta de temporada\n\nIncluye pan y bebida · 18 €";
export default function DemoMenu({
  savedMenu,
  onSave,
}: {
  savedMenu: string;
  onSave: (text: string) => void;
}) {
  const [text, setText] = useState(savedMenu);
  const [transcribed, setTranscribed] = useState(false);
  const [saved, setSaved] = useState(false);
  return (
    <div className="demo-menu-editor">
      <p className="demo-footnote">
        De una foto al menú que conoce el asistente. Revisa el texto antes de
        guardarlo.
      </p>
      <ol className="demo-menu-steps">
        <li>Foto</li>
        <li>Transcripción</li>
        <li>Revisión</li>
        <li>Guardar</li>
      </ol>
      <div className="demo-menu-example">
        <FileText size={23} />
        <div>
          <strong>Menú de ejemplo</strong>
          <span>Ensalada o crema · Merluza o pollo · Postre · 18 €</span>
        </div>
      </div>
      <button
        className="demo-action"
        onClick={() => {
          setText(exampleMenu);
          setTranscribed(true);
          setSaved(false);
        }}
      >
        <Camera size={16} /> Simular transcripción de una foto
      </button>
      {transcribed && !saved && (
        <p className="demo-callout">
          Texto de ejemplo transcrito. Puedes corregirlo; todavía no se ha
          guardado.
        </p>
      )}
      <label>
        Texto del menú
        <textarea
          rows={12}
          maxLength={5000}
          value={text}
          onChange={(event) => {
            setText(event.target.value);
            setSaved(false);
          }}
          placeholder="Transcribe el ejemplo o escribe un menú ficticio…"
        />
      </label>
      <button
        className="demo-action primary"
        disabled={!text.trim()}
        onClick={() => {
          onSave(text.trim());
          setSaved(true);
        }}
      >
        Guardar menú en la demo
      </button>
      {saved && (
        <p className="demo-success" role="status">
          <Check size={16} /> Menú guardado. El asistente usaría este texto al
          responder.
        </p>
      )}
      <p className="demo-footnote">
        Ejemplo guiado con una transcripción preparada. No se abre la cámara ni
        se envía información.
      </p>
    </div>
  );
}
