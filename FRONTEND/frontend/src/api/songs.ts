import { getJson, postForm } from './client';
import type { Song, SongList } from './types';

export function listSongs(limit = 50): Promise<SongList> {
  return getJson<SongList>(`/api/songs?limit=${limit}`);
}

export function getSong(id: string): Promise<Song> {
  return getJson<Song>(`/api/songs/${encodeURIComponent(id)}`);
}

/** `created` is false when the same file was registered before (HTTP 200 instead of 201). */
export async function registerSong(input: {
  file: File;
  title: string;
  artist: string;
}): Promise<{ song: Song; created: boolean }> {
  const form = new FormData();
  form.append('file', input.file);
  form.append('title', input.title);
  if (input.artist) {
    form.append('artist', input.artist);
  }
  const { data, status } = await postForm<Song>('/api/songs', form);
  return { song: data, created: status === 201 };
}
