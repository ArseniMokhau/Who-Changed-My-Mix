/** `original` is the uploaded file, `standard` the WAV copy for analysis, `metadata` the signed JSON. */
export type StoredKind = 'original' | 'standard' | 'metadata';

const FOLDERS: Record<StoredKind, string> = {
  original: 'originals',
  standard: 'standard',
  metadata: 'metadata',
};
const ENDINGS: Record<StoredKind, string> = {
  original: '',
  standard: '.wav',
  metadata: '.json',
};

/** Objects are named after their own SHA-256, so anybody can check them and nothing is stored twice. */
export function storageKey(kind: StoredKind, hash: string): string {
  return `${FOLDERS[kind]}/${hash.replace(/^0x/, '')}${ENDINGS[kind]}`;
}

export function storageUri(
  bucket: string,
  kind: StoredKind,
  hash: string,
): string {
  return `s3://${bucket}/${storageKey(kind, hash)}`;
}
