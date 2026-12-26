import { getAddress, isAddress, verifyTypedData } from 'ethers';

/** What the author of a version signs. The names and types must match AudioRegistry.sol. */
export const VERSION_TYPES = {
  Version: [
    { name: 'fileHash', type: 'bytes32' },
    { name: 'parents', type: 'bytes32[]' },
    { name: 'metadataHash', type: 'bytes32' },
    { name: 'author', type: 'address' },
  ],
};

export interface VersionMessage {
  fileHash: string;
  /** File hashes of the versions this one was made from, in a fixed order. */
  parents: string[];
  metadataHash: string;
  author: string;
}

/** Everything a wallet needs for eth_signTypedData_v4, except the EIP712Domain type. */
export interface SignatureRequest {
  domain: {
    name: string;
    version: string;
    chainId: number;
    verifyingContract: string;
  };
  types: typeof VERSION_TYPES;
  primaryType: 'Version';
  message: VersionMessage;
}

export function signatureRequest(
  chainId: number,
  contractAddress: string,
  message: VersionMessage,
): SignatureRequest {
  return {
    domain: {
      name: 'AudioRegistry',
      version: '1',
      chainId,
      verifyingContract: contractAddress,
    },
    types: VERSION_TYPES,
    primaryType: 'Version',
    message,
  };
}

/** True when `signature` was made by the author named in the message. */
export function isSignedByAuthor(
  request: SignatureRequest,
  signature: string,
): boolean {
  try {
    return (
      verifyTypedData(
        request.domain,
        request.types,
        request.message,
        signature,
      ) === getAddress(request.message.author)
    );
  } catch {
    return false; // not a signature at all
  }
}

/** The address with its checksum, or null when it is not an address. */
export function normalizeAddress(value: string): string | null {
  return isAddress(value) ? getAddress(value) : null;
}
