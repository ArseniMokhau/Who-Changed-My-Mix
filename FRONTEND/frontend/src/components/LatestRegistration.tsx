'use client';

import { useSong, useSongs } from '@/api/hooks';
import type { Song } from '@/api/types';
import { progressStage, registrationSteps, type StepState } from '@/lib/registration';
import { Icon } from './icons';
import { EmptyState, ErrorState, LoadingState } from './ui';

const STATE_TEXT: Record<StepState, string> = {
  done: 'done',
  current: 'in progress',
  upcoming: 'not started',
  failed: 'failed',
};

function StepMarker({ state }: { state: StepState }) {
  if (state === 'done') return <Icon name="check" className="h-6 w-6 text-original-fg" />;
  if (state === 'current') return <Icon name="clock" className="h-6 w-6 text-link" />;
  if (state === 'failed') return <Icon name="error" className="h-6 w-6 text-error-fg" />;
  return <span aria-hidden="true" className="m-0.5 h-5 w-5 rounded-full border-2 border-border-strong" />;
}

function Stepper({ song }: { song: Song }) {
  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <div className="mb-4 flex items-baseline justify-between gap-3">
        <p className="font-semibold">{song.title}</p>
        {song.artist && <p className="text-sm text-muted">{song.artist}</p>}
      </div>
      <ol className="space-y-4">
        {registrationSteps(song).map((step) => (
          <li key={step.title} className="flex items-start gap-3" aria-current={step.state === 'current' ? 'step' : undefined}>
            <StepMarker state={step.state} />
            <div>
              <p className={step.state === 'upcoming' ? 'text-muted' : 'font-medium'}>
                {step.title}
                <span className="sr-only"> ({STATE_TEXT[step.state]})</span>
              </p>
              {step.detail && <p className="break-all text-sm text-muted">{step.detail}</p>}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

const STAGES = ['Saved', 'Submitted', 'Confirmed'];

function CompactList({ songs }: { songs: Song[] }) {
  return (
    <ul className="space-y-2">
      {songs.map((song) => {
        const stage = progressStage(song);
        return (
          <li key={song.id} className="rounded-xl border border-border bg-surface p-4">
            <div className="flex items-baseline justify-between gap-3">
              <p className="truncate font-medium">{song.title}</p>
              <p className="whitespace-nowrap text-sm text-muted">
                Step {stage} of 3: {STAGES[stage - 1]}
              </p>
            </div>
            <div aria-hidden="true" className="mt-2 grid grid-cols-3 gap-1">
              {STAGES.map((name, i) => (
                <span key={name} className={`h-2 rounded-full ${i < stage ? 'bg-original-fg' : 'bg-neutral-bg'}`} />
              ))}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

/**
 * The registration made in this browser, step by step. When several registrations are on their way at once,
 * a compact list shows each of them instead.
 */
export function LatestRegistration({ latestId }: { latestId: string | null }) {
  const songs = useSongs();
  const latest = useSong(latestId);
  const inFlight = songs.data?.items.filter((s) => s.status === 'PENDING' || s.status === 'SUBMITTED') ?? [];

  let body: React.ReactNode;
  if (inFlight.length > 1) {
    body = (
      <>
        <p className="text-sm text-muted">{inFlight.length} registrations are on their way to the chain.</p>
        <CompactList songs={inFlight} />
      </>
    );
  } else if (latestId === null) {
    body = <EmptyState>Nothing registered from this browser yet. Use “Register an original” above.</EmptyState>;
  } else if (latest.isPending) {
    body = <LoadingState label="Loading your registration" rows={1} />;
  } else if (latest.isError) {
    body = <ErrorState error={latest.error} onRetry={() => latest.refetch()} />;
  } else {
    body = <Stepper song={latest.data} />;
  }

  return (
    <section id="registry" aria-labelledby="registry-title" aria-live="polite" className="scroll-mt-4 space-y-3">
      <h2 id="registry-title" className="text-lg font-semibold">
        Your latest registration
      </h2>
      {body}
    </section>
  );
}
