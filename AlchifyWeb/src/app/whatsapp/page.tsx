import type { Metadata } from "next";
import ChatDemo from "@/components/ChatDemo";
import DemoContact from "@/components/DemoContact";
import ServicePage from "@/components/ServicePage";
export const metadata: Metadata = {
  title: "Chatbot de WhatsApp para reservas | Alchify",
  description:
    "Consulta disponibilidad y gestiona reservas por WhatsApp. Explora conversaciones de ejemplo del chatbot de Alchify.",
  alternates: { canonical: "https://www.alchify.co/whatsapp" },
};
export default function Page() {
  return (
    <ServicePage
      eyebrow="03 / Chatbot de WhatsApp"
      title="Reservar empieza con un hola."
      description="El cliente consulta, reserva o cambia sus planes desde WhatsApp. Alchi mantiene el contexto de la conversación y le guía hasta completar la gestión."
      features={[
        {
          title: "Primero, responde a la pregunta.",
          body: "Si el cliente pregunta si hay sitio, consulta la disponibilidad. No necesita dar su nombre para comprobar una fecha, una hora y una zona.",
        },
        {
          title: "Los cambios, con confirmación.",
          body: "Antes de crear, modificar o cancelar, presenta un resumen y espera la confirmación del cliente. Las reservas consultadas están vinculadas al teléfono del remitente.",
        },
        {
          title: "Un complemento para tus canales.",
          body: "El chatbot se contrata por separado y puede añadirse a cualquier plan. Es diferente de los mensajes automáticos de WhatsApp incluidos en una cantidad limitada en los planes.",
        },
      ]}
    >
      <ChatDemo />
      <DemoContact />
    </ServicePage>
  );
}
