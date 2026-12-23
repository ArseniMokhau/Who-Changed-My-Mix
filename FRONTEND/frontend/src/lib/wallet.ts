import type { SignatureRequest } from '@/api/types';

/** The interface every browser wallet offers as `window.ethereum` (EIP-1193). */
export interface WalletProvider {
  request(args: { method: string; params?: unknown[] }): Promise<unknown>;
}

declare global {
  interface Window {
    ethereum?: WalletProvider;
  }
}

const CHAIN_RPC_URL = process.env.NEXT_PUBLIC_CHAIN_RPC_URL ?? 'http://localhost:8545';

const REJECTED = 4001;
const UNKNOWN_CHAIN = 4902;

const DOMAIN_TYPE = [
  { name: 'name', type: 'string' },
  { name: 'version', type: 'string' },
  { name: 'chainId', type: 'uint256' },
  { name: 'verifyingContract', type: 'address' },
];

function codeOf(error: unknown): number | null {
  return typeof error === 'object' && error !== null && 'code' in error && typeof error.code === 'number'
    ? error.code
    : null;
}

/** Wallets throw plain objects; people need a sentence. */
function toError(error: unknown, fallback: string): Error {
  if (codeOf(error) === REJECTED) return new Error('You declined the request in your wallet. Nothing was signed.');
  if (typeof error === 'object' && error !== null && 'message' in error && typeof error.message === 'string') {
    return new Error(`${fallback} ${error.message}`);
  }
  return new Error(fallback);
}

export function getWallet(): WalletProvider {
  if (typeof window === 'undefined' || !window.ethereum) {
    throw new Error('No browser wallet found. Install one, for example MetaMask, and reload the page.');
  }
  return window.ethereum;
}

/** Asks for access and returns the address of the chosen account. */
export async function connectWallet(wallet: WalletProvider): Promise<string> {
  let accounts: unknown;
  try {
    accounts = await wallet.request({ method: 'eth_requestAccounts' });
  } catch (error) {
    throw toError(error, 'The wallet did not connect.');
  }
  const first: unknown = Array.isArray(accounts) ? accounts[0] : undefined;
  if (typeof first !== 'string') {
    throw new Error('The wallet has no account.');
  }
  return first;
}

/** Wallets refuse to sign for a chain they are not on, so switch first and add the chain if it is new. */
async function selectChain(wallet: WalletProvider, chainId: number): Promise<void> {
  const id = `0x${chainId.toString(16)}`;
  try {
    await wallet.request({ method: 'wallet_switchEthereumChain', params: [{ chainId: id }] });
  } catch (error) {
    if (codeOf(error) !== UNKNOWN_CHAIN) throw error;
    await wallet.request({
      method: 'wallet_addEthereumChain',
      params: [
        {
          chainId: id,
          chainName: `Who changed my mix (${chainId})`,
          rpcUrls: [CHAIN_RPC_URL],
          nativeCurrency: { name: 'Ether', symbol: 'ETH', decimals: 18 },
        },
      ],
    });
  }
}

/** Signing is free: the author needs no coins, because the server sends the transaction. */
export async function signWithWallet(wallet: WalletProvider, request: SignatureRequest): Promise<string> {
  try {
    await selectChain(wallet, request.domain.chainId);
    const typedData = { ...request, types: { EIP712Domain: DOMAIN_TYPE, ...request.types } };
    const signature = await wallet.request({
      method: 'eth_signTypedData_v4',
      params: [request.message.author, JSON.stringify(typedData)],
    });
    if (typeof signature === 'string') return signature;
  } catch (error) {
    throw toError(error, 'The wallet did not sign.');
  }
  throw new Error('The wallet did not return a signature.');
}
