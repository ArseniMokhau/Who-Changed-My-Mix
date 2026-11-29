'use client';

import { useState, type DragEvent } from 'react';
import { useCreateVerification } from '@/api/hooks';
import { Icon } from './icons';
import { ErrorState } from './ui';

const ACCEPT = '.wav,.flac,.mp3,audio/wav,audio/x-wav,audio/flac,audio/mpeg';

const isAudio = (file: File) => file.type.startsWith('audio/') || /\.(wav|flac|mp3)$/i.test(file.name);

/** A large drop target for verifying a file. Keyboard users reach the hidden input through the label. */
export function DropZone({ onVerified }: { onVerified: (id: string) => void }) {
  const [dragging, setDragging] = useState(false);
  const [rejected, setRejected] = useState<string | null>(null);
  const verify = useCreateVerification();

  function check(file: File | undefined) {
    if (!file) return;
    if (!isAudio(file)) {
      setRejected(`“${file.name}” is not a WAV, FLAC or MP3 file.`);
      return;
    }
    setRejected(null);
    verify.mutate(file, { onSuccess: (verification) => onVerified(verification.id) });
  }

  function drop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    check(event.dataTransfer.files[0]);
  }

  return (
    <div className="space-y-3">
      <label
        htmlFor="verify-file"
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
        className={`flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-focus ${
          dragging ? 'border-link bg-original-bg' : 'border-border-strong bg-surface hover:border-link'
        }`}
      >
        <input
          id="verify-file"
          type="file"
          accept={ACCEPT}
          className="sr-only"
          disabled={verify.isPending}
          onChange={(event) => {
            check(event.target.files?.[0]);
            event.target.value = '';
          }}
        />
        <span className="text-link">
          <Icon name={verify.isPending ? 'clock' : 'upload'} className="h-8 w-8" />
        </span>
        <span className="text-base font-semibold">
          {verify.isPending ? (
            'Uploading and hashing…'
          ) : (
            <>
              Drop an audio file here, or <span className="text-link underline underline-offset-2">choose one</span>
            </>
          )}
        </span>
        <span className="text-sm text-muted">WAV, FLAC or MP3 · the file is checked, not registered</span>
      </label>
      <div aria-live="polite">
        {rejected && <ErrorState error={new Error(rejected)} />}
        {verify.isError && <ErrorState error={verify.error} />}
      </div>
    </div>
  );
}
