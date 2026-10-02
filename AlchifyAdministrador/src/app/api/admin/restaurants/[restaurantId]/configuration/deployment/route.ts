import { authorizeConfigurationRequest, boundedRequest, configurationError } from '@/server/configuration-http';
import { deployRestaurantConfiguration, getRestaurantDeploymentStatus } from '@/server/restaurant-configuration';

export const dynamic = 'force-dynamic';
export const maxDuration = 60;
type Context = { params: Promise<{ restaurantId: string }> };

export async function POST(request: Request, { params }: Context) {
  try {
    await authorizeConfigurationRequest(request, true);
    const payload = await (await boundedRequest(request)).json();
    if (typeof payload.batchId !== 'string') throw new Error('Guardado no válido.');
    return Response.json(await deployRestaurantConfiguration((await params).restaurantId, payload.batchId));
  } catch (error) { return configurationError(error); }
}

export async function GET(request: Request, { params }: Context) {
  try {
    await authorizeConfigurationRequest(request);
    return Response.json(await getRestaurantDeploymentStatus((await params).restaurantId, new URL(request.url).searchParams.get('batchId') || ''), { headers: { 'Cache-Control': 'private, no-store' } });
  } catch (error) { return configurationError(error); }
}
