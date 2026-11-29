'use client';

import { useState, type FormEvent } from 'react';
import { useRegisterSong } from '@/api/hooks';
import { Icon } from './icons';
import { buttonClass, ErrorState, fileInputClass, inputClass } from './ui';

export function RegisterForm({ onRegistered }: { onRegistered: (id: string) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [artist, setArtist] = useState('');
  const [result, setResult] = useState<{ created: boolean; title: string } | null>(null);
  const register = useRegisterSong();

  function chooseFile(chosen: File | null) {
    setFile(chosen);
    if (chosen && !title) {
      setTitle(chosen.name.replace(/\.[^.]+$/, ''));
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!file || !title.trim()) return;
    register.mutate(
      { file, title: title.trim(), artist: artist.trim() },
      {
        onSuccess: ({ song, created }) => {
          setResult({ created, title: song.title });
          onRegistered(song.id);
        },
      },
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4 rounded-2xl border border-border bg-surface p-5 text-left sm:p-6">
      <div>
        <label htmlFor="register-file" className="mb-1.5 block text-sm font-semibold">
          Audio file
        </label>
        <input
          id="register-file"
          type="file"
          accept=".wav,.flac,.mp3,audio/wav,audio/x-wav,audio/flac,audio/mpeg"
          required
          onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
          className={fileInputClass}
        />
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="register-title" className="mb-1.5 block text-sm font-semibold">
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
          <label htmlFor="register-artist" className="mb-1.5 block text-sm font-semibold">
            Artist <span className="font-normal text-muted">(optional)</span>
          </label>
          <input
            id="register-artist"
            value={artist}
            onChange={(event) => setArtist(event.target.value)}
            className={inputClass}
          />
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" disabled={!file || !title.trim() || register.isPending} className={buttonClass}>
          {register.isPending ? 'Uploading…' : 'Register original'}
        </button>
        <p className="text-sm text-muted">Writing to the chain takes a few blocks.</p>
      </div>
      <div aria-live="polite">
        {register.isError && <ErrorState error={register.error} />}
        {result && !register.isError && (
          <p className="flex items-start gap-2 text-sm">
            <Icon name="check" className="h-5 w-5 text-original-fg" />
            <span>
              {result.created ? 'Saved' : 'Already registered'}: “{result.title}”. Follow its progress under{' '}
              <a href="#registry" className="font-semibold text-link underline underline-offset-2">
                Your latest registration
              </a>
              .
            </span>
          </p>
        )}
      </div>
    </form>
  );
}
