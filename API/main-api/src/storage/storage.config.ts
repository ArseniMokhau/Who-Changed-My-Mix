export const STORAGE_CONFIG = Symbol('STORAGE_CONFIG');

export interface StorageConfig {
  endpoint: string;
  region: string;
  bucket: string;
  accessKey: string;
  secretKey: string;
  timeoutMs: number;
}

type Env = Record<string, string | undefined>;

/** Off-chain storage. Defaults match API/docker-compose.yml when the API runs in a console. */
export function loadStorageConfig(env: Env = process.env): StorageConfig {
  const timeoutMs = Number(env.STORAGE_TIMEOUT_MS || 10_000);
  if (!Number.isInteger(timeoutMs) || timeoutMs < 100) {
    throw new Error(
      `STORAGE_TIMEOUT_MS must be an integer >= 100, got "${env.STORAGE_TIMEOUT_MS}".`,
    );
  }
  return {
    endpoint: env.STORAGE_ENDPOINT || 'http://127.0.0.1:8333',
    region: env.STORAGE_REGION || 'us-east-1',
    bucket: env.STORAGE_BUCKET || 'versions',
    accessKey: env.STORAGE_ACCESS_KEY || 'wcmm',
    secretKey: env.STORAGE_SECRET_KEY || 'wcmm-local-secret',
    timeoutMs,
  };
}
