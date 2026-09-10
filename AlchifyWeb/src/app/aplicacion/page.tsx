import type { Metadata } from "next";
import AppDemo from "@/components/AppDemo";
import ServicePage from "@/components/ServicePage";
export const metadata: Metadata = {
  title: "Alchify App | Agenda, reservas y mesas",
  description:
    "Explora Alchify App con reservas de ejemplo: agenda con filtros, solicitudes y ocupación de mesas.",
  alternates: { canonical: "https://www.alchify.co/aplicacion" },
};
export default function Page() {
  return (
    <ServicePage
      eyebrow="01 / Alchify App"
      title="Tu sala, en una sola vista."
      description="Cada reserva tiene su sitio. Consulta la agenda, abre los detalles y comprueba la ocupación por zonas y horarios. Explora el producto con datos de ejemplo."
      features={[
        {
          title: "Una agenda que se lee de un vistazo.",
          body: "Filtra por fecha, servicio, estado y zona. Abre una reserva para consultar hora, comensales, teléfono, mesas y observaciones.",
        },
        {
          title: "Las mesas también cuentan la historia.",
          body: "Consulta la ocupación a una hora concreta. Con Complete puedes asignar una o varias mesas de forma automática o manual.",
        },
        {
          title: "Tú eliges cuánto automatizar.",
          body: "Basic ofrece una bandeja para aceptar o rechazar solicitudes sin bloquear mesas. Complete añade la gestión de reservas y mesas. La demo reúne ambas vistas para que puedas compararlas.",
        },
      ]}
    >
      <AppDemo />
    </ServicePage>
  );
}
