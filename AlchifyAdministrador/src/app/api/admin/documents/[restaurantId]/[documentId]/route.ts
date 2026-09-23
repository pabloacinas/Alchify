import { NextResponse } from 'next/server';
import { getSession } from '@/server/auth';
import { getAdminDocument } from '@/server/documents';

export const dynamic = 'force-dynamic';

export async function GET(_request: Request, { params }: { params: Promise<{ restaurantId: string; documentId: string }> }) {
  if (!(await getSession())) return new NextResponse('No autorizado', { status: 401 });
  const { restaurantId, documentId } = await params;
  const id = Number(documentId);
  if (!Number.isSafeInteger(id) || id <= 0) return new NextResponse('Documento no válido', { status: 400 });
  try {
    const document = await getAdminDocument(restaurantId, id);
    const type = document.object_path.toLowerCase().endsWith('.pdf') ? 'application/pdf' : 'text/plain; charset=utf-8';
    return new NextResponse(new Uint8Array(document.bytes), {
      headers: { 'Content-Type': type, 'Content-Disposition': 'inline', 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff' },
    });
  } catch {
    return new NextResponse('Documento no disponible', { status: 404 });
  }
}
