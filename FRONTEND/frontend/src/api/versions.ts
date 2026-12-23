import { getJson, getText, postForm, sendJson } from './client';
import type { ArtifactType, ChangeType, Track, TrackHistory, Version } from './types';

export interface VersionInput {
  trackId: string;
  file: File;
  artifactType: ArtifactType;
  changeType: ChangeType;
  authorName: string;
  authorAddress: string;
  source: string;
  description: string;
  parentIds: string[];
}

const path = (id: string) => `/api/versions/${encodeURIComponent(id)}`;

export async function listTracks(limit = 200): Promise<Track[]> {
  return (await getJson<{ items: Track[] }>(`/api/tracks?limit=${limit}`)).items;
}

export function createTrack(input: { title: string; artist: string }): Promise<Track> {
  return sendJson<Track>('POST', '/api/tracks', input);
}

export function getTrackHistory(id: string): Promise<TrackHistory> {
  return getJson<TrackHistory>(`/api/tracks/${encodeURIComponent(id)}`);
}

export async function proposeVersion({ trackId, file, parentIds, ...fields }: VersionInput): Promise<Version> {
  const form = new FormData();
  form.append('file', file);
  for (const [name, value] of Object.entries(fields)) {
    form.append(name, value);
  }
  for (const id of parentIds) {
    form.append('parentIds', id);
  }
  return (await postForm<Version>(`/api/tracks/${encodeURIComponent(trackId)}/versions`, form)).data;
}

export function getMetadataText(id: string): Promise<string> {
  return getText(`${path(id)}/metadata`);
}

export function sendSignature(id: string, signature: string): Promise<Version> {
  return sendJson<Version>('PUT', `${path(id)}/signature`, { signature });
}
