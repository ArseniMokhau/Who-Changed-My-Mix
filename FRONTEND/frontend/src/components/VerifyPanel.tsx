'use client';

import { useState, type FormEvent } from 'react';
import { useCreateVerification, useVerification } from '@/api/hooks';
import type { Verification } from '@/api/types';
import { aiView, matchView } from '@/lib/format';
import { useNow } from '@/lib/use-now';
import { Badge, buttonClass, Card, ErrorState, fileInputClass } from './ui';

function ResultRow({ heading, children }: { heading: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 sm:grid-cols-[8rem_1fr] sm:gap-3">
      <dt className="text-sm font-medium text-muted">{heading}</dt>
      <dd className="space-y-1 text-sm">{children}</dd>
    </div>
  );
}

function VerificationResult({ verification }: { verification: Verification }) {
  const now = useNow(5_000);
  const match = matchView(verification.blockchain.match);
  const ai = aiView(verification.ai, verification.createdAt, now);
  const song = verification.blockchain.matchedSong;

  return (
    <dl className="space-y-3 rounded-lg bg-surface-muted p-3">
      <ResultRow heading="File">
        <p className="break-all font-medium">{verification.fileName}</p>
      </ResultRow>
      <ResultRow heading="Blockchain">
        <Badge tone={match.tone}>{match.label}</Badge>
        <p className="text-muted">{match.detail}</p>
        {song && (
          <p>
            Matches “{song.title}”{song.artist ? ` by ${song.artist}` : ''}.
          </p>
        )}
      </ResultRow>
      <ResultRow heading="AI analysis">
        <Badge tone={ai.tone}>{ai.label}</Badge>
        <p className="break-words text-muted">{ai.detail}</p>
      </ResultRow>
    </dl>
  );
}

export function VerifyPanel() {
  const [file, setFile] = useState<File | null>(null);
  const [verificationId, setVerificationId] = useState<string | null>(null);
  const create = useCreateVerification();
  const result = useVerification(verificationId);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (file) {
      create.mutate(file, { onSuccess: (verification) => setVerificationId(verification.id) });
    }
  }

  return (
    <Card
      id="verify"
      title="Verify a file"
      description="Checks the blockchain for this exact file and asks the AI for signs of editing."
    >
      <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="min-w-0 flex-1">
          <label htmlFor="verify-file" className="mb-1 block text-sm font-medium">
            Audio file
          </label>
          <input
            id="verify-file"
            type="file"
            accept="audio/*"
            required
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            className={fileInputClass}
          />
        </div>
        <button type="submit" disabled={!file || create.isPending} className={buttonClass}>
          {create.isPending ? 'Uploading…' : 'Verify'}
        </button>
      </form>

      <div aria-live="polite" className="mt-4">
        {create.isError && <ErrorState error={create.error} />}
        {result.isError && <ErrorState error={result.error} onRetry={() => result.refetch()} />}
        {result.data && <VerificationResult verification={result.data} />}
        {!verificationId && !create.isError && (
          <p className="text-sm text-muted">The result appears here after you upload a file.</p>
        )}
      </div>
    </Card>
  );
}
