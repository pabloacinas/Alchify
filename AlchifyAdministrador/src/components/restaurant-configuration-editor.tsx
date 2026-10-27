'use client';
import { ReservationAutomationControl } from './reservation-automation-control';
import { ReservationConfirmationControl } from './reservation-confirmation-control';

import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { configurationSchema, requestTimeoutSchema, CONFIGURATION_BODY_LIMIT, environmentLink, greetingVariantPath, GREETING_PERIODS, MESSAGE_FIELDS, renderTemplate, RESOURCE_TYPES, TEMPLATE_EXAMPLE,
  type ConfigurationEditorData, type RestaurantConfiguration, type RestaurantResource } from '@/lib/restaurant-configuration';
import { PERIOD_TYPE, RESOURCE_TYPE, WEEKDAY_NAMES } from '@/lib/constants';

type Errors = Record<string, string>;
type Upload = { file: Blob; generation: string; name: string };
const MESSAGE_LABELS = { initial_greeting: 'Saludo inicial', reservation_farewell: 'Despedida de reserva', phone_reservation_farewell: 'Despedida telefónica', sms_reservation_template: 'Confirmación por SMS', sms_cancellation_message: 'Cancelación por SMS', whatsapp_reservation_template: 'Confirmación por WhatsApp' };

function Field({ label, path, errors, children }: { label: string; path: string; errors: Errors; children: React.ReactNode }) {
  return <div className="field"><label htmlFor={`config-${path}`}>{label}</label>{children}{errors[path] ? <span className="field-error" id={`error-${path}`}>{errors[path]}</span> : null}</div>;
}

