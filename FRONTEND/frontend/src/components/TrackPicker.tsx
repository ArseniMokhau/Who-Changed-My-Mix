'use client';

import { useState, type FormEvent } from 'react';
import { useCreateTrack, useTracks } from '@/api/hooks';
import { buttonClass, ErrorState, inputClass, LoadingState } from './ui';

interface Props {
  trackId: string | null;
  onPick: (id: string) => void;
}

export function TrackSelect({ trackId, onPick }: Props) {
  const tracks = useTracks();

  if (tracks.isPending) return <LoadingState label="Loading the tracks" rows={1} />;
  if (tracks.isError) return <ErrorState error={tracks.error} onRetry={() => tracks.refetch()} />;
  return (
    <div>
      <label htmlFor="track" className="mb-1.5 block text-sm font-semibold">
        Choose a track
      </label>
      <select id="track" value={trackId ?? ''} onChange={(event) => onPick(event.target.value)} className={inputClass}>
        <option value="" disabled>
          {tracks.data.length === 0 ? 'No tracks yet' : 'Choose…'}
        </option>
        {tracks.data.map((track) => (
          <option key={track.id} value={track.id}>
            {track.artist ? `${track.title} · ${track.artist}` : track.title}
          </option>
        ))}
      </select>
    </div>
  );
}

export function TrackPicker({ trackId, onPick }: Props) {
  const create = useCreateTrack();
  const [title, setTitle] = useState('');
  const [artist, setArtist] = useState('');

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!title.trim()) return;
    create.mutate(
      { title: title.trim(), artist: artist.trim() },
      {
        onSuccess: (track) => {
          onPick(track.id);
          setTitle('');
          setArtist('');
        },
      },
    );
  }

  return (
    <section aria-labelledby="track-title" className="space-y-4 rounded-2xl border border-border bg-surface p-5 sm:p-6">
      <h2 id="track-title" className="text-lg font-semibold">
        Track
      </h2>
      <TrackSelect trackId={trackId} onPick={onPick} />
      <form onSubmit={submit} className="grid grid-cols-1 items-end gap-4 sm:grid-cols-[1fr_1fr_auto]">
        <div>
          <label htmlFor="new-title" className="mb-1.5 block text-sm font-semibold">
            New track
          </label>
          <input id="new-title" required value={title} onChange={(event) => setTitle(event.target.value)} className={inputClass} />
        </div>
        <div>
          <label htmlFor="new-artist" className="mb-1.5 block text-sm font-semibold">
            Artist <span className="font-normal text-muted">(optional)</span>
          </label>
          <input id="new-artist" value={artist} onChange={(event) => setArtist(event.target.value)} className={inputClass} />
        </div>
        <button type="submit" disabled={!title.trim() || create.isPending} className={buttonClass}>
          {create.isPending ? 'Creating…' : 'Create track'}
        </button>
      </form>
      {create.isError && <ErrorState error={create.error} />}
    </section>
  );
}
