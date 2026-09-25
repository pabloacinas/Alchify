'use client';

import { useState, useTransition } from 'react';
import { useRouter } from 'next/navigation';
import { createAdminDocumentAction, deleteAdminDocumentAction, updateAdminDocumentAction } from '@/server/document-actions';

type Props = { restaurantId: string; documentId?: number; filename?: string; initialContent?: string; initialVersion?: string; allowDelete?: boolean };

export function RestaurantDocumentEditor({ restaurantId, documentId, filename = '', initialContent = '', initialVersion = '', allowDelete = true }: Props) {
  const router = useRouter();
  const [name, setName] = useState(filename);
  const [content, setContent] = useState(initialContent);
  const [version, setVersion] = useState(initialVersion);
  const [message, setMessage] = useState('');
  const [pending, startTransition] = useTransition();
  const isNew = documentId == null;

  const save = () => {
    const form = new FormData();
    form.set('restaurantId', restaurantId);
    form.set('content', content);
    if (isNew) form.set('filename', name.trim().toLowerCase().replace(/\s+/g, '_').replace(/\.txt$/i, '') + '.txt');
    else { form.set('documentId', String(documentId)); form.set('version', version); }
    startTransition(async () => {
      const result = isNew ? await createAdminDocumentAction(form) : await updateAdminDocumentAction(form);
      if (result.error) { setMessage(result.error); return; }
      if (isNew && 'id' in result && result.id) router.replace(`/restaurantes/${restaurantId}/documentos/${result.id}`);
      else if ('version' in result && result.version) { setVersion(result.version); setMessage('Documento guardado.'); router.refresh(); }
    });
  };

  const remove = () => {
    if (isNew || !window.confirm(`¿Eliminar ${filename}?`)) return;
    const form = new FormData();
    form.set('restaurantId', restaurantId);
    form.set('documentId', String(documentId));
    form.set('version', version);
    startTransition(async () => {
      const result = await deleteAdminDocumentAction(form);
      if (result.error) setMessage(result.error);
      else router.replace(`/restaurantes/${restaurantId}?tab=documentos`);
    });
  };

  return <section className="panel" style={{ maxWidth: 900 }}>
    <div className="field">
      <label htmlFor="document-name">Nombre</label>
      <input id="document-name" value={name} onChange={(event) => setName(event.target.value)} disabled={!isNew || pending} placeholder="Información sobre grupos" />
      {isNew ? <span className="helper">Se guardará como archivo .txt en el contexto del restaurante.</span> : null}
    </div>
    <div className="field" style={{ marginTop: 18 }}>
      <label htmlFor="document-content">Contenido</label>
      <textarea id="document-content" value={content} onChange={(event) => setContent(event.target.value)} maxLength={100_000} disabled={pending} style={{ minHeight: 320, fontFamily: 'var(--mono)' }} />
    </div>
    {message ? <div className={`notice ${message === 'Documento guardado.' ? 'success' : 'warning'}`} role="status" style={{ marginTop: 16 }}>{message}</div> : null}
    <div className="form-footer">
      <button className="button button-primary" type="button" onClick={save} disabled={pending || !content.trim() || (isNew && !name.trim())}>{pending ? 'Guardando…' : 'Guardar'}</button>
      {!isNew && allowDelete ? <button className="button button-danger" type="button" onClick={remove} disabled={pending}>Eliminar documento</button> : null}
    </div>
  </section>;
}

export function RestaurantDocumentDeleteButton({ restaurantId, documentId, filename, version }: { restaurantId: string; documentId: number; filename: string; version: string }) {
  const router = useRouter();
  const [message, setMessage] = useState('');
  const [pending, startTransition] = useTransition();
  const remove = () => {
    if (!window.confirm(`¿Eliminar ${filename}?`)) return;
    const form = new FormData();
    form.set('restaurantId', restaurantId);
    form.set('documentId', String(documentId));
    form.set('version', version);
    startTransition(async () => {
      const result = await deleteAdminDocumentAction(form);
      if (result.error) setMessage(result.error);
      else router.replace(`/restaurantes/${restaurantId}?tab=documentos`);
    });
  };
  return <div style={{ marginTop: 16 }}>
    <button className="button button-danger" type="button" onClick={remove} disabled={pending}>{pending ? 'Eliminando…' : 'Eliminar documento'}</button>
    {message ? <div className="notice warning" role="status" style={{ marginTop: 12 }}>{message}</div> : null}
  </div>;
}
