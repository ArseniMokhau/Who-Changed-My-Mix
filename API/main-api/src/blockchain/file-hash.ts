import { createHash } from 'crypto';

/** SHA-256 of the raw file bytes, formatted as the contract's bytes32 ("0x" + 64 hex). */
export function sha256Hex(data: Buffer): string {
  return '0x' + createHash('sha256').update(data).digest('hex');
}
