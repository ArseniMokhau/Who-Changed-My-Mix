'use client';

import { useVerifications } from '@/api/hooks';
import { aiView, formatRelative, matchView } from '@/lib/format';
import { useNow } from '@/lib/use-now';
import { Badge, Card, EmptyState, ErrorState, LoadingState } from './ui';

export function VerificationsTable() {
  const { data, isPending, isError, error, refetch } = useVerifications();
  const now = useNow(5_000);

  return (
    <Card id="verifications" title="Recent verifications" description="The last 10 uploaded files and what was found.">
      {isPending && <LoadingState label="Loading verifications" />}
      {isError && <ErrorState error={error} onRetry={() => refetch()} />}
      {data && data.items.length === 0 && <EmptyState>No files verified yet. Verify a file above.</EmptyState>}
      {data && data.items.length > 0 && (
        <div className="-mx-4 overflow-x-auto sm:mx-0">
          <table className="w-full min-w-[36rem] text-left text-sm">
            <thead className="border-b border-border text-xs uppercase tracking-wide text-muted">
              <tr>
                <th scope="col" className="px-4 py-2 font-medium sm:pl-0">File</th>
                <th scope="col" className="px-4 py-2 font-medium">Blockchain</th>
                <th scope="col" className="px-4 py-2 font-medium">AI analysis</th>
                <th scope="col" className="px-4 py-2 font-medium sm:pr-0">When</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {data.items.map((verification) => {
                const match = matchView(verification.blockchain.match);
                const ai = aiView(verification.ai, verification.createdAt, now);
                const song = verification.blockchain.matchedSong;
                return (
                  <tr key={verification.id}>
                    <td className="max-w-[14rem] break-all px-4 py-2.5 font-medium sm:pl-0">{verification.fileName}</td>
                    <td className="px-4 py-2.5">
                      <Badge tone={match.tone} title={match.detail}>
                        {match.label}
                      </Badge>
                      {song && <p className="mt-0.5 text-xs text-muted">“{song.title}”</p>}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge tone={ai.tone} title={ai.detail}>
                        {ai.label}
                      </Badge>
                      {!ai.waiting && (
                        <p className="mt-0.5 line-clamp-2 max-w-[18rem] break-all text-xs text-muted">{ai.detail}</p>
                      )}
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-muted sm:pr-0">
                      {formatRelative(verification.createdAt, now)}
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
