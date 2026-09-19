'use client';

import { Copy } from 'lucide-react';

export function CopyDiagnosticoButton({ text }: { text: string }) {
  return (
    <button className="button button-quiet button-small" onClick={() => { navigator.clipboard.writeText(text); }}>
      <Copy size={14} /> Copiar diagnóstico
    </button>
  );
}

export function CopyLogButton({ text }: { text: string }) {
  if (!text) return null;
  return (
    <button className="button button-quiet button-small" onClick={() => { navigator.clipboard.writeText(text); }}>
      <Copy size={14} /> Copiar log
    </button>
  );
}

export function TabScrollButton({ targetId, label }: { targetId: string; label: string }) {
  return (
    <a
      href={`#${targetId}`}
      className="tab"
      onClick={(e) => { e.preventDefault(); document.getElementById(targetId)?.scrollIntoView({ behavior: 'smooth' }); }}
    >
      {label}
    </a>
  );
}