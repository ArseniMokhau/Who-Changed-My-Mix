'use client';

import { useSignVersion } from '@/api/hooks';
import type { TrackHistory } from '@/api/types';
import { formatSeconds, shortHash } from '@/lib/format';
import { ARTIFACT_NAME, CHANGE_NAME, sameAddress, versionStatusView } from '@/lib/versions';
import { Badge, buttonClass, EmptyState, ErrorState } from './ui';

/** All versions of the track, oldest first. Unsigned and failed ones can be signed by their author. */
export function VersionList({ track, address }: { track: TrackHistory; address: string | null }) {
  const sign = useSignVersion();
  const names = new Map(track.versions.map((v) => [v.id, v.fileName]));

  return (
    <section aria-labelledby="version-list-title" className="min-w-0 space-y-3">
      <h2 id="version-list-title" className="break-words text-lg font-semibold">
        Versions of “{track.title}”
      </h2>
      {track.versions.length === 0 && <EmptyState>No versions yet. Start with a stem or a first mix.</EmptyState>}
      <ol className="space-y-2">
        {track.versions.map((version) => {
          const status = versionStatusView(version.status);
          const signable = version.signatureRequest !== null && sameAddress(address, version.author.address);
          return (
            <li key={version.id} className="space-y-1 rounded-xl border border-border bg-surface p-4 text-sm">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="min-w-0 break-words font-medium">
                  {ARTIFACT_NAME[version.artifactType]}: {version.fileName}
                </p>
                <Badge tone={status.tone} icon={status.icon}>
                  {status.label}
                </Badge>
              </div>
              <p className="break-words text-muted">
                {version.author.name} ({shortHash(version.author.address)}) · {CHANGE_NAME[version.changeType]} ·{' '}
                {formatSeconds(version.durationSec)}
              </p>
              {version.history.parentIds.length > 0 && (
                <p className="break-words text-muted">
                  Made from {version.history.parentIds.map((id) => names.get(id)).join(', ')}
                </p>
              )}
              {version.description && <p className="break-words">{version.description}</p>}
              {version.lastError && <p className="break-words text-error-fg">{version.lastError}</p>}
              {signable && (
                <button
                  type="button"
                  disabled={sign.isPending}
                  onClick={() => sign.mutate({ version })}
                  className={buttonClass}
                >
                  {version.status === 'FAILED' ? 'Sign and try again' : 'Sign'}
                </button>
              )}
              {sign.isError && sign.variables?.version.id === version.id && <ErrorState error={sign.error} />}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
