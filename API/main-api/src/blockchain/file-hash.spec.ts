import { sha256Hex } from './file-hash';

describe('sha256Hex', () => {
  it('returns the SHA-256 of the bytes as 0x-prefixed bytes32 hex', () => {
    expect(sha256Hex(Buffer.from('abc'))).toBe(
      '0xba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
    );
  });

  it('gives different hashes for files that differ by one byte', () => {
    expect(sha256Hex(Buffer.from([1, 2, 3]))).not.toBe(
      sha256Hex(Buffer.from([1, 2, 4])),
    );
  });
});
