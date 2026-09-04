'use client';

import { useRouter } from 'next/navigation';
import { useState, useTransition } from 'react';
import { BILLING_COMPONENTS, billingComponent } from '@/lib/billing-options';
import type { Component, PlanDetail } from '@/lib/types';
import { savePlanAction } from '@/server/actions';

const componentDraft = (code: string, sort_order: number): Component => {
  const definition = billingComponent(code) ?? BILLING_COMPONENTS[0];
  return {
    code: definition.code, name: definition.defaultName, description: '', fixed_fee: 0,
    meter_code: definition.meters[0].code, included_units: 0, unit_label: definition.unitLabel,
    overage_unit_price: 0, is_addon: definition.isAddon, enabled: true, sort_order,
  };
};

type Draft = { id?: string; name: string; description: string; currency: string; active: boolean; components: Component[]; expectedVersion?: string };

export function PlanEditor({ initial, isNew = false }: { initial?: PlanDetail; isNew?: boolean }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [message, setMessage] = useState('');
  const [draft, setDraft] = useState<Draft>({
    id: initial?.id, name: initial?.name ?? '', description: initial?.description ?? '', currency: initial?.currency ?? 'EUR',
    active: initial?.active ?? true, components: initial?.components ?? [componentDraft('voice', 10)], expectedVersion: initial?.updated_at,
  });
  const update = (field: keyof Draft, value: unknown) => setDraft((current) => ({ ...current, [field]: value }));
  const updateComponent = (index: number, field: keyof Component, value: unknown) => setDraft((current) => ({ ...current, components: current.components.map((component, itemIndex) => itemIndex === index ? { ...component, [field]: value } : component) }));
  const replaceComponentCode = (index: number, code: string) => setDraft((current) => ({
    ...current,
    components: current.components.map((component, itemIndex) => itemIndex === index ? { ...componentDraft(code, component.sort_order), fixed_fee: component.fixed_fee, included_units: component.included_units, overage_unit_price: component.overage_unit_price, enabled: component.enabled } : component),
  }));
  const removeComponent = (index: number) => setDraft((current) => ({ ...current, components: current.components.filter((_, itemIndex) => itemIndex !== index) }));
  const missingComponent = BILLING_COMPONENTS.find((definition) => !draft.components.some((component) => component.code === definition.code));
  const addComponent = () => {
    if (!missingComponent) return;
    update('components', [...draft.components, componentDraft(missingComponent.code, draft.components.length * 10 + 10)]);
  };
  const submit = () => {
    setMessage('');
    if (!draft.name.trim()) { setMessage('El plan necesita un nombre.'); return; }
    if (draft.components.some((component) => !billingComponent(component.code) || !billingComponent(component.code)?.meters.some((meter) => meter.code === component.meter_code))) {
      setMessage('Selecciona un código y contador compatibles para cada componente.');
      return;
    }
    const total = draft.components.filter((component) => component.enabled).reduce((sum, component) => sum + Number(component.fixed_fee || 0), 0);
    const beforeTotal = initial?.components.filter((component) => component.enabled).reduce((sum, component) => sum + Number(component.fixed_fee || 0), 0) ?? 0;
    const before = isNew ? 'Antes: sin plan.' : `Antes: «${initial?.name}», ${initial?.components.length ?? 0} componentes, ${new Intl.NumberFormat('es-ES', { style: 'currency', currency: initial?.currency ?? draft.currency }).format(beforeTotal)} al mes.`;
    const summary = `${isNew ? 'Crear' : 'Guardar'} «${draft.name}» con ${draft.components.filter((component) => component.enabled).length} componentes y ${new Intl.NumberFormat('es-ES', { style: 'currency', currency: draft.currency }).format(total)} al mes.\n${before}\nDespués: «${draft.name}», ${draft.components.length} componentes, ${new Intl.NumberFormat('es-ES', { style: 'currency', currency: draft.currency }).format(total)} al mes.`;
    if (!window.confirm(`${summary}\n\nSe registrará la operación en auditoría. ¿Confirmas?`)) return;
    const formData = new FormData();
    formData.set('payload', JSON.stringify(draft));
    startTransition(async () => {
      const result = await savePlanAction(formData);
      if (result?.error) setMessage(result.error);
      else if (result?.id) router.push(`/planes/${result.id}`);
    });
  };

  return <div className="split">
    <div className="panel">
      <div className="section-head"><div><h2>{isNew ? 'Nuevo plan' : 'Configuración del plan'}</h2><p>Los cambios se aplican a todas las suscripciones que usen este plan.</p></div><span className={`badge ${draft.active ? 'green' : 'gray'}`}>{draft.active ? 'Activo' : 'Inactivo'}</span></div>
      <div className="form-grid">
        <div className="field full"><label htmlFor="plan-name">Nombre visible</label><input id="plan-name" value={draft.name} onChange={(event) => update('name', event.target.value)} maxLength={160} /></div>
        <div className="field full"><label htmlFor="plan-description">Descripción</label><textarea id="plan-description" value={draft.description} onChange={(event) => update('description', event.target.value)} maxLength={4000} /></div>
        <div className="field"><label htmlFor="plan-currency">Moneda</label><select id="plan-currency" value={draft.currency} onChange={(event) => update('currency', event.target.value)}><option value="EUR">EUR · Euro</option><option value="GBP">GBP · Libra</option><option value="USD">USD · Dólar</option></select></div>
        <label className="check" style={{ alignSelf: 'end' }}><input type="checkbox" checked={draft.active} onChange={(event) => update('active', event.target.checked)} /> Visible y disponible</label>
      </div>
      <div className="section" style={{ marginTop: 28 }}>
        <div className="section-head"><div><h2>Componentes</h2><p>El código y el contador determinan cómo se registra el consumo; no activan ni desactivan servicios.</p></div><button type="button" className="button button-quiet button-small" onClick={addComponent} disabled={!missingComponent}>Añadir componente</button></div>
        <div className="component-grid">
          <div className="component-row header"><span>Código</span><span>Nombre</span><span>Fijo / mes</span><span>Incluido</span><span>Exceso / ud.</span><span>Contador</span><span>Estado</span></div>
          {draft.components.map((component, index) => {
            const definition = billingComponent(component.code);
            const meters = definition?.meters ?? [];
            return <div className="component-row" key={`${component.code}-${index}`}>
              <select aria-label="Código de componente" value={component.code} onChange={(event) => replaceComponentCode(index, event.target.value)}>
                {!definition ? <option value={component.code}>Código heredado: {component.code}</option> : null}
                {BILLING_COMPONENTS.map((option) => <option key={option.code} value={option.code} disabled={draft.components.some((item, itemIndex) => itemIndex !== index && item.code === option.code)}>{option.label}</option>)}
              </select>
              <input aria-label="Nombre" value={component.name} onChange={(event) => updateComponent(index, 'name', event.target.value)} />
              <input aria-label="Cuota fija" type="number" min="0" step="0.01" value={component.fixed_fee} onChange={(event) => updateComponent(index, 'fixed_fee', Number(event.target.value))} />
              <input aria-label="Unidades incluidas" type="number" min="0" step="1" value={component.included_units} onChange={(event) => updateComponent(index, 'included_units', Number(event.target.value))} />
              <input aria-label="Precio de exceso" type="number" min="0" step="0.0001" value={component.overage_unit_price} onChange={(event) => updateComponent(index, 'overage_unit_price', Number(event.target.value))} />
              <select aria-label="Código del contador" value={component.meter_code} onChange={(event) => updateComponent(index, 'meter_code', event.target.value)}>
                {!meters.some((meter) => meter.code === component.meter_code) ? <option value={component.meter_code}>Contador heredado: {component.meter_code || 'sin contador'}</option> : null}
                {meters.map((meter) => <option key={meter.code} value={meter.code}>{meter.label}</option>)}
              </select>
              <label className="check"><input type="checkbox" checked={component.enabled} onChange={(event) => updateComponent(index, 'enabled', event.target.checked)} /> Activo</label>
              <button type="button" className="button button-quiet button-small" onClick={() => removeComponent(index)} aria-label={`Eliminar ${component.name}`}>Quitar</button>
            </div>;
          })}
        </div>
      </div>
      <div className="form-footer"><div>{message ? <span className="error-text" role="alert">{message}</span> : <span className="helper">Se guardará un resumen antes/después en auditoría.</span>}</div><div className="actions"><button className="button button-quiet" type="button" onClick={() => router.back()}>Cancelar</button><button className="button button-primary" type="button" disabled={pending} onClick={submit}>{pending ? 'Guardando…' : 'Guardar cambios'}</button></div></div>
    </div>
    <aside className="dark-panel sticky-summary"><h2 style={{ color: 'white', marginTop: 8 }}>{draft.name || 'Nombre del plan'}</h2><p className="muted" style={{ marginTop: 6 }}>Así se presentará el acuerdo al restaurante.</p><div style={{ marginTop: 28 }}><p className="meta" style={{ color: '#c7bcae' }}>Cuota fija mensual</p><strong style={{ display: 'block', color: 'white', fontSize: 33, marginTop: 6 }}>{new Intl.NumberFormat('es-ES', { style: 'currency', currency: draft.currency }).format(draft.components.filter((component) => component.enabled).reduce((sum, component) => sum + Number(component.fixed_fee || 0), 0))}</strong></div><div style={{ marginTop: 26 }}>{draft.components.filter((component) => component.enabled).map((component) => <div className="metric" key={component.code}><div><strong style={{ color: 'white', fontSize: 15 }}>{component.name || component.code}</strong><div className="meta" style={{ color: '#c7bcae' }}>{component.meter_code ? `${component.included_units} ${component.unit_label} incluidos` : 'Incluido'}</div></div><span className="badge" style={{ background: '#49372f', color: '#f0c7ad' }}>{component.is_addon ? 'ADD-ON' : 'BASE'}</span></div>)}</div></aside>
  </div>;
}
