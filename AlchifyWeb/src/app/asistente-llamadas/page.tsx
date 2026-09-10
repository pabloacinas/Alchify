import type { Metadata } from "next";
import CallExperience from "@/components/CallExperience";
import ServicePage from "@/components/ServicePage";
export const metadata: Metadata = {
  title: "Asistente de llamadas con IA para restaurantes | Alchify",
  description:
    "Descubre cómo Alchi atiende llamadas, consulta disponibilidad y gestiona reservas. Explora ejemplos paso a paso.",
  alternates: { canonical: "https://www.alchify.co/asistente-llamadas" },
};
export default function Page() {
  return (
    <ServicePage
      eyebrow="02 / Asistente de llamadas"
      title="Suena el teléfono. Sigue el servicio."
      description="Alchi conversa con el cliente y gestiona su petición. Tu equipo puede centrarse en las personas que ya están en la sala."
      features={[
        {
          title: "Conoce tu restaurante.",
          body: "Responde sobre horarios, carta, alérgenos e información que hayas aportado como contexto. Las respuestas dependen de la documentación configurada.",
        },
        {
          title: "Una conversación, pasos claros.",
          body: "Recoge los datos, consulta disponibilidad y solicita confirmación antes de crear, modificar o cancelar una reserva. En Basic registra solicitudes pendientes de aceptación.",
        },
        {
          title: "La atención y la sala, conectadas.",
          body: "La gestión utiliza el mismo motor de reservas que la aplicación. El envío de resguardos por SMS o WhatsApp depende del canal y de la configuración del servicio.",
        },
      ]}
    >
      <CallExperience />
    </ServicePage>
  );
}
