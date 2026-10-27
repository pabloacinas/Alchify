import 'server-only';

import { getVercelOidcToken } from '@vercel/oidc';
import { ExternalAccountClient, GoogleAuth, type AuthClient } from 'google-auth-library';
import { requestTimeoutSchema } from '../lib/restaurant-configuration';

const CLOUD_PLATFORM_SCOPE = 'https://www.googleapis.com/auth/cloud-platform';

export type CloudRunEnvVar = { name: string; value: string };
export type CloudRunServiceConfig = {
  name: string;
  location: string;
  uri: string | null;
  latestReadyRevision: string | null;
  env: CloudRunEnvVar[];
  etag: string | null;
  requestTimeoutSeconds: number;
};

export type EconomicsJobSyncResult = {
  jobName: string;
  status: 'updated' | 'missing';
};

type RunService = {
  name?: string;
  uri?: string;
  latestReadyRevision?: string;
  latestCreatedRevision?: string;
  trafficStatuses?: Array<{ revision?: string; percent?: number }>;
  reconciling?: boolean;
  terminalCondition?: { state?: string; message?: string };
  etag?: string;
  template?: {
    timeout?: string;
    annotations?: Record<string, string>;
    containers?: Array<{
      name?: string;
      image?: string;
      env?: Array<{ name?: string; value?: string; valueSource?: unknown }>;
      [key: string]: unknown;
    }>;
  };
};

type RunJob = {
  name?: string;
  etag?: string;
  template?: {
    template?: {
      containers?: Array<{
        name?: string;
        image?: string;
        env?: Array<{ name?: string; value?: string; valueSource?: unknown }>;
        [key: string]: unknown;
      }>;
      [key: string]: unknown;
    };
    [key: string]: unknown;
  };
};

type RunOperation = {
  name?: string;
  done?: boolean;
  error?: { message?: string };
};

const ECONOMICS_JOB_BY_SERVICE: Record<string, string> = {
  'alchify-alchi-burger': 'alchify-economics-reconcile-alchiburger',
  'alchify-caprichos-oviedo': 'alchify-economics-reconcile-caprichos-oviedo',
  'alchify-caprichos-salinas': 'alchify-economics-reconcile-caprichos-salinas',
  'alchify-artesa-ferrol': 'alchify-economics-reconcile-artesa-ferrol',
};

function required(name: string) {
  const value = process.env[name];
  if (!value) throw new Error(`Falta la variable de servidor ${name}`);
  return value;
}

function projectId() { return process.env.GCP_PROJECT_ID || 'alchify'; }
function location() { return process.env.GCP_RUN_REGION || 'europe-southwest1'; }

async function authClient(): Promise<AuthClient> {
  if (process.env.VERCEL === '1' || process.env.VERCEL_OIDC_TOKEN) {
    const projectNumber = required('GCP_PROJECT_NUMBER');
    const poolId = required('GCP_WORKLOAD_IDENTITY_POOL_ID');
    const providerId = required('GCP_WORKLOAD_IDENTITY_POOL_PROVIDER_ID');
    const serviceAccount = required('GCP_SERVICE_ACCOUNT_EMAIL');
    const client = ExternalAccountClient.fromJSON({
      type: 'external_account',
      audience: `//iam.googleapis.com/projects/${projectNumber}/locations/global/workloadIdentityPools/${poolId}/providers/${providerId}`,
      subject_token_type: 'urn:ietf:params:oauth:token-type:jwt',
      token_url: 'https://sts.googleapis.com/v1/token',
      service_account_impersonation_url: `https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/${serviceAccount}:generateAccessToken`,
      subject_token_supplier: { getSubjectToken: getVercelOidcToken },
    });
    if (!client) throw new Error('No se pudo crear el cliente OIDC de Vercel para Google Cloud.');
    return client as unknown as AuthClient;
  }

  return await new GoogleAuth({ scopes: [CLOUD_PLATFORM_SCOPE] }).getClient();
}

