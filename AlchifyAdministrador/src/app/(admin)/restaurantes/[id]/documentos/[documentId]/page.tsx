import Link from 'next/link';
import { notFound } from 'next/navigation';
import { RestaurantDocumentDeleteButton, RestaurantDocumentEditor } from '@/components/restaurant-document-editor';
import { getAdminDocument } from '@/server/documents';

export const dynamic = 'force-dynamic';

export default async function RestaurantDocumentPage({ params }: { params: Promise<{ id: string; documentId: string }> }) {
  const { id, documentId } = await params;
  const back = `/restaurantes/${id}?tab=documentos`;
  if (documentId === 'nuevo') return <div className="workspace">
    <div className="topbar"><div><h1>Nuevo documento</h1><p className="lede">Restaurante: {id}</p></div><Link className="button button-quiet" href={back}>← Documentos</Link></div>
    <RestaurantDocumentEditor restaurantId={id} />
  </div>;

  const parsed = Number(documentId);
  if (!Number.isSafeInteger(parsed) || parsed <= 0) notFound();
  let document;
  try { document = await getAdminDocument(id, parsed); }
  catch (error) {
    return <div className="workspace">
      <div className="topbar"><div><h1>Documento no disponible</h1></div><Link className="button button-quiet" href={back}>← Documentos</Link></div>
      <div className="notice warning">{error instanceof Error ? error.message : 'No se pudo abrir el documento.'}</div>
    </div>;
  }
  const filename = document.object_path.split('/').pop() ?? document.object_path;
  return <div className="workspace">
    <div className="topbar"><div><h1>{filename}</h1><p className="lede">{document.object_path}</p></div><Link className="button button-quiet" href={back}>← Documentos</Link></div>
    {document.editable ? <RestaurantDocumentEditor restaurantId={id} documentId={parsed} filename={filename} initialContent={document.bytes.toString('utf8')} initialVersion={document.version} allowDelete={document.deletable} />
      : <section className="panel"><p>Este documento es de solo lectura.</p><a className="button button-primary" href={`/api/admin/documents/${id}/${parsed}`} target="_blank" rel="noopener noreferrer">Abrir documento</a>{document.deletable ? <RestaurantDocumentDeleteButton restaurantId={id} documentId={parsed} filename={filename} version={document.version} /> : null}</section>}
  </div>;
}
