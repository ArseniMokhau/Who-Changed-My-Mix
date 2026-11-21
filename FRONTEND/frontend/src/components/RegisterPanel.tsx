'use client';

import { useState, type FormEvent } from 'react';
import { useRegisterSong, useSong } from '@/api/hooks';
import type { Song, SongStatus } from '@/api/types';
import { shortHash, songStatusView } from '@/lib/format';
import { Badge, buttonClass, Card, ErrorState, fileInputClass, inputClass } from './ui';

const STEPS: SongStatus[] = ['PENDING', 'SUBMITTED', 'CONFIRMED'];

function SongProgress({ song, created }: { song: Song; created: boolean }) {
  const view = songStatusView(song.status);
  const reached = song.status === 'FAILED' ? -1 : STEPS.indexOf(song.status);

  return (
    <div className="space-y-3 rounded-lg bg-surface-muted p-3 text-sm">
      <p>
        {!created ? 'Already registered:' : song.status === 'CONFIRMED' ? 'Registered' : 'Registering'}{' '}
        <span className="font-medium">“{song.title}”</span>
        {song.artist ? ` by ${song.artist}` : ''}
      </p>
      <ol className="flex flex-wrap items-center gap-2" aria-label="Registration progress">
        {STEPS.map((step, index) => (
          <li key={step} className="flex items-center gap-2">
            <span
              aria-current={index === reached ? 'step' : undefined}
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                index <= reached ? 'bg-accent text-accent-foreground' : 'bg-surface text-muted'
              }`}
            >
              {songStatusView(step).label}
            </span>
            {index < STEPS.length - 1 && <span aria-hidden="true" className="text-muted">→</span>}
          </li>
        ))}
      </ol>
      <div className="space-y-1">
        <Badge tone={view.tone}>{view.label}</Badge>
        <p className="text-muted">{song.lastError ?? view.detail}</p>
        {song.status === 'CONFIRMED' && song.blockNumber !== null && (
          <p className="text-muted">
            Block #{song.blockNumber}
            {song.txHash && (
              <>
                {' '}
                · tx <span className="font-mono">{shortHash(song.txHash)}</span>
              </>
            )}
          </p>
        )}
      </div>
    </div>
  );
}

export function RegisterPanel() {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [artist, setArtist] = useState('');
  const [registered, setRegistered] = useState<{ id: string; created: boolean } | null>(null);
  const register = useRegisterSong();
  const song = useSong(registered?.id ?? null);

  function chooseFile(chosen: File | null) {
    setFile(chosen);
    if (chosen && !title) {
      setTitle(chosen.name.replace(/\.[^.]+$/, ''));
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (file && title.trim()) {
      register.mutate(
        { file, title: title.trim(), artist: artist.trim() },
        { onSuccess: ({ song: saved, created }) => setRegistered({ id: saved.id, created }) },
      );
    }
  }

  return (
    <Card
      id="register"
      title="Register an original"
      description="Stores the file's fingerprint on the blockchain. This takes a few blocks."
    >
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="register-file" className="mb-1 block text-sm font-medium">
            Audio file
          </label>
          <input
            id="register-file"
            type="file"
            accept="audio/*"
            required
            onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
            className={fileInputClass}
          />
        </div>
        <div>
          <label htmlFor="register-title" className="mb-1 block text-sm font-medium">
            Title
          </label>
          <input
            id="register-title"
            required
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            className={inputClass}
          />
        </div>
        <div>
          <label htmlFor="register-artist" className="mb-1 block text-sm font-medium">
            Artist <span className="font-normal text-muted">(optional)</span>
          </label>
          <input
            id="register-artist"
            value={artist}
            onChange={(event) => setArtist(event.target.value)}
            className={inputClass}
          />
        </div>
        <div className="sm:col-span-2">
          <button type="submit" disabled={!file || !title.trim() || register.isPending} className={buttonClass}>
            {register.isPending ? 'Uploading…' : 'Register'}
          </button>
        </div>
      </form>

      <div aria-live="polite" className="mt-4">
        {register.isError && <ErrorState error={register.error} />}
        {song.isError && <ErrorState error={song.error} onRetry={() => song.refetch()} />}
        {song.data && registered && <SongProgress song={song.data} created={registered.created} />}
      </div>
    </Card>
  );
}