function FilePreview({ file, audio }: { file: Blob; audio: boolean }) {
  const anchor = useRef<HTMLAnchorElement>(null), player = useRef<HTMLAudioElement>(null);
  useEffect(() => {
    const url = URL.createObjectURL(file);
    if (anchor.current) anchor.current.href = url;
    if (player.current) player.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return audio ? <audio ref={player} controls preload="metadata" /> : <a ref={anchor} target="_blank" rel="noreferrer" className="button button-quiet button-small">Ver archivo seleccionado</a>;
}

function ResourceFiles({ resource, index, restaurantId, voice, originalPath, uploads, stage, disabled, onLoading }: {
  resource: RestaurantResource; index: number; restaurantId: string; voice: string; originalPath?: string;
  uploads: Record<string, Upload>; stage: (path: string, file: Blob, generation: string, name: string) => void; disabled: boolean;
  onLoading: (delta: number) => void;
}) {
  const [content, setContent] = useState<string | null>(null), [generation, setGeneration] = useState('0'), [loading, setLoading] = useState(false), [error, setError] = useState('');
  const base = `/api/admin/restaurants/${encodeURIComponent(restaurantId)}/configuration/assets/${resource.id}`;
  const existing = Boolean(resource.id && resource.object_path === originalPath);
  const textFile = /\.(txt|md)$/i.test(resource.object_path), audio = resource.resource_type === 'greeting_audio';
  const choose = async (file: File, path: string, period?: string) => {
    setError(''); setLoading(true); onLoading(1);
    try {
      if (file.size > CONFIGURATION_BODY_LIMIT) throw new Error('El archivo supera 4 MiB.');
      let expected = '0';
      if (existing) {
        const query = new URLSearchParams({ metadata: 'true' }); if (period) query.set('period', period);
        const response = await fetch(`${base}?${query}`, { cache: 'no-store' }); const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'No se pudo leer la versión del archivo.');
        expected = result.generation;
      }
      stage(path, file, expected, file.name);
      if (path === resource.object_path) setContent(null);
    } catch (err) { setError((err as Error).message); }
    finally { setLoading(false); onLoading(-1); }
  };
  const editText = async () => {
    setError(''); setLoading(true); onLoading(1);
    try {
      const staged = uploads[resource.object_path];
      if (staged) { setContent(await staged.file.text()); setGeneration(staged.generation); }
      else if (existing) {
        const response = await fetch(base, { cache: 'no-store' });
        if (!response.ok) { const result = await response.json(); throw new Error(result.error); }
        setContent(await response.text()); setGeneration(response.headers.get('X-Object-Generation') || '0');
      } else { setContent(''); setGeneration('0'); }
    } catch (err) { setError((err as Error).message); }
    finally { setLoading(false); onLoading(-1); }
  };
  const picker = (path: string, label: string, period?: string) => <div className="resource-file" key={path}>
    <div className="field"><label htmlFor={`file-${index}-${period || 'general'}`}>{label}</label>
      <input id={`file-${index}-${period || 'general'}`} type="file" accept={audio ? '.wav' : '.txt,.md,.pdf'} disabled={disabled || loading} onChange={(event) => { const file = event.target.files?.[0]; if (file) void choose(file, path, period); event.target.value = ''; }} />
      <small className="helper">{path}</small>
    </div>
    {uploads[path] ? <><span className="helper">Pendiente: {uploads[path].name}</span><FilePreview file={uploads[path].file} audio={audio} /></> : existing ? audio ? <audio controls preload="none" src={`${base}${period ? `?period=${period}` : ''}`} /> : <a className="button button-quiet button-small" href={base} target="_blank" rel="noreferrer">Abrir archivo actual</a> : null}
  </div>;
  return <div className="resource-files">
    {picker(resource.object_path, audio ? 'WAV general' : 'Subir o sustituir archivo')}
    {audio ? GREETING_PERIODS.map((period, i) => { const path = greetingVariantPath(resource.object_path, voice, period); return path ? picker(path, `${['Mañana', 'Tarde', 'Noche'][i]} · ${voice}`, period) : null; }) : null}
    {audio && !greetingVariantPath(resource.object_path, voice, GREETING_PERIODS[0]) ? <p className="helper">Para gestionar variantes, usa una ruta terminada en /greeting.wav.</p> : null}
    {textFile && !audio ? <button type="button" className="button button-quiet button-small" disabled={disabled || loading} onClick={() => void editText()}>{loading ? 'Cargando…' : 'Editar texto'}</button> : null}
    {content !== null ? <div className="field"><label htmlFor={`resource-content-${index}`}>Contenido {resource.object_path.endsWith('.md') ? 'Markdown' : 'de texto'}</label><textarea id={`resource-content-${index}`} rows={12} value={content} disabled={disabled} onChange={(event) => {
      setContent(event.target.value); stage(resource.object_path, new Blob([event.target.value], { type: 'text/plain;charset=utf-8' }), uploads[resource.object_path]?.generation ?? (existing ? generation : '0'), resource.object_path.split('/').pop() || 'documento');
    }} /></div> : null}
    {error ? <p className="field-error" role="alert">{error}</p> : null}
  </div>;
}

export function RestaurantConfigurationEditor({ restaurantId, initialData }: { restaurantId: string; initialData: ConfigurationEditorData }) {
  const [data, setData] = useState(initialData), [draft, setDraft] = useState(initialData.configuration), [uploads, setUploads] = useState<Record<string, Upload>>({});
  const [errors, setErrors] = useState<Errors>({}), [message, setMessage] = useState(initialData.pendingBatch ? 'Hay una configuración guardada con despliegue pendiente. Puedes consultar o reintentar.' : ''), [phase, setPhase] = useState<'idle' | 'saving' | 'deploying' | 'failed' | 'ready'>('idle'), [batch, setBatch] = useState<string | null>(initialData.pendingBatch || null);
  const [resourceKeys, setResourceKeys] = useState(initialData.configuration.resources.map((resource) => resource.id!));
  const [requestTimeout, setRequestTimeout] = useState(String(initialData.requestTimeoutSeconds ?? initialData.environment?.requestTimeoutSeconds ?? ''));
  const [loadingFiles, setLoadingFiles] = useState(0);
  const fileLoading = (delta: number) => setLoadingFiles((current) => current + delta);
  const api = `/api/admin/restaurants/${encodeURIComponent(restaurantId)}/configuration`;
  const dirty = JSON.stringify(draft) !== JSON.stringify(data.configuration) || Object.keys(uploads).length > 0
    || requestTimeout !== String(data.requestTimeoutSeconds ?? data.environment?.requestTimeoutSeconds ?? '');
  const busy = phase === 'saving' || phase === 'deploying' || loadingFiles > 0;
  const mounted = useRef(true);
  const environment = data.environment;

  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => { if (dirty || busy) { event.preventDefault(); } };
    const navigate = (event: MouseEvent) => {
      const link = (event.target as HTMLElement).closest('a');
      if ((dirty || busy) && link && link.target !== '_blank' && link.href && new URL(link.href).origin === location.origin && !window.confirm('Hay cambios sin guardar o un despliegue en curso. ¿Quieres salir de la configuración?')) event.preventDefault();
    };
    window.addEventListener('beforeunload', warn); document.addEventListener('click', navigate, true);
    return () => { window.removeEventListener('beforeunload', warn); document.removeEventListener('click', navigate, true); };
  }, [dirty, busy]);

  const updateInformation = <K extends keyof RestaurantConfiguration['information']>(field: K, value: RestaurantConfiguration['information'][K]) => setDraft((current) => ({ ...current, information: { ...current.information, [field]: value } }));
  const updateCollection = <K extends 'schedule' | 'exceptions' | 'locations' | 'resources'>(key: K, rows: RestaurantConfiguration[K]) => setDraft((current) => ({ ...current, [key]: rows }));
  const updateRow = <K extends 'schedule' | 'exceptions' | 'locations' | 'resources'>(key: K, index: number, values: Partial<RestaurantConfiguration[K][number]>) => updateCollection(key, draft[key].map((row, i) => i === index ? { ...row, ...values } : row) as RestaurantConfiguration[K]);
  const stage = (path: string, file: Blob, generation: string, name: string) => setUploads((current) => ({ ...current, [path]: { file, generation, name } }));
  const removeRow = (key: 'schedule' | 'exceptions' | 'locations' | 'resources', index: number) => {
    if (!window.confirm('¿Quitar este registro del borrador? Se aplicará al guardar.')) return;
    if (key === 'resources') {
      const row = draft.resources[index];
      setUploads((current) => Object.fromEntries(Object.entries(current).filter(([path]) => path !== row.object_path && !GREETING_PERIODS.some((period) => greetingVariantPath(row.object_path, environment?.voice || 'Umbriel', period) === path))));
      setResourceKeys((current) => current.filter((_, i) => i !== index));
    }
    updateCollection(key, draft[key].filter((_, i) => i !== index) as never);
  };

  const deploy = async (batchId: string) => {
    setPhase('deploying'); setMessage('Configuración guardada. Creando la nueva revisión…');
    try {
      const response = await fetch(`${api}/deployment`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ batchId }) });
      let result = await response.json();
      if (!response.ok) throw new Error(result.error);
      for (let attempts = 0; result.status === 'pending' && attempts < 120 && mounted.current; attempts++) {
        await new Promise((resolve) => setTimeout(resolve, 2500));
        if (!mounted.current) return;
        const statusResponse = await fetch(`${api}/deployment?batchId=${batchId}`, { cache: 'no-store' });
        result = await statusResponse.json();
        if (!statusResponse.ok) throw new Error(result.error);
      }
      if (!mounted.current) return;
      if (result.status !== 'ready') throw new Error(result.error || 'Cloud Run sigue procesando la revisión. Puedes consultar el despliegue de nuevo.');
      setPhase('ready'); setMessage(`Configuración aplicada. Revisión: ${result.revision}.`);
      const freshResponse = await fetch(api, { cache: 'no-store' });
      if (freshResponse.ok) { const fresh: ConfigurationEditorData = await freshResponse.json(); setData(fresh); setDraft(fresh.configuration); setRequestTimeout(String(fresh.requestTimeoutSeconds ?? fresh.environment?.requestTimeoutSeconds ?? '')); setResourceKeys(fresh.configuration.resources.map((r) => r.id!)); }
    } catch (err) {
      if (mounted.current) { setPhase('failed'); setMessage(`Configuración guardada; despliegue pendiente o fallido. ${(err as Error).message}`); }
    }
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault(); setErrors({});
    const validated = configurationSchema.safeParse(draft);
    if (!validated.success) { setErrors(Object.fromEntries(validated.error.issues.map((issue) => [issue.path.join('.'), issue.message]))); setMessage('Revisa los campos indicados antes de guardar.'); return; }
    if (!environment?.etag) { setMessage('No se pudo verificar Cloud Run. Recarga la configuración.'); return; }
    const timeout = requestTimeoutSchema.safeParse(Number(requestTimeout));
    if (!timeout.success) { setErrors({ requestTimeoutSeconds: timeout.error.issues[0].message }); setMessage('Revisa el límite de conexión antes de guardar.'); return; }
    if (!window.confirm(draft.information.active ? '¿Guardar todos los cambios y desplegar una nueva revisión de este restaurante?' : '¿Guardar el restaurante como inactivo? No se creará una revisión ni se detendrá el servicio existente.')) return;
    const attached = Object.entries(uploads).map(([path, upload], index) => ({ path, field: `file_${index}`, generation: upload.generation }));
    const payload = JSON.stringify({ configuration: validated.data, requestTimeoutSeconds: timeout.data, version: data.version, etag: environment.etag, uploads: attached });
    if (new Blob([payload]).size + Object.values(uploads).reduce((total, upload) => total + upload.file.size, 0) + (attached.length + 1) * 1000 > CONFIGURATION_BODY_LIMIT) { setMessage('Los archivos y la configuración juntos superan 4 MiB. Reduce los archivos o guarda en varios lotes.'); return; }
    const form = new FormData(); form.set('payload', payload);
    attached.forEach((attachment) => form.set(attachment.field, uploads[attachment.path].file, uploads[attachment.path].name));
    setPhase('saving'); setMessage('Validando y guardando la configuración…');
    try {
      const response = await fetch(api, { method: 'POST', body: form }); const result = await response.json();
      if (!response.ok) { setErrors(result.errors || {}); throw new Error(result.error); }
      setData({ configuration: result.configuration, version: result.version, environment: result.environment, requestTimeoutSeconds: result.requestTimeoutSeconds });
      setRequestTimeout(String(result.requestTimeoutSeconds ?? timeout.data));
      setDraft(result.configuration); setUploads({}); setBatch(result.batchId);
      setResourceKeys(result.configuration.resources.map((r: RestaurantResource) => r.id!));
      if (result.inactive) { setPhase('idle'); setMessage('Configuración guardada. Restaurante inactivo: no se desplegó ninguna revisión ni se detuvo el servicio existente.'); }
      else await deploy(result.batchId);
    } catch (err) { setPhase('idle'); setMessage((err as Error).message || 'No se pudo guardar.'); }
  };

  const reload = async () => {
    if (dirty && !window.confirm('¿Descartar el borrador y cargar la configuración actual?')) return;
    try {
      const response = await fetch(api, { cache: 'no-store' }); const result = await response.json();
      if (!response.ok) throw new Error(result.error);
      setData(result); setDraft(result.configuration); setRequestTimeout(String(result.requestTimeoutSeconds ?? result.environment?.requestTimeoutSeconds ?? '')); setUploads({}); setErrors({}); setPhase('idle'); setBatch(result.pendingBatch || null); setResourceKeys(result.configuration.resources.map((r: RestaurantResource) => r.id!)); setMessage(result.pendingBatch ? 'Configuración actualizada. Hay un despliegue pendiente.' : 'Configuración actualizada.');
    } catch (err) { setMessage((err as Error).message); }
  };
  const errorProps = (path: string) => ({ id: `config-${path}`, 'aria-invalid': Boolean(errors[path]), 'aria-describedby': errors[path] ? `error-${path}` : undefined });

  return <form onSubmit={(event) => void save(event)} className="restaurant-config-form">
    <div className="notice info">Los cambios se guardan juntos y se aplican con una nueva revisión. Algunos datos generales y documentos se refrescan antes de terminar el despliegue. <Link href={environmentLink(restaurantId)}>Variables de entorno</Link></div>
    {data.cloudError ? <div className="notice warning">No se pudo verificar Cloud Run: {data.cloudError}. La edición se conserva como borrador hasta poder verificar el servicio.</div> : null}
    <ReservationConfirmationControl restaurantId={restaurantId} />
    <ReservationAutomationControl restaurantId={restaurantId} />
    <fieldset disabled={busy}>
      <section className="section" style={{ marginTop: 0 }}>
        <div className="section-head"><div><h2>Información del restaurante</h2><p>Datos operativos almacenados en PostgreSQL.</p></div></div>
        <div className="form-grid">
          {([['name', 'Nombre del restaurante'], ['assistant_name', 'Nombre del asistente'], ['timezone', 'Zona horaria'], ['language', 'Idioma'], ['contact_email', 'Correo de contacto']] as const).map(([field, label]) => <Field key={field} label={label} path={`information.${field}`} errors={errors}><input {...errorProps(`information.${field}`)} value={draft.information[field]} onChange={(event) => updateInformation(field, event.target.value)} type={field === 'contact_email' ? 'email' : 'text'} required /></Field>)}
          <Field label="Duración de reserva (minutos)" path="information.reservation_duration_minutes" errors={errors}><input {...errorProps('information.reservation_duration_minutes')} type="number" min={1} max={1440} value={draft.information.reservation_duration_minutes} onChange={(event) => updateInformation('reservation_duration_minutes', Number(event.target.value))} /><span className="helper">Guardada en PostgreSQL; se aplica a las nuevas reservas.</span></Field>
          <Field label="Máximo de comensales" path="information.max_party_size" errors={errors}><input {...errorProps('information.max_party_size')} type="number" min={1} max={1000} value={draft.information.max_party_size} onChange={(event) => updateInformation('max_party_size', Number(event.target.value))} /></Field>
          <label className="check"><input type="checkbox" checked={draft.information.active} onChange={(event) => updateInformation('active', event.target.checked)} />Restaurante activo</label>
        </div>
        {!draft.information.active ? <p className="notice warning">Un restaurante inactivo no puede arrancar nuevas revisiones. Guardar este estado no detiene las instancias que ya estén funcionando.</p> : null}
        <div className="config-technical-links">
          <Link href={environmentLink(restaurantId, 'GEMINI_LIVE_VOICE')}>Voz: {environment?.voice || 'ver configuración'}</Link>
          <Link href={environmentLink(restaurantId, 'SALUDO_GRABACION')}>Modo de saludo: {environment ? environment.dynamicGreeting ? 'generado' : 'grabado' : 'ver configuración'}</Link>
          <Link href={environmentLink(restaurantId, 'TWILIO_TRANSFER_PHONE_NUMBER')}>Teléfono de transferencia</Link>
          <Link href={environmentLink(restaurantId, 'CALL_TRANSFER_ENABLED')}>Transferencia: {environment?.transferEnabled ? 'activada' : 'desactivada'}</Link>
          <Link href={environmentLink(restaurantId, 'RESTAURANT_ASSETS_BUCKET')}>Bucket de recursos</Link>
          <Link href={environmentLink(restaurantId, 'ASSISTANT_MAX_PARTY_SIZE')}>Límite de comensales del asistente</Link>
          <Link href={environmentLink(restaurantId, 'TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT')}>Plantilla de comprobante del chatbot</Link>
        </div>
        {environment?.mode === 'integrated' ? <p className="notice info">En modo integrado, el proveedor externo gestiona disponibilidad y reservas. Estos horarios y mesas locales no sustituyen su configuración.</p> : null}
      </section>

      <section className="section"><div className="section-head"><div><h2>Conexión de llamadas</h2><p>Límite de Cloud Run para cada solicitud, incluida la conexión de audio de una llamada.</p></div></div>
        <Field label="Límite de conexión de voz (segundos)" path="requestTimeoutSeconds" errors={errors}>
          <input {...errorProps('requestTimeoutSeconds')} type="number" min={1} max={3600} step={1} required value={requestTimeout} disabled={!environment} onChange={(event) => setRequestTimeout(event.target.value)} />
          <span className="helper">{environment ? `Actual en Cloud Run: ${environment.requestTimeoutSeconds} segundos. ` : 'No se pudo leer el valor de Cloud Run. '}300 segundos son 5 minutos; 3600 son 60 minutos, el máximo permitido y el valor recomendado para llamadas.</span>
          <span className="helper">Se aplica con Guardar y desplegar a las conexiones nuevas. Si el restaurante está inactivo, se conserva como pendiente hasta activarlo. No cambia la espera entre turnos.</span>
        </Field>
      </section>

      <section className="section"><div className="section-head"><div><h2>Saludos y plantillas</h2><p>El saludo inicial y la despedida telefónica se guardan, pero el flujo de voz actual no los utiliza. Los WAV se gestionan en Recursos.</p></div></div>
        <div className="form-grid">{MESSAGE_FIELDS.map((field) => {
          let preview = ''; try { preview = renderTemplate(draft.information[field], field === 'sms_cancellation_message' ? { nombre: 'Ana' } : TEMPLATE_EXAMPLE); } catch { preview = 'Revisa los placeholders antes de guardar.'; }
          return <Field key={field} label={MESSAGE_LABELS[field]} path={`information.${field}`} errors={errors}><textarea {...errorProps(`information.${field}`)} rows={4} value={draft.information[field]} onChange={(event) => updateInformation(field, event.target.value)} />{field.includes('template') || field === 'sms_cancellation_message' ? <><span className="helper">Variables: {field === 'sms_cancellation_message' ? '{nombre}' : Object.keys(TEMPLATE_EXAMPLE).map((name) => `{${name}}`).join(', ')}</span><pre className="config-template-preview" aria-label={`Vista previa de ${MESSAGE_LABELS[field]}`}>{preview}</pre></> : null}</Field>;
        })}</div>
      </section>

      <section className="section"><div className="section-head"><h2>Horarios</h2><button type="button" className="button button-quiet button-small" onClick={() => updateCollection('schedule', [...draft.schedule, { id: null, weekday: 0, period_type: 'kitchen', start_time: '13:00', end_time: '16:00' }])}>+ Añadir tramo</button></div>
        <p className="helper">Un fin anterior o igual al inicio indica que el tramo cruza medianoche.</p>
        {draft.schedule.map((row, index) => <div className="config-row" key={row.id || `new-${index}`}>
          <Field label="Día" path={`schedule.${index}.weekday`} errors={errors}><select {...errorProps(`schedule.${index}.weekday`)} value={row.weekday} onChange={(event) => updateRow('schedule', index, { weekday: Number(event.target.value) })}>{WEEKDAY_NAMES.map((day, i) => <option value={i} key={day}>{day}</option>)}</select></Field>
          <Field label="Tipo" path={`schedule.${index}.period_type`} errors={errors}><select {...errorProps(`schedule.${index}.period_type`)} value={row.period_type} onChange={(event) => updateRow('schedule', index, { period_type: event.target.value as 'opening' | 'kitchen' })}>{Object.entries(PERIOD_TYPE).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></Field>
          {(['start_time', 'end_time'] as const).map((field) => <Field key={field} label={field === 'start_time' ? 'Inicio' : 'Fin'} path={`schedule.${index}.${field}`} errors={errors}><input {...errorProps(`schedule.${index}.${field}`)} type="time" value={row[field]} onChange={(event) => updateRow('schedule', index, { [field]: event.target.value })} required /></Field>)}
          <button type="button" className="button button-quiet button-small" aria-label={`Quitar horario ${index + 1}`} onClick={() => removeRow('schedule', index)}>Quitar</button>
        </div>)}
        {!draft.schedule.length ? <p className="empty">No hay tramos configurados. Añade el primero.</p> : null}
      </section>

      <section className="section"><div className="section-head"><h2>Excepciones de horario</h2><button type="button" className="button button-quiet button-small" onClick={() => updateCollection('exceptions', [...draft.exceptions, { id: null, service_date: new Date().toLocaleDateString('sv-SE'), period_type: 'kitchen', closed: true, start_time: null, end_time: null }])}>+ Añadir excepción</button></div>
        {draft.exceptions.map((row, index) => <div className="config-row config-row-exception" key={row.id || `new-${index}`}>
          <Field label="Fecha" path={`exceptions.${index}.service_date`} errors={errors}><input {...errorProps(`exceptions.${index}.service_date`)} type="date" value={row.service_date} onChange={(event) => updateRow('exceptions', index, { service_date: event.target.value })} required /></Field>
          <Field label="Tipo" path={`exceptions.${index}.period_type`} errors={errors}><select {...errorProps(`exceptions.${index}.period_type`)} value={row.period_type} onChange={(event) => updateRow('exceptions', index, { period_type: event.target.value as 'opening' | 'kitchen' })}>{Object.entries(PERIOD_TYPE).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></Field>
          <label className="check"><input type="checkbox" checked={row.closed} onChange={(event) => updateRow('exceptions', index, { closed: event.target.checked, start_time: event.target.checked ? null : '13:00', end_time: event.target.checked ? null : '16:00' })} />Cerrado{errors[`exceptions.${index}.closed`] ? <span className="field-error">{errors[`exceptions.${index}.closed`]}</span> : null}</label>
          {(['start_time', 'end_time'] as const).map((field) => <Field key={field} label={field === 'start_time' ? 'Inicio' : 'Fin'} path={`exceptions.${index}.${field}`} errors={errors}><input {...errorProps(`exceptions.${index}.${field}`)} type="time" disabled={row.closed} value={row[field] || ''} onChange={(event) => updateRow('exceptions', index, { [field]: event.target.value || null })} required={!row.closed} /></Field>)}
          <button type="button" className="button button-quiet button-small" aria-label={`Quitar excepción ${index + 1}`} onClick={() => removeRow('exceptions', index)}>Quitar</button>
        </div>)}
        {!draft.exceptions.length ? <p className="empty">No hay excepciones configuradas.</p> : null}
      </section>

      <section className="section"><div className="section-head"><h2>Ubicaciones y mesas</h2><button type="button" className="button button-quiet button-small" onClick={() => updateCollection('locations', [...draft.locations, { id: `zona-${crypto.randomUUID().slice(0, 8)}`, nombre: 'Nueva ubicación', mesas: [] }])}>+ Añadir ubicación</button></div>
        <label className="check"><input type="checkbox" checked={draft.information.numeracion_por_zona} onChange={(event) => updateInformation('numeracion_por_zona', event.target.checked)} />Numeración independiente por zona</label>
        <p className="helper">Quitar una mesa y guardar la elimina del inventario y del plano, junto con sus asignaciones a reservas.</p>
        {draft.locations.map((location, index) => <div className="panel config-location" key={index}>
          <div className="form-grid"><Field label="Identificador de ubicación" path={`locations.${index}.id`} errors={errors}><input {...errorProps(`locations.${index}.id`)} value={location.id} disabled={data.configuration.locations.some((l) => l.id === location.id)} onChange={(event) => updateRow('locations', index, { id: event.target.value })} /></Field><Field label="Nombre de ubicación" path={`locations.${index}.nombre`} errors={errors}><input {...errorProps(`locations.${index}.nombre`)} value={location.nombre} onChange={(event) => updateRow('locations', index, { nombre: event.target.value })} required /></Field></div>
          {location.mesas.map((mesa, tableIndex) => {
            const modify = (values: Partial<typeof mesa>) => updateRow('locations', index, { mesas: location.mesas.map((m, i) => i === tableIndex ? { ...m, ...values } : m) });
            return <div className="config-row config-row-table" key={mesa.pk || `new-${tableIndex}`}><Field label="Número de mesa" path={`locations.${index}.mesas.${tableIndex}.id`} errors={errors}><input {...errorProps(`locations.${index}.mesas.${tableIndex}.id`)} type="number" min={1} value={mesa.id || ''} placeholder="Automático" onChange={(event) => modify({ id: event.target.value || null })} /></Field>
              <Field label="Capacidad" path={`locations.${index}.mesas.${tableIndex}.capacidad`} errors={errors}><input {...errorProps(`locations.${index}.mesas.${tableIndex}.capacidad`)} type="number" min={1} max={1000} value={mesa.capacidad} onChange={(event) => modify({ capacidad: Number(event.target.value) })} /></Field>
              <label className="check"><input type="checkbox" checked={mesa.activa} onChange={(event) => modify({ activa: event.target.checked })} />Activa</label>
              <div className="field"><label htmlFor={`mesa-location-${index}-${tableIndex}`}>Ubicación</label><select id={`mesa-location-${index}-${tableIndex}`} value={index} onChange={(event) => {
                const target = Number(event.target.value); updateCollection('locations', draft.locations.map((l, i) => i === index ? { ...l, mesas: l.mesas.filter((_, j) => j !== tableIndex) } : i === target ? { ...l, mesas: [...l.mesas, mesa] } : l));
              }}>{draft.locations.map((l, i) => <option key={i} value={i}>{l.nombre}</option>)}</select></div>
              <button type="button" className="button button-quiet button-small" onClick={() => { if (window.confirm('¿Quitar esta mesa? Al guardar se eliminarán la mesa y sus asignaciones a reservas.')) updateRow('locations', index, { mesas: location.mesas.filter((_, i) => i !== tableIndex) }); }}>Quitar mesa</button>
            </div>;
          })}
          <div className="actions"><button type="button" className="button button-quiet button-small" onClick={() => updateRow('locations', index, { mesas: [...location.mesas, { pk: null, id: null, capacidad: 4, activa: true }] })}>+ Añadir mesa</button><button type="button" className="button button-quiet button-small" onClick={() => removeRow('locations', index)}>Quitar ubicación</button></div>
        </div>)}
        {!draft.locations.length ? <p className="empty">No hay ubicaciones configuradas.</p> : null}
      </section>

      <section className="section"><div className="section-head"><div><h2>Recursos</h2><p>Prompt, instrucciones, documentos y saludo grabado. Los archivos y la configuración juntos admiten hasta 4 MiB por guardado.</p></div><button type="button" className="button button-quiet button-small" onClick={() => { setResourceKeys((current) => [...current, crypto.randomUUID()]); updateCollection('resources', [...draft.resources, { id: null, resource_type: 'context_document', object_path: `context/documento-${crypto.randomUUID().slice(0, 8)}.txt`, content_type: 'text/plain', required: false, enabled: true, sort_order: 100, sha256: null }]); }}>+ Añadir recurso</button></div>
        <p className="helper">Quitar un recurso elimina su registro al guardar; conserva el objeto del bucket para recuperación. El checksum se calcula automáticamente.</p>
        {draft.resources.map((resource, index) => <div className="panel config-resource" key={resourceKeys[index]}>
          <div className="form-grid">
            <Field label="Tipo" path={`resources.${index}.resource_type`} errors={errors}><select {...errorProps(`resources.${index}.resource_type`)} value={resource.resource_type} onChange={(event) => updateRow('resources', index, { resource_type: event.target.value as typeof resource.resource_type })}>{RESOURCE_TYPES.map((value) => <option value={value} key={value}>{RESOURCE_TYPE[value]}</option>)}</select></Field>
            <Field label="Ruta en el bucket" path={`resources.${index}.object_path`} errors={errors}><input {...errorProps(`resources.${index}.object_path`)} value={resource.object_path} onChange={(event) => {
              const nextPath = event.target.value;
              setUploads((current) => {
                const next = { ...current }; const selected = next[resource.object_path]; delete next[resource.object_path]; if (selected) next[nextPath] = { ...selected, generation: '0' };
                for (const period of GREETING_PERIODS) {
                  const oldVariant = greetingVariantPath(resource.object_path, environment?.voice || 'Umbriel', period), newVariant = greetingVariantPath(nextPath, environment?.voice || 'Umbriel', period);
                  if (oldVariant && next[oldVariant]) { const variant = next[oldVariant]; delete next[oldVariant]; if (newVariant) next[newVariant] = { ...variant, generation: '0' }; }
                }
                return next;
              });
              updateRow('resources', index, { object_path: nextPath });
            }} required /></Field>
            <Field label="Orden" path={`resources.${index}.sort_order`} errors={errors}><input {...errorProps(`resources.${index}.sort_order`)} type="number" min={0} max={9999} value={resource.sort_order} onChange={(event) => updateRow('resources', index, { sort_order: Number(event.target.value) })} /></Field>
            <div className="actions"><label className="check"><input type="checkbox" checked={resource.enabled} onChange={(event) => updateRow('resources', index, { enabled: event.target.checked })} />Habilitado</label><label className="check"><input type="checkbox" checked={resource.required} onChange={(event) => updateRow('resources', index, { required: event.target.checked })} />Obligatorio</label></div>
          </div>
          <ResourceFiles resource={resource} index={index} restaurantId={restaurantId} voice={environment?.voice || 'Umbriel'} originalPath={data.configuration.resources.find((r) => r.id === resource.id)?.object_path} uploads={uploads} stage={stage} disabled={busy} onLoading={fileLoading} />
          <div className="config-resource-footer"><span className="helper">SHA-256: {resource.sha256 || 'se calcula al guardar'}</span><button type="button" className="button button-quiet button-small" onClick={() => removeRow('resources', index)}>Quitar recurso</button></div>
        </div>)}
        {!draft.resources.length ? <p className="empty">No hay recursos configurados.</p> : null}
      </section>
    </fieldset>
    {Object.keys(errors).length ? <div className="notice danger" role="alert"><ul>{Object.entries(errors).map(([path, error]) => <li key={path}><a href={`#config-${path}`}>{path}: {error}</a></li>)}</ul></div> : null}
    <div className="config-save-bar">
      <div aria-live="polite">{message || (dirty ? 'Hay cambios pendientes.' : 'Configuración actual.')} {phase === 'ready' ? <span className="badge badge-success">Aplicado</span> : null}</div>
      <div className="actions"><button type="button" className="button button-quiet button-small" disabled={busy} onClick={() => void reload()}>Actualizar / deshacer</button>
        {batch && phase !== 'ready' && draft.information.active ? <button type="button" className="button button-quiet button-small" disabled={busy || dirty} onClick={() => void deploy(batch)}>Consultar / reintentar despliegue</button> : null}
        <button className="button button-primary" type="submit" disabled={busy || !dirty || !environment?.etag}>{phase === 'saving' ? 'Guardando…' : phase === 'deploying' ? 'Desplegando…' : draft.information.active ? 'Guardar y desplegar' : 'Guardar como inactivo'}</button>
      </div>
    </div>
  </form>;
}
