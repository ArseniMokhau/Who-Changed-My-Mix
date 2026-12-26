import type { SignatureRequest, Version } from '@/api/types';
import { getMetadataText } from '@/api/versions';
import { connectWallet, getWallet, signWithWallet } from './wallet';

export async function sha256Hex(data: ArrayBuffer | Uint8Array<ArrayBuffer>): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', data);
  return '0x' + Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

interface SignedMetadata {
  author?: { address?: string };
  file?: { sha256?: string };
  parents?: string[];
}

/**
 * Compares what the server wants signed with what this browser knows. Returns the first
 * difference. An author should never sign a hash only because a server sent it.
 */
export function signingProblem(input: {
  request: SignatureRequest;
  /** Null when the version is signed later and the file is no longer at hand. */
  localFileHash: string | null;
  metadataText: string;
  localMetadataHash: string;
  walletAddress: string;
}): string | null {
  const { message } = input.request;
  if (input.walletAddress.toLowerCase() !== message.author.toLowerCase()) {
    return `Choose the account ${message.author} in your wallet. The version names it as the author.`;
  }
  if (input.localFileHash !== null && input.localFileHash !== message.fileHash) {
    return 'The server wants a signature for a different file. Nothing was signed.';
  }
  if (input.localMetadataHash !== message.metadataHash) {
    return 'The metadata does not match its hash. Nothing was signed.';
  }
  const metadata = JSON.parse(input.metadataText) as SignedMetadata;
  const consistent =
    metadata.file?.sha256 === message.fileHash &&
    metadata.author?.address === message.author &&
    metadata.parents?.join() === message.parents.join();
  return consistent ? null : 'The metadata describes another version. Nothing was signed.';
}

/** Checks the request, then asks the wallet to sign it. */
export async function requestSignature(version: Version, file?: File): Promise<string> {
  const request = version.signatureRequest;
  if (!request) {
    throw new Error('The server cannot prepare the signature, because no contract is deployed.');
  }
  const wallet = getWallet();
  const walletAddress = await connectWallet(wallet);
  const metadataText = await getMetadataText(version.id);
  const problem = signingProblem({
    request,
    localFileHash: file ? await sha256Hex(await file.arrayBuffer()) : null,
    metadataText,
    localMetadataHash: await sha256Hex(new TextEncoder().encode(metadataText)),
    walletAddress,
  });
  if (problem) {
    throw new Error(problem);
  }
  return signWithWallet(wallet, request);
}
