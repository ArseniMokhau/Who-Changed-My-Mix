import { describe, expect, it, vi } from 'vitest';
import type { SignatureRequest } from '@/api/types';
import { connectWallet, signWithWallet, type WalletProvider } from './wallet';

const request: SignatureRequest = {
  domain: { name: 'AudioRegistry', version: '1', chainId: 31337, verifyingContract: '0xc0' },
  types: { Version: [{ name: 'fileHash', type: 'bytes32' }] },
  primaryType: 'Version',
  message: { fileHash: '0xf', parents: [], metadataHash: '0xm', author: '0xAnna' },
};

function fakeWallet(answers: Record<string, unknown>) {
  const calls: string[] = [];
  const wallet: WalletProvider = {
    request: vi.fn(({ method }: { method: string }) => {
      calls.push(method);
      const answer = answers[method];
      return answer instanceof Error || (typeof answer === 'object' && answer !== null && 'code' in answer)
        ? Promise.reject(answer)
        : Promise.resolve(answer);
    }),
  };
  return { wallet, calls };
}

describe('connectWallet', () => {
  it('returns the chosen account', async () => {
    expect(await connectWallet(fakeWallet({ eth_requestAccounts: ['0xAnna', '0xB'] }).wallet)).toBe('0xAnna');
  });

  it('explains a refusal and an empty wallet', async () => {
    await expect(connectWallet(fakeWallet({ eth_requestAccounts: { code: 4001 } }).wallet)).rejects.toThrow('declined');
    await expect(connectWallet(fakeWallet({ eth_requestAccounts: [] }).wallet)).rejects.toThrow('no account');
  });
});

describe('signWithWallet', () => {
  it('switches the chain and signs the full typed data as the author', async () => {
    const { wallet, calls } = fakeWallet({ wallet_switchEthereumChain: null, eth_signTypedData_v4: '0xsigned' });

    expect(await signWithWallet(wallet, request)).toBe('0xsigned');

    expect(calls).toEqual(['wallet_switchEthereumChain', 'eth_signTypedData_v4']);
    const [author, json] = vi.mocked(wallet.request).mock.calls[1][0].params as [string, string];
    expect(author).toBe('0xAnna');
    expect(Object.keys((JSON.parse(json) as SignatureRequest).types)).toEqual(['EIP712Domain', 'Version']);
  });

  it('adds the chain when the wallet does not know it', async () => {
    const { wallet, calls } = fakeWallet({
      wallet_switchEthereumChain: { code: 4902 },
      wallet_addEthereumChain: null,
      eth_signTypedData_v4: '0xsigned',
    });

    await signWithWallet(wallet, request);

    expect(calls).toContain('wallet_addEthereumChain');
  });

  it('explains a declined signature', async () => {
    const { wallet } = fakeWallet({ wallet_switchEthereumChain: null, eth_signTypedData_v4: { code: 4001 } });

    await expect(signWithWallet(wallet, request)).rejects.toThrow('Nothing was signed');
  });
});
