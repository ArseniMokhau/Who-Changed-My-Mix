import { getJson, postForm } from './client';
import type { Comparison } from './types';

/** `suspect` is the id of a version of the same track, or a file that is not registered. */
export async function createComparison(input: { originalId: string; suspect: string | File }): Promise<Comparison> {
  const form = new FormData();
  form.append('originalId', input.originalId);
  form.append(typeof input.suspect === 'string' ? 'suspectId' : 'file', input.suspect);
  return (await postForm<Comparison>('/api/comparisons', form)).data;
}

export function getComparison(id: string): Promise<Comparison> {
  return getJson<Comparison>(`/api/comparisons/${encodeURIComponent(id)}`);
}