export async function accessToken() {
  const token = await (await authClient()).getAccessToken();
  const value = typeof token === 'string' ? token : token?.token;
  if (!value) throw new Error('Google Cloud no devolvió un token de acceso.');
  return value;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: {
      Authorization: `Bearer ${await accessToken()}`,
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    cache: 'no-store',
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Cloud Run respondió ${response.status}: ${body.slice(0, 500)}`);
  }
  return await response.json() as T;
}

async function waitForOperation(operation: RunOperation): Promise<void> {
  if (!operation.name) throw new Error('Cloud Run no devolvió el identificador de la operación.');
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const status = attempt === 0 ? operation : await request<RunOperation>(`https://run.googleapis.com/v2/${operation.name}`);
    if (status.done) {
      if (status.error) throw new Error(`Cloud Run no aplicó la revisión: ${status.error.message ?? 'error desconocido'}`);
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
  throw new Error('Cloud Run sigue procesando la revisión. Actualiza desde Google Cloud antes de volver a guardar.');
}

function serviceId(fullName: string | undefined) {
  return fullName?.split('/').pop() || '';
}

function toConfig(service: RunService): CloudRunServiceConfig {
  const container = service.template?.containers?.[0];
  const env = (container?.env ?? [])
    .filter((item) => item.name)
    .map((item) => ({ name: String(item.name), value: String(item.value ?? '') }))
    .sort((a, b) => a.name.localeCompare(b.name));
  return {
    name: serviceId(service.name),
    location: location(),
    uri: service.uri ?? null,
    latestReadyRevision: service.latestReadyRevision ? serviceId(service.latestReadyRevision) : null,
    env,
    etag: service.etag ?? null,
    requestTimeoutSeconds: serviceRequestTimeout(service),
  };
}

function serviceRequestTimeout(service: RunService): number {
  const timeout = service.template?.timeout ?? '300s';
  const match = /^(\d+)(?:\.0{1,9})?s$/.exec(timeout);
  if (!match || !requestTimeoutSchema.safeParse(Number(match[1])).success) {
    throw new Error('Cloud Run devolvió un tiempo de espera no compatible. Revísalo en Google Cloud.');
  }
  return Number(match[1]);
}

export async function listCloudRunServices(): Promise<CloudRunServiceConfig[]> {
  const parent = `projects/${projectId()}/locations/${location()}`;
  const services: RunService[] = [];
  let token: string | undefined;
  do {
    const query = token ? `?pageToken=${encodeURIComponent(token)}` : '';
    const data: { services?: RunService[]; nextPageToken?: string } = await request(`https://run.googleapis.com/v2/${parent}/services${query}`);
    services.push(...data.services ?? []); token = data.nextPageToken;
  } while (token);
  return services.map(toConfig).sort((a, b) => a.name.localeCompare(b.name));
}

export async function getCloudRunService(serviceName: string): Promise<RunService> {
  return request<RunService>(`https://run.googleapis.com/v2/projects/${projectId()}/locations/${location()}/services/${encodeURIComponent(serviceName)}`);
}

export async function getCloudRunServiceConfig(serviceName: string): Promise<CloudRunServiceConfig> {
  return toConfig(await getCloudRunService(serviceName));
}

export async function resolveRestaurantCloudRun(restaurantId: string) {
  const services = await listCloudRunServices();
  const matches = services.filter((service) => service.env.some((item) => item.name === 'RESTAURANT_ID' && item.value === restaurantId));
  if (matches.length !== 1) throw new Error('No hay un único servicio Cloud Run con el RESTAURANT_ID de este restaurante.');
  return matches[0];
}

export async function startRestaurantRevision(serviceName: string, restaurantId: string, batchId: string, expectedEtag: string | null, requestTimeoutSeconds?: number) {
  if (requestTimeoutSeconds !== undefined) requestTimeoutSchema.parse(requestTimeoutSeconds);
  const service = await getCloudRunService(serviceName);
  if (!service.template?.containers?.[0]?.env?.some((item) => item.name === 'RESTAURANT_ID' && item.value === restaurantId)) throw new Error('El servicio no pertenece a este restaurante.');
  if (!expectedEtag || service.etag !== expectedEtag) throw new Error('Cloud Run cambió. Recarga la configuración antes de desplegar.');
  const annotations: Record<string, string> = { ...service.template.annotations, 'alchify.co/configuration-batch': batchId };
  delete annotations['alchify.co/onboarding'];
  const updateMask = 'template.annotations,traffic' + (requestTimeoutSeconds !== undefined ? ',template.timeout' : '');
  const operation = await request<RunOperation>(`https://run.googleapis.com/v2/${service.name}?updateMask=${updateMask}`, {
    method: 'PATCH',
    body: JSON.stringify({ name: service.name, etag: service.etag,
      template: { annotations, ...(requestTimeoutSeconds !== undefined ? { timeout: `${requestTimeoutSeconds}s` } : {}) },
      traffic: [{ type: 'TRAFFIC_TARGET_ALLOCATION_TYPE_LATEST', percent: 100 }],
    }),
  });
  if (!operation.name) throw new Error('Cloud Run no devolvió la operación. Consulta el servicio antes de reintentar.');
  return operation.name;
}

export async function restaurantRevisionStatus(serviceName: string, restaurantId: string, operationName: string | null, batchId: string, expectedRequestTimeoutSeconds?: number) {
  if (operationName) {
    const prefix = `projects/${projectId()}/locations/${location()}/operations/`;
    if (!operationName.startsWith(prefix) || !/^[a-zA-Z0-9_-]+$/.test(operationName.slice(prefix.length))) throw new Error('Operación no válida.');
    const operation = await request<RunOperation>(`https://run.googleapis.com/v2/${operationName}`);
    if (!operation.done) return { status: 'pending' as const };
    if (operation.error) return { status: 'failed' as const, error: operation.error.message || 'Cloud Run no aplicó la revisión.' };
  }
  const service = await getCloudRunService(serviceName);
  if (!service.template?.containers?.[0]?.env?.some((item) => item.name === 'RESTAURANT_ID' && item.value === restaurantId)) throw new Error('El servicio ya no pertenece a este restaurante.');
  if (service.template.annotations?.['alchify.co/configuration-batch'] !== batchId) return { status: 'failed' as const, error: 'Otra revisión reemplazó este despliegue. Recarga la configuración.' };
  if (service.terminalCondition?.state === 'CONDITION_FAILED') return { status: 'failed' as const, error: service.terminalCondition.message || 'La revisión no está lista.' };
  if (service.reconciling || !service.latestCreatedRevision || service.latestReadyRevision !== service.latestCreatedRevision) return { status: 'pending' as const };
  if (!service.trafficStatuses?.some((target) => serviceId(target.revision) === serviceId(service.latestReadyRevision) && target.percent === 100)) return { status: 'pending' as const };
  if (expectedRequestTimeoutSeconds !== undefined && serviceRequestTimeout(service) !== expectedRequestTimeoutSeconds) {
    return { status: 'failed' as const, error: 'La revisión no aplicó el límite de conexión solicitado. Recarga y revisa Cloud Run.' };
  }
  if (!service.uri?.startsWith('https://') || !new URL(service.uri).hostname.endsWith('.run.app')) throw new Error('La URL del servicio no es válida para comprobar su salud.');
  const health = await fetch(`${service.uri}/health/ready`, { cache: 'no-store', signal: AbortSignal.timeout(8000), redirect: 'error' });
  if (!health.ok) return { status: 'failed' as const, error: 'La revisión está lista, pero /health/ready no responde correctamente.' };
  return { status: 'ready' as const, revision: serviceId(service.latestReadyRevision) };
}

export async function replaceCloudRunEnvironment(serviceName: string, env: CloudRunEnvVar[], expectedEtag?: string | null) {
  const current = await getCloudRunService(serviceName);
  if (expectedEtag && current.etag && expectedEtag !== current.etag) {
    throw new Error('La configuración de Cloud Run cambió desde que abriste la página. Recarga antes de guardar.');
  }
  const containers = current.template?.containers;
  if (!containers?.length) throw new Error('El servicio no tiene ningún contenedor configurable.');

  const names = new Set<string>();
  const normalized = env.map(({ name, value }) => {
    const key = name.trim();
    if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(key)) throw new Error(`Nombre de variable no válido: ${name}`);
    if (names.has(key)) throw new Error(`Variable duplicada: ${key}`);
    names.add(key);
    return { name: key, value };
  });

  const nextContainers = containers.map((container, index) => index === 0 ? { ...container, env: normalized } : container);
  const query = new URLSearchParams({ updateMask: 'template.containers' });
  const operation = await request<RunOperation>(
    `https://run.googleapis.com/v2/projects/${projectId()}/locations/${location()}/services/${encodeURIComponent(serviceName)}?${query}`,
    {
      method: 'PATCH',
      body: JSON.stringify({
        name: current.name,
        etag: current.etag,
        template: { ...current.template, containers: nextContainers },
      }),
    },
  );
  await waitForOperation(operation);
  return { before: toConfig(current), after: await getCloudRunServiceConfig(serviceName) };
}

async function getCloudRunJobOptional(jobName: string): Promise<RunJob | null> {
  const url = `https://run.googleapis.com/v2/projects/${projectId()}/locations/${location()}/jobs/${encodeURIComponent(jobName)}`;
  const response = await fetch(url, {
    headers: {
      Authorization: `Bearer ${await accessToken()}`,
      'Content-Type': 'application/json',
    },
    cache: 'no-store',
  });
  if (response.status === 404) return null;
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Cloud Run respondió ${response.status}: ${body.slice(0, 500)}`);
  }
  return await response.json() as RunJob;
}

export async function syncEconomicsJobForService(
  serviceName: string,
  env: CloudRunEnvVar[],
): Promise<EconomicsJobSyncResult | null> {
  const jobName = ECONOMICS_JOB_BY_SERVICE[serviceName];
  if (!jobName) return null;

  const [service, job] = await Promise.all([
    getCloudRunService(serviceName),
    getCloudRunJobOptional(jobName),
  ]);
  if (!job) return { jobName, status: 'missing' };

  const serviceContainer = service.template?.containers?.[0];
  const jobContainers = job.template?.template?.containers;
  if (!serviceContainer?.image || !jobContainers?.length) {
    throw new Error('No se pudo obtener la imagen o el contenedor del Job económico.');
  }

  const normalizedEnv = env.map(({ name, value }) => ({ name: name.trim(), value }));
  const nextContainers = jobContainers.map((container, index) => index === 0 ? {
    ...container,
    image: serviceContainer.image,
    env: normalizedEnv,
  } : container);
  const operation = await request<RunOperation>(
    `https://run.googleapis.com/v2/projects/${projectId()}/locations/${location()}/jobs/${encodeURIComponent(jobName)}`,
    {
      method: 'PATCH',
      body: JSON.stringify({
        name: job.name,
        etag: job.etag,
        template: {
          ...job.template,
          template: {
            ...job.template?.template,
            containers: nextContainers,
          },
        },
      }),
    },
  );
  await waitForOperation(operation);
  return { jobName, status: 'updated' };
}
