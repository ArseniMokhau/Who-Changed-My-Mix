'use client';

import { useSignVersion } from '@/api/hooks';
import type { TrackHistory, TrackVersion } from '@/api/types';
import { formatSeconds, shortHash } from '@/lib/format';
import { useCompare } from '@/lib/use-compare';
import { ARTIFACT_NAME, CHANGE_NAME, sameAddress, stepsOf, versionStatusView } from '@/lib/versions';
import { Badge, buttonClass, EmptyState, ErrorState, secondaryButtonClass } from './ui';

function VersionCard({ version, names, address }: { version: TrackVersion; names: Map<string, string>; address: string | null }) {
  const sign = useSignVersion();
  const { compare, busy, error } = useCompare();
  const status = versionStatusView(version.status);
  const signable = version.signatureRequest !== null && sameAddress(address, version.author.address);

  return (
    <article className="space-y-1 rounded-xl border border-border bg-surface p-4 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h4 className="min-w-0 break-words font-medium">
          {ARTIFACT_NAME[version.artifactType]}: {version.fileName}
        </h4>
        <Badge tone={status.tone} icon={status.icon}>
          {status.label}
        </Badge>
      </div>
      <p className="break-words text-muted">
        {version.author.name} ({shortHash(version.author.address)}) · {CHANGE_NAME[version.changeType]} ·{' '}
        {formatSeconds(version.durationSec)}
      </p>
      <p className="text-muted">{new Date(version.createdAt).toLocaleString('en-GB')}</p>
      {version.description && <p className="break-words">{version.description}</p>}
      {version.lastError && <p className="break-words text-error-fg">{version.lastError}</p>}
      <div className="flex flex-wrap gap-2 pt-1 empty:hidden">
        {version.history.parentIds.map((parentId) => (
          <button
            key={parentId}
            type="button"
            disabled={busy}
            onClick={() => compare(parentId, version.id)}
            className={secondaryButtonClass}
          >
            <span className="min-w-0 break-words">What changed since {names.get(parentId)}?</span>
          </button>
        ))}
        {signable && (
          <button type="button" disabled={sign.isPending} onClick={() => sign.mutate({ version })} className={buttonClass}>
            {version.status === 'FAILED' ? 'Sign and try again' : 'Sign'}
          </button>
        )}
      </div>
      {error && <ErrorState error={error} />}
      {sign.isError && <ErrorState error={sign.error} />}
    </article>
  );
}

/** The history as a timeline: every step holds the versions that were made from the step before. */
export function VersionList({ track, address }: { track: TrackHistory; address: string | null }) {
  const names = new Map(track.versions.map((v) => [v.id, v.fileName]));

  return (
    <section aria-labelledby="version-list-title" className="min-w-0 space-y-3">
      <h2 id="version-list-title" className="break-words text-lg font-semibold">
        History of “{track.title}”
      </h2>
      {track.versions.length === 0 && <EmptyState>No versions yet. Start with a stem or a first mix.</EmptyState>}
      <ol className="ml-2 border-l-2 border-border-strong">
        {stepsOf(track.versions).map((step, i) => (
          <li key={step[0].id} className="relative space-y-2 pb-6 pl-5 last:pb-0">
            <span
              aria-hidden="true"
              className="absolute -left-[7px] top-1 h-3 w-3 rounded-full border-2 border-background bg-foreground"
            />
            <h3 className="text-sm font-semibold text-muted">Step {i + 1}</h3>
            {step.map((version) => (
              <VersionCard key={version.id} version={version} names={names} address={address} />
            ))}
          </li>
        ))}
      </ol>
    </section>
  );
}
