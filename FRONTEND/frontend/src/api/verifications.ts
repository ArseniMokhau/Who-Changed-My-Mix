import { getJson, postForm } from './client';
import type { Verification, VerificationList } from './types';

export function listVerifications(limit = 10): Promise<VerificationList> {
  return getJson<VerificationList>(`/api/verifications?limit=${limit}`);
}

export function getVerification(id: string): Promise<Verification> {
  return getJson<Verification>(`/api/verifications/${encodeURIComponent(id)}`);
}

export async function createVerification(file: File): Promise<Verification> {
  const form = new FormData();
  form.append('file', file);
  return (await postForm<Verification>('/api/verifications', form)).data;
}
