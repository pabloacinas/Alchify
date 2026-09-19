import { Settings, Cpu, Phone, MessageSquare, FileText, Cloud } from 'lucide-react';

export const dynamic = 'force-dynamic';

const sections = [
  { icon: Settings, title: 'General', description: 'Nombre del sistema, configuración global' },
  { icon: Cpu, title: 'IA / Modelos', description: 'Modelos Gemini, proveedores, pricing' },
  { icon: Phone, title: 'Telefonía', description: 'Twilio, números, proveedores de voz' },
  { icon: MessageSquare, title: 'WhatsApp', description: 'Chatbot, plantillas, cuentas de negocio' },
  { icon: FileText, title: 'Recursos', description: 'Prompts, documentos, audios de saludo' },
  { icon: Cloud, title: 'Infraestructura', description: 'Cloud Run, Cloud Storage, variables de entorno' },
] as const;

export default async function ConfiguracionPage() {
  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Configuración</h1><p className="lede">Gestión del sistema</p></div></div>

      <div className="notice warning" style={{ marginBottom: 24 }}>
        <strong>Disponible en una próxima fase.</strong> La configuración de runtime (Cloud Run, Cloud Storage) no puede modificarse desde aquí todavía. Los datos visibles son de solo lectura desde PostgreSQL.
      </div>

      <div className="grid grid-3">
        {sections.map(({ icon: Icon, title, description }) => (
          <div className="panel" key={title}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
              <Icon size={20} />
              <h3>{title}</h3>
            </div>
            <p className="meta">{description}</p>
            <div className="badge badge-neutral" style={{ marginTop: 10 }}>Próximamente</div>
          </div>
        ))}
      </div>
    </div>
  );
}
