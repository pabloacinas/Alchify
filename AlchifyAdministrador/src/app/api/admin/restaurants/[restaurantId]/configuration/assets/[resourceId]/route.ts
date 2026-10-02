import { authorizeConfigurationRequest, configurationError } from '@/server/configuration-http';
import { getConfigurationAsset } from '@/server/restaurant-configuration';
import { CONFIGURATION_BODY_LIMIT } from '@/lib/restaurant-configuration';

export const dynamic = 'force-dynamic';
export const maxDuration = 60;

export async function GET(request: Request, { params }: { params: Promise<{ restaurantId: string; resourceId: string }> }) {
  try {
    await authorizeConfigurationRequest(request);
    const { restaurantId, resourceId } = await params;
    const query = new URL(request.url).searchParams;
    const object = await getConfigurationAsset(restaurantId, resourceId, query.get('period'));
    if (object.bytes.length > CONFIGURATION_BODY_LIMIT) throw new Error('El archivo supera 4 MiB; gestiónalo directamente en Storage.');
    if (query.get('metadata') === 'true') return Response.json({ generation: object.generation, path: object.path }, { headers: { 'Cache-Control': 'private, no-store' } });
    if (object.generation === '0') return Response.json({ error: 'El archivo no existe.', generation: '0' }, { status: 404 });
    const type = object.path.endsWith('.pdf') ? 'application/pdf' : object.path.endsWith('.wav') ? 'audio/wav' : 'text/plain; charset=utf-8';
    return new Response(new Uint8Array(object.bytes), { headers: { 'Content-Type': type, 'X-Object-Generation': object.generation,
      'Content-Disposition': 'inline', 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "default-src 'none'; sandbox" } });
  } catch (error) { return configurationError(error); }
}
