'use client';

import { Eye, EyeOff, Plus, RefreshCw, Save, Trash2 } from 'lucide-react';
import { useEffect, useMemo, useRef, useState, useTransition } from 'react';
import { refreshCloudRunEnvironmentAction, saveCloudRunEnvironmentAction } from '@/server/actions';
import type { CloudRunServiceConfig } from '@/server/cloud-run';
import { backendVariableNote, completeBackendEnvironment, GROUPS, optionalVariables, variableMetadata } from '@/lib/environment-catalog';

const SENSITIVE_NAME = /(SECRET|TOKEN|PASSWORD|API[_-]?KEY|AUTH|PRIVATE[_-]?KEY)/i;

type DraftVar = { name: string; value: string };

export function CloudRunEnvEditor({ services, initialRestaurant, initialVariable }: { services: CloudRunServiceConfig[]; initialRestaurant?: string; initialVariable?: string }) {
  const [liveServices, setLiveServices] = useState(services);
  const matches = initialRestaurant ? services.filter((service) => service.env.some((item) => item.name === 'RESTAURANT_ID' && item.value === initialRestaurant)) : [];
  const [serviceName, setServiceName] = useState(initialRestaurant ? matches.length === 1 ? matches[0].name : '' : services[0]?.name ?? '');
  const highlighted = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const group = highlighted.current?.closest('details'); if (group) group.open = true;
    highlighted.current?.scrollIntoView({ block: 'center' });
  }, [serviceName, initialVariable]);
  const selected = useMemo(() => liveServices.find((service) => service.name === serviceName), [liveServices, serviceName]);
  const [draftsByService, setDraftsByService] = useState<Record<string, DraftVar[]>>(() => Object.fromEntries(services.map((service) => [service.name, completeBackendEnvironment(service.env)])));
  const [revealed, setRevealed] = useState<Record<string, boolean>>({});
  const [message, setMessage] = useState('');
  const [search, setSearch] = useState('');
  const [optionalName, setOptionalName] = useState('');
  const [pending, startTransition] = useTransition();
  const rows = draftsByService[serviceName] ?? [];

  const setRows = (next: DraftVar[]) => setDraftsByService((current) => ({ ...current, [serviceName]: next }));
  const update = (index: number, field: keyof DraftVar, value: string) => setRows(rows.map((row, rowIndex) => rowIndex === index ? { ...row, [field]: value } : row));
  const remove = (index: number) => setRows(rows.filter((_, rowIndex) => rowIndex !== index));
  const add = () => setRows([...rows, { name: '', value: '' }]);
  const reset = () => { if (selected) setRows(completeBackendEnvironment(selected.env)); setMessage(''); };
  const refresh = (afterSave = false) => {
    if (!selected) return;
    if (!afterSave && JSON.stringify(rows) !== JSON.stringify(completeBackendEnvironment(selected.env)) && !window.confirm('Descartar los cambios sin guardar y cargar las variables actuales de Google Cloud?')) return;
    startTransition(async () => {
      const result = await refreshCloudRunEnvironmentAction(selected.name);
      if (!result.service) {
        setMessage(result.error ?? 'No se pudo actualizar desde Google Cloud.');
        return;
      }
      const fresh = result.service;
      setLiveServices((current) => current.map((service) => service.name === fresh.name ? fresh : service));
      setRows(completeBackendEnvironment(fresh.env));
      if (!afterSave) setMessage(`Variables actualizadas desde Google Cloud (${fresh.env.length}).`);
    });
  };

  const save = () => {
    if (!selected) return;
    if (!window.confirm(`Aplicar ${rows.length} variables a ${selected.name}? Cloud Run creará una nueva revisión.`)) return;
    const form = new FormData();
    form.set('service', selected.name);
    form.set('etag', selected.etag ?? '');
    form.set('env', JSON.stringify(rows));
    startTransition(async () => {
      const result = await saveCloudRunEnvironmentAction(form);
      setMessage(result?.error ?? (result?.ok
        ? `Configuración aplicada. Nueva revisión: ${result.latestReadyRevision ?? 'creándose'}.${result.warning ? ` ${result.warning}` : ''}`
        : 'No se pudo completar la operación.'));
      if (result?.ok) refresh(true);
    });
  };

  if (!services.length) return <div className="notice warning">No se encontraron servicios de Cloud Run accesibles con la identidad del administrador.</div>;

  return <section className="panel cloud-config-panel">
    <div className="section-head">
      <div>
        <h2>Variables de entorno de Cloud Run</h2>
        <p>Ajustes agrupados por ámbito. Las variables pendientes se declaran al guardar; las opciones avanzadas se añaden solo cuando se configuran.</p>
      </div>
      <div className="cloud-config-actions">
        <button type="button" className="button button-quiet button-small" onClick={() => refresh()} disabled={pending}><RefreshCw size={14} />Actualizar desde Google Cloud</button>
        <button type="button" className="button button-quiet button-small" onClick={reset} disabled={pending}>Deshacer cambios</button>
        <button type="button" className="button button-primary button-small" onClick={save} disabled={pending}><Save size={14} />{pending ? 'Aplicando…' : 'Guardar y desplegar'}</button>
      </div>
    </div>

    <div className="form-grid cloud-service-meta">
      <div className="field"><label htmlFor="cloud-service">Servicio</label><select id="cloud-service" value={serviceName} disabled={pending} onChange={(event) => { setServiceName(event.target.value); setMessage(''); }}>
        {!serviceName ? <option value="">Selecciona un servicio</option> : null}
        {liveServices.map((service) => <option key={service.name} value={service.name}>{service.name}</option>)}
      </select></div>
      <div className="detail-item"><label>Revisión lista</label><span>{selected?.latestReadyRevision ?? '—'}</span></div>
      <div className="detail-item"><label>Región</label><span>{selected?.location ?? '—'}</span></div>
    </div>

    {initialRestaurant && matches.length !== 1 ? <div className="notice warning">No se encontró un único servicio para RESTAURANT_ID={initialRestaurant}. Selecciona y verifica el servicio antes de modificar sus variables.</div> : null}
    {initialVariable && selected && !rows.some((row) => row.name === initialVariable) ? <div className="notice info">{initialVariable} no está declarada en este servicio.
      {/^[A-Za-z_][A-Za-z0-9_]*$/.test(initialVariable) ? <button type="button" className="button button-quiet button-small" disabled={pending} onClick={() => setRows([...rows, { name: initialVariable, value: '' }])}>Añadir {initialVariable}</button> : null}
    </div> : null}

    {message ? <div className={`notice ${message.startsWith('Configuración aplicada') ? 'success' : 'warning'}`} style={{ marginBottom: 16 }}>{message}</div> : null}

    {!rows.some((row) => row.name.trim() === 'TWILIO_WHATSAPP_FROM_NUMBER') && rows.some((row) =>
      (row.name.trim() === 'MESSAGE_CHANNEL' && row.value.trim().toLowerCase() === 'whatsapp') ||
      (row.name.trim() === 'WHATSAPP_CHATBOT_ENABLED' && row.value.trim().toLowerCase() === 'true')) ?
      <div className="notice warning" style={{ marginBottom: 16 }}>
        TWILIO_WHATSAPP_FROM_NUMBER no está configurada en Cloud Run. Es obligatoria si activas WhatsApp.
        <button type="button" className="button button-quiet button-small" style={{ marginLeft: 12 }} onClick={() => setRows([...rows, { name: 'TWILIO_WHATSAPP_FROM_NUMBER', value: '' }])}>Añadir remitente</button>
      </div> : null}

    <p className="meta">Transferencia: activa CALL_TRANSFER_ENABLED y configura el destino en TWILIO_TRANSFER_PHONE_NUMBER. TRANSFER_CALLER_ID es el número que verá quien reciba la llamada; debe ser un remitente autorizado por Twilio. Vacío usa el remitente configurado del servicio.</p>
    <p className="meta">PORT, K_SERVICE, K_REVISION y K_CONFIGURATION los proporciona Cloud Run automáticamente. Los límites generales de reservas se editan en la configuración del restaurante.</p>
    <div className="field" style={{ marginBottom: 16 }}><label htmlFor="env-search">Buscar variable</label><input id="env-search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Nombre, clave o descripción" /></div>
    <div className="field" style={{ marginBottom: 16 }}><label htmlFor="optional-variable">Opciones avanzadas</label><select id="optional-variable" value={optionalName} onChange={(event) => setOptionalName(event.target.value)}>
      <option value="">Selecciona una opción para configurar</option>
      {optionalVariables.filter((item) => !rows.some((row) => row.name === item.name)).map((item) => <option key={item.name} value={item.name}>{item.label}</option>)}
    </select><button type="button" className="button button-quiet button-small" disabled={!optionalName || pending} onClick={() => { setRows([...rows, { name: optionalName, value: '' }]); setOptionalName(''); }}>Añadir opción avanzada</button></div>
    <p className="meta">La duración y el máximo general se guardan en PostgreSQL. <a href={initialRestaurant || selected?.env.find((item) => item.name === 'RESTAURANT_ID')?.value ? `/restaurantes/${encodeURIComponent(initialRestaurant || selected?.env.find((item) => item.name === 'RESTAURANT_ID')?.value || '')}` : '/restaurantes'}>Editar configuración del restaurante</a>.</p>
    {GROUPS.map((group) => {
      const entries = rows.map((row, index) => ({ row, index })).filter(({ row }) => {
        const metadata = variableMetadata(row.name);
        const matchesGroup = (metadata?.group || 'Variables adicionales') === group;
        const haystack = `${row.name} ${metadata?.label || ''} ${backendVariableNote(row.name)}`.toLocaleLowerCase('es');
        return matchesGroup && (!search || haystack.includes(search.toLocaleLowerCase('es')));
      });
      if (!entries.length) return null;
      return <details className="env-group" key={group} open><summary>{group} <span className="meta">({entries.length})</span></summary><div className="env-table">
      <div className="env-row env-head"><span>Variable</span><span>Valor</span><span /></div>
      {entries.map(({ row, index }) => {
        const key = `${serviceName}:${row.name}:${index}`;
        const sensitive = SENSITIVE_NAME.test(row.name);
        const show = !sensitive || revealed[key];
        return <div className={`env-row ${row.name === initialVariable ? 'env-row-highlight' : ''}`} ref={row.name === initialVariable ? highlighted : undefined} key={key}>
          <div className="env-variable-info"><strong>{variableMetadata(row.name)?.label || row.name || 'Nueva variable'}</strong><input aria-label={`Nombre variable ${index + 1}`} value={row.name} onChange={(event) => update(index, 'name', event.target.value)} placeholder="VARIABLE" />
            {!selected?.env.some((item) => item.name === row.name) ? <small>Pendiente de declarar en Cloud Run</small> : null}
            {backendVariableNote(row.name) ? <small>{backendVariableNote(row.name)}</small> : null}
          </div>
          <div className="env-value-wrap">
            <input aria-label={`Valor de ${row.name || `variable ${index + 1}`}`} type={show ? 'text' : 'password'} value={row.value} onChange={(event) => update(index, 'value', event.target.value)} autoComplete="off" />
            {sensitive ? <button type="button" className="icon-button" aria-label={show ? 'Ocultar valor' : 'Mostrar valor'} onClick={() => setRevealed((current) => ({ ...current, [key]: !show }))}>{show ? <EyeOff size={15} /> : <Eye size={15} />}</button> : null}
          </div>
          <button type="button" className="icon-button danger" aria-label={`Eliminar ${row.name || 'variable'}`} onClick={() => remove(index)}><Trash2 size={15} /></button>
        </div>;
      })}
    </div></details>;
    })}
    <button type="button" className="button button-quiet button-small" style={{ marginTop: 12 }} onClick={add}><Plus size={14} />Añadir variable</button>
  </section>;
}
