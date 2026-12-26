import { storageKey, storageUri } from './storage-address';
import { loadStorageConfig } from './storage.config';

const HASH = '0x' + 'ab'.repeat(32);

describe('storage addresses', () => {
  it('names every object after its hash, in a folder for its kind', () => {
    expect(storageKey('original', HASH)).toBe(`originals/${'ab'.repeat(32)}`);
    expect(storageKey('standard', HASH)).toBe(
      `standard/${'ab'.repeat(32)}.wav`,
    );
    expect(storageUri('versions', 'metadata', HASH)).toBe(
      `s3://versions/metadata/${'ab'.repeat(32)}.json`,
    );
  });
});

describe('loadStorageConfig', () => {
  it('uses local defaults and refuses a broken timeout', () => {
    expect(loadStorageConfig({}).endpoint).toBe('http://127.0.0.1:8333');
    expect(() => loadStorageConfig({ STORAGE_TIMEOUT_MS: 'soon' })).toThrow(
      'STORAGE_TIMEOUT_MS',
    );
  });
});
