import { postForm } from './client';
import type { IntegrityCheck } from './types';

/** Asks which registered version a file is. Nothing is saved. */
export async function checkIntegrity(file: File): Promise<IntegrityCheck> {
  const form = new FormData();
  form.append('file', file);
  return (await postForm<IntegrityCheck>('/api/integrity-checks', form)).data;
}
