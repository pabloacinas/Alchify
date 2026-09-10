import { ArrowUpRight, MessageCircle, PhoneCall } from "lucide-react";
const raw = process.env.NEXT_PUBLIC_DEMO_PHONE || "984170593";
const digits = raw.replace(/\D/g, "");
const phone = digits.length === 9 ? `34${digits}` : digits;
export default function DemoContact() {
  return (
    <div className="demo-contact">
      <div>
        <strong>¿Prefieres probar el asistente real?</strong>
        <p>Contacta con el restaurante de demostración Alchi Burger.</p>
      </div>
      <a href={`tel:+${phone}`}>
        <PhoneCall size={17} /> Llamar <ArrowUpRight size={15} />
      </a>
      <a href={`https://wa.me/${phone}`} target="_blank" rel="noreferrer">
        <MessageCircle size={17} /> Abrir WhatsApp <ArrowUpRight size={15} />
      </a>
    </div>
  );
}
