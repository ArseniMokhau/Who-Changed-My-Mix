import { loadConnectionSettings } from './connections';

describe('loadConnectionSettings', () => {
  it('defaults to the local Docker services', () => {
    expect(loadConnectionSettings({})).toEqual({
      database: {
        host: 'localhost',
        port: 5432,
        username: 'admin',
        password: 'password',
        database: 'whocangedmymix',
      },
      redis: { host: 'localhost', port: 6379 },
    });
  });

  it('reads every setting from the environment', () => {
    expect(
      loadConnectionSettings({
        DB_HOST: 'postgres',
        DB_PORT: '5433',
        DB_USER: 'app',
        DB_PASSWORD: 'secret',
        DB_NAME: 'mix',
        REDIS_HOST: 'redis',
        REDIS_PORT: '6380',
      }),
    ).toEqual({
      database: {
        host: 'postgres',
        port: 5433,
        username: 'app',
        password: 'secret',
        database: 'mix',
      },
      redis: { host: 'redis', port: 6380 },
    });
  });

  it('rejects a port that is not a whole number from 1 to 65535', () => {
    for (const port of ['0', '70000', 'abc', '5432.5']) {
      expect(() => loadConnectionSettings({ DB_PORT: port })).toThrow(
        'DB_PORT',
      );
    }
  });
});
