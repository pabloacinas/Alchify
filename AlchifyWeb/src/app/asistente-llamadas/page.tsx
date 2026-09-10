import type { Metadata } from "next";
import CallExperience from "@/components/CallExperience";
import ServicePage from "@/components/ServicePage";

export const metadata: Metadata = {
  title: "Asistente de llamadas con IA para restaurantes | Alchify",
  description:
    "Asistente de llamadas con IA generativa, voz hiperrealista y gestión autónoma de reservas en Alchify.",
  alternates: { canonical: "https://www.alchify.co/asistente-llamadas" },
};

export default function Page() {
  return (
    <ServicePage
      eyebrow="01 / Asistente de llamadas"
      title="El teléfono deja de depender de que alguien esté libre."
      description="El asistente atiende con voz hiperrealista, entiende peticiones abiertas y actúa sobre el sistema de reservas durante la conversación. Puede resolver una gestión completa sin interrumpir al equipo de sala."
      features={[
        {
          title: "Conversación natural con IA generativa.",
          body: "No sigue un menú rígido ni obliga al cliente a hablar de una forma concreta. Entiende el contexto de la conversación, hace las preguntas necesarias y responde con una voz natural adaptada al restaurante.",
        },
        {
          title: "Autonomía para gestionar reservas.",
          body: "Consulta disponibilidad real, encuentra mesas o combinaciones válidas y puede crear, modificar o cancelar reservas siguiendo las reglas configuradas para el restaurante.",
        },
        {
          title: "También conoce la información del local.",
          body: "Puede responder sobre horarios, carta, alérgenos y otras preguntas habituales usando el contexto y la documentación que el restaurante haya configurado.",
        },
        {
          title: "Todo queda conectado con Alchify.",
          body: "Cada gestión utiliza el mismo motor de reservas que la aplicación y puede terminar con una confirmación por SMS o WhatsApp según la configuración del servicio.",
        },
      ]}
    >
      <CallExperience />
    </ServicePage>
  );
}
