import { revalidatePath } from 'next/cache';
import { z } from 'zod';
import { authorizeConfigurationRequest, boundedRequest, configurationError } from '@/server/configuration-http';
import { getConfigurationEditorData, saveRestaurantConfiguration } from '@/server/restaurant-configuration';

export const dynamic = 'force-dynamic';
export const maxDuration = 60;
type Context = { params: Promise<{ restaurantId: string }> };

export async function GET(request: Request, { params }: Context) {
  try {
    await authorizeConfigurationRequest(request);
    return Response.json(await getConfigurationEditorData((await params).restaurantId), { headers: { 'Cache-Control': 'private, no-store' } });
  } catch (error) { return configurationError(error); }
}

export async function POST(request: Request, { params }: Context) {
  try {
    await authorizeConfigurationRequest(request, true);
    const form = await (await boundedRequest(request)).formData();
    const payload = JSON.parse(String(form.get('payload') || ''));
    const files = new Map<string, Buffer>();
    for (const [key, value] of form) {
      if (key === 'payload') continue;
      if (!(value instanceof File) || files.has(key)) throw new Error('Archivo no válido o duplicado.');
      files.set(key, Buffer.from(await value.arrayBuffer()));
    }
    const { restaurantId } = await params;
    const result = await saveRestaurantConfiguration(restaurantId, payload, files);
    revalidatePath(`/restaurantes/${restaurantId}`);
    revalidatePath('/restaurantes');
    return Response.json(result);
  } catch (error) {
    if (error instanceof z.ZodError) return Response.json({ error: 'Revisa los campos indicados.', errors: Object.fromEntries(error.issues.map((issue) => [issue.path.join('.'), issue.message])) }, { status: 400 });
    return configurationError(error);
  }
}
