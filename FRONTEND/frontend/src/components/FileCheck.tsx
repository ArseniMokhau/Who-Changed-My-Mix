'use client';

import { useState } from 'react';
import { useCheckIntegrity, useCreateVerification, useTrackHistory } from '@/api/hooks';
import type { IntegrityCheck, IntegrityMatch } from '@/api/types';
import { integrityChecks, integrityHeadline } from '@/lib/integrity';
import { ARTIFACT_NAME, CHANGE_NAME } from '@/lib/versions';
import { CompareForm } from './CompareForm';
import { Header } from './Header';
import { Icon } from './icons';
import { ResultCard } from './ResultCard';
import { TrackSelect } from './TrackPicker';
import { Badge, buttonClass, EmptyState, ErrorState, fileInputClass, LoadingState, TONE_SOFT } from './ui';

function Match({ match }: { match: IntegrityMatch }) {
  const { version, history } = match;
  return (
    <div className="space-y-4 rounded-2xl border border-border bg-surface p-5 text-sm sm:p-6">
      <div>
        <p className="break-words text-base font-semibold">
          {ARTIFACT_NAME[version.artifactType]}: {version.fileName}
        </p>
        <p className="break-words text-muted">
          {version.author.name} · {CHANGE_NAME[version.changeType]} · step {history.generation} of the history
        </p>
        <p className="break-all text-muted">Signed by {version.author.address}</p>
        <p className="text-muted">{history.isLatest ? 'Nothing newer was made from it.' : 'A newer version was made from it.'}</p>
      </div>
      <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {integrityChecks(match).map((check) => (
          <li key={check.name} className="flex flex-wrap items-center justify-between gap-2">
            <span>{check.name}</span>
            <Badge tone={check.tone} icon={check.icon}>
              {check.text}
            </Badge>
          </li>
        ))}
      </ul>
    </div>
  );
}

function CompareWithTrack({ file }: { file: File }) {
  const [trackId, setTrackId] = useState<string | null>(null);
  const track = useTrackHistory(trackId);
  return (
    <div className="min-w-0 space-y-4">
      <h3 className="font-semibold">Do you know which track it comes from?</h3>
      <p className="text-sm text-muted">Then compare it with a registered version, to see what was changed.</p>
      <TrackSelect trackId={trackId} onPick={setTrackId} />
      {trackId && track.isPending && <LoadingState label="Loading the track" rows={1} />}
      {track.isError && <ErrorState error={track.error} onRetry={() => track.refetch()} />}
      {track.data?.versions.length === 0 && <EmptyState>This track has no versions yet.</EmptyState>}
      {track.data && track.data.versions.length > 0 && (
        <CompareForm key={track.data.id} track={track.data} file={file} />
      )}
    </div>
  );
}

function Detector({ file }: { file: File }) {
  const verify = useCreateVerification();
  return (
    <div className="min-w-0 space-y-4">
      <h3 className="font-semibold">No earlier version to compare with?</h3>
      <p className="text-sm text-muted">Then the detector can listen to this file alone, for changes in speed or pitch. The answer also appears under Recent checks.</p>
      <button type="button" disabled={verify.isPending || verify.isSuccess} onClick={() => verify.mutate(file)} className={buttonClass}>
        {verify.isPending ? 'Uploading…' : 'Ask the detector'}
      </button>
      {verify.isError && <ErrorState error={verify.error} />}
      {verify.data && <ResultCard verificationId={verify.data.id} />}
    </div>
  );
}

function Result({ check, file }: { check: IntegrityCheck; file: File }) {
  const top = integrityHeadline(check);
  return (
    <section aria-labelledby="check-result" className="space-y-6">
      <div className="flex items-start gap-4">
        <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-xl ${TONE_SOFT[top.tone]}`}>
          <Icon name={top.icon} className="h-6 w-6" />
        </span>
        <h2 id="check-result" className="min-w-0 break-words text-xl font-bold leading-snug sm:text-2xl">
          {top.text}
        </h2>
      </div>
      {check.matches.map((match) => (
        <Match key={match.version.id} match={match} />
      ))}
      {check.match === 'NONE' && (
        <div className="space-y-8">
          <CompareWithTrack file={file} />
          <Detector file={file} />
        </div>
      )}
    </section>
  );
}

/** Is this file a registered version, and is everything about it still intact? */
export function FileCheck() {
  const check = useCheckIntegrity();

  return (
    <>
      <Header />
      <main className="mx-auto w-full max-w-[1080px] space-y-8 px-4 py-8 sm:py-12">
        <div className="space-y-2">
          <h1 className="text-2xl font-semibold sm:text-3xl">Check a file</h1>
          <p className="text-muted">
            Finds out whether a file is a registered version of a track, who made it, and whether anything was tampered with.
          </p>
        </div>
        <div>
          <label htmlFor="check-file" className="mb-1.5 block text-sm font-semibold">
            Audio file
          </label>
          <input
            id="check-file"
            type="file"
            accept=".wav,.aif,.aiff,.flac,.mp3,.ogg"
            disabled={check.isPending}
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) check.mutate(file);
            }}
            className={fileInputClass}
          />
          <p className="mt-1.5 text-sm text-muted">The file is only checked. It is not saved or registered.</p>
        </div>
        <div aria-live="polite">
          {check.isPending && <LoadingState label="Checking the file" rows={2} />}
          {check.isError && <ErrorState error={check.error} />}
          {check.isSuccess && <Result key={check.data.fileHash} check={check.data} file={check.variables} />}
          {check.isIdle && <EmptyState>Choose a file to see the answer here.</EmptyState>}
        </div>
      </main>
    </>
  );
}
