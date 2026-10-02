import { Settings, Cpu, Phone, MessageSquare, FileText, Cloud } from 'lucide-react';
import { CloudRunEnvEditor } from '@/components/cloud-run-env-editor';
import { listCloudRunServices, type CloudRunServiceConfig } from '@/server/cloud-run';

export const dynamic = 'force-dynamic';
export const maxDuration = 60;

const sections = [
  { icon: Settings, title: 'General', description: 'Nombre del sistema, configuración global' },
  { icon: Cpu, title: 'IA / Modelos', description: 'Modelos Gemini, proveedores, pricing' },
  { icon: Phone, title: 'Telefonía', description: 'Twilio, números, proveedores de voz' },
  { icon: MessageSquare, title: 'WhatsApp', description: 'Chatbot, plantillas, cuentas de negocio' },
  { icon: FileText, title: 'Recursos', description: 'Prompts, documentos, audios de saludo' },
  { icon: Cloud, title: 'Infraestructura', description: 'Cloud Run, Cloud Storage, variables de entorno' },
] as const;

export default async function ConfiguracionPage({ searchParams }: { searchParams: Promise<{ restaurant?: string; variable?: string }> }) {
  const { restaurant, variable } = await searchParams;
  let services: CloudRunServiceConfig[] = [];
  let cloudError = '';
  try {
    services = await listCloudRunServices();
  } catch (error) {
    cloudError = error instanceof Error ? error.message : 'No se pudo leer Cloud Run.';
  }
  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Configuración</h1><p className="lede">Gestión del sistema</p></div></div>

      {cloudError ? <div className="notice warning" style={{ marginBottom: 24 }}><strong>Cloud Run no está disponible desde esta identidad.</strong> {cloudError}</div> : null}

      {!cloudError ? <CloudRunEnvEditor services={services} initialRestaurant={restaurant} initialVariable={variable} /> : null}

      <div className="grid grid-3" style={{ marginTop: 24 }}>
        {sections.map(({ icon: Icon, title, description }) => (
          <div className="panel" key={title}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
              <Icon size={20} />
              <h3>{title}</h3>
            </div>
            <p className="meta">{description}</p>
            <div className={`badge ${title === 'Infraestructura' ? 'badge-success' : 'badge-neutral'}`} style={{ marginTop: 10 }}>{title === 'Infraestructura' ? 'Cloud Run conectado' : 'Próximamente'}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
