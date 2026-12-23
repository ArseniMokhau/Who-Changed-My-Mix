import { describe, expect, it } from 'vitest';
import type { SignatureRequest } from '@/api/types';
import { sha256Hex, signingProblem } from './signing';

const request = {
  message: { fileHash: '0xf', parents: ['0xp'], metadataHash: '0xm', author: '0xAnna' },
} as SignatureRequest;
const good = {
  request,
  localFileHash: '0xf',
  metadataText: JSON.stringify({ file: { sha256: '0xf' }, author: { address: '0xAnna' }, parents: ['0xp'] }),
  localMetadataHash: '0xm',
  walletAddress: '0xanna',
};

describe('signingProblem', () => {
  it('lets the author sign what this browser can confirm', () => {
    expect(signingProblem(good)).toBeNull();
    expect(signingProblem({ ...good, localFileHash: null })).toBeNull();
  });

  it.each([
    ['another account', { walletAddress: '0xPiotr' }, 'Choose the account'],
    ['another file', { localFileHash: '0xother' }, 'different file'],
    ['changed metadata', { localMetadataHash: '0xother' }, 'does not match its hash'],
    ['metadata of another version', { metadataText: '{"parents":[]}' }, 'describes another version'],
  ])('refuses %s', (_, change, text) => {
    expect(signingProblem({ ...good, ...change })).toContain(text);
  });
});

describe('sha256Hex', () => {
  it('formats the hash like the API', async () => {
    expect(await sha256Hex(new TextEncoder().encode('abc'))).toBe(
      '0xba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
    );
  });
});
