'use client';

import { useSongs } from '@/api/hooks';
import { formatRelative, shortHash, songStatusView } from '@/lib/format';
import { useNow } from '@/lib/use-now';
import { Badge, Card, EmptyState, ErrorState, LoadingState } from './ui';

export function SongsTable() {
  const { data, isPending, isError, error, refetch } = useSongs();
  const now = useNow();

  return (
    <Card id="songs" title="Registered songs" description="Newest first. Refreshes while registrations are on their way.">
      {isPending && <LoadingState label="Loading songs" />}
      {isError && <ErrorState error={error} onRetry={() => refetch()} />}
      {data && data.items.length === 0 && <EmptyState>No songs registered yet. Register an original above.</EmptyState>}
      {data && data.items.length > 0 && (
        <div className="-mx-4 overflow-x-auto sm:mx-0">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <thead className="border-b border-border text-xs uppercase tracking-wide text-muted">
              <tr>
                <th scope="col" className="px-4 py-2 font-medium sm:pl-0">Song</th>
                <th scope="col" className="px-4 py-2 font-medium">Status</th>
                <th scope="col" className="px-4 py-2 font-medium">Block</th>
                <th scope="col" className="px-4 py-2 font-medium">Added</th>
                <th scope="col" className="px-4 py-2 font-medium sm:pr-0">Fingerprint</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {data.items.map((song) => {
                const view = songStatusView(song.status);
                return (
                  <tr key={song.id}>
                    <td className="px-4 py-2.5 sm:pl-0">
                      <p className="font-medium">{song.title}</p>
                      {song.artist && <p className="text-xs text-muted">{song.artist}</p>}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge tone={view.tone} title={song.lastError ?? view.detail}>
                        {view.label}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 tabular-nums">{song.blockNumber ?? '–'}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-muted">{formatRelative(song.createdAt, now)}</td>
                    <td className="px-4 py-2.5 font-mono text-xs text-muted sm:pr-0" title={song.fileHash}>
                      {shortHash(song.fileHash)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
