import 'server-only';

import { Connector, AuthTypes, IpAddressTypes } from '@google-cloud/cloud-sql-connector';
import { getVercelOidcToken } from '@vercel/oidc';
import { ExternalAccountClient } from 'google-auth-library';
import { Pool, type PoolClient, type QueryResultRow } from 'pg';

function required(name: string) {
  const value = process.env[name];
  if (!value) throw new Error(`Falta la variable de servidor ${name}`);
  return value;
}

async function makePool(): Promise<{ pool: Pool; connector?: Connector }> {
  if (process.env.DATABASE_URL) {
    return { pool: new Pool({ connectionString: process.env.DATABASE_URL, max: 2, statement_timeout: 10_000 }) };
  }

  // In Vercel Functions the OIDC token is minted on demand by @vercel/oidc;
  // it is not exposed as a normal environment variable. Local development
  // can still opt into the same path by setting VERCEL_OIDC_TOKEN.
  const connectorOptions = process.env.VERCEL === '1' || Boolean(process.env.VERCEL_OIDC_TOKEN)
    ? (() => {
        const projectNumber = required('GCP_PROJECT_NUMBER');
        const poolId = required('GCP_WORKLOAD_IDENTITY_POOL_ID');
        const providerId = required('GCP_WORKLOAD_IDENTITY_POOL_PROVIDER_ID');
        const serviceAccount = required('GCP_SERVICE_ACCOUNT_EMAIL');
        const audience = required('GCP_AUDIENCE');
        const authClient = ExternalAccountClient.fromJSON({
          type: 'external_account',
          audience: `//iam.googleapis.com/projects/${projectNumber}/locations/global/workloadIdentityPools/${poolId}/providers/${providerId}`,
          subject_token_type: 'urn:ietf:params:oauth:token-type:jwt',
          token_url: 'https://sts.googleapis.com/v1/token',
          service_account_impersonation_url: `https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/${serviceAccount}:generateAccessToken`,
          subject_token_supplier: {
            getSubjectToken: () => getVercelOidcToken({ audience }),
          },
        });
        if (!authClient) throw new Error('No se pudo crear el cliente OIDC de Vercel');
        return { auth: authClient as unknown as import('google-auth-library').AuthClient };
      })()
    : undefined;

  const connector = new Connector(connectorOptions as unknown as ConstructorParameters<typeof Connector>[0]);
  const clientOptions = await connector.getOptions({
    instanceConnectionName: required('INSTANCE_CONNECTION_NAME'),
    ipType: IpAddressTypes.PUBLIC,
    authType: AuthTypes.IAM,
  });
  const pool = new Pool({
    ...clientOptions,
    user: required('IAM_DB_USER'),
    database: required('DB_NAME'),
    max: 1,
    idleTimeoutMillis: 2_000,
    connectionTimeoutMillis: 8_000,
    statement_timeout: 10_000,
  });
  return { pool, connector };
}

export async function withDb<T>(work: (client: PoolClient) => Promise<T>): Promise<T> {
  const { pool, connector } = await makePool();
  const client = await pool.connect();
  try {
    return await work(client);
  } finally {
    client.release();
    await pool.end();
    connector?.close();
  }
}

export async function query<T extends QueryResultRow>(sql: string, values: unknown[] = []) {
  return withDb(async (client) => (await client.query<T>(sql, values)).rows);
}

export async function transaction<T>(work: (client: PoolClient) => Promise<T>): Promise<T> {
  return withDb(async (client) => {
    await client.query('BEGIN');
    try {
      const result = await work(client);
      await client.query('COMMIT');
      return result;
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    }
  });
}
