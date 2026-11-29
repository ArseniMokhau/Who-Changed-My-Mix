export interface ConnectionSettings {
  database: {
    host: string;
    port: number;
    username: string;
    password: string;
    database: string;
  };
  redis: { host: string; port: number };
}

type Env = Record<string, string | undefined>;

function port(env: Env, name: string, fallback: number): number {
  const raw = env[name];
  if (raw === undefined || raw === '') {
    return fallback;
  }
  const value = Number(raw);
  if (!Number.isInteger(value) || value < 1 || value > 65535) {
    throw new Error(
      `${name} must be a whole number from 1 to 65535, got "${raw}".`,
    );
  }
  return value;
}

/** Database and Redis settings. Defaults match API/docker-compose.yml when the API runs in a console. */
export function loadConnectionSettings(
  env: Env = process.env,
): ConnectionSettings {
  return {
    database: {
      host: env.DB_HOST || 'localhost',
      port: port(env, 'DB_PORT', 5432),
      username: env.DB_USER || 'admin',
      password: env.DB_PASSWORD || 'password',
      database: env.DB_NAME || 'whocangedmymix',
    },
    redis: {
      host: env.REDIS_HOST || 'localhost',
      port: port(env, 'REDIS_PORT', 6379),
    },
  };
}
