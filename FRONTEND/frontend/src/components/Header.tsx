'use client';

import { useChainStatus } from '@/api/hooks';
import { shortHash } from '@/lib/format';

function ChainStatusPill() {
  const { data, isPending, isError, error } = useChainStatus();

  let dot = 'bg-muted';
  let text = 'Checking chain…';
  let title: string | undefined;
  if (isError) {
    dot = 'bg-danger-fg';
    text = 'API unreachable';
    title = error.message;
  } else if (data && !data.reachable) {
    dot = 'bg-danger-fg';
    text = 'Chain offline';
    title = data.error ?? undefined;
  } else if (data && !data.contractDeployed) {
    dot = 'bg-warning-fg';
    text = 'No contract deployed';
  } else if (data) {
    dot = 'bg-success-fg';
    text = `Chain online · block #${data.blockNumber}`;
    title = data.contractAddress ? `AudioRegistry ${data.contractAddress}, chain ${data.chainId}` : undefined;
  }

  return (
    <div
      role="status"
      aria-live="polite"
      title={title}
      className="inline-flex items-center gap-2 rounded-full border border-border bg-surface px-3 py-1.5 text-sm"
    >
      <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-full ${dot} ${isPending ? 'animate-pulse' : ''}`} />
      <span>{text}</span>
      {data?.contractAddress && data.reachable && (
        <span className="hidden font-mono text-xs text-muted sm:inline">{shortHash(data.contractAddress)}</span>
      )}
    </div>
  );
}

export function Header() {
  return (
    <header className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 className="text-xl font-bold sm:text-2xl">Who changed my mix?</h1>
        <p className="text-sm text-muted">Register originals on the blockchain and check uploads for edits.</p>
      </div>
      <ChainStatusPill />
    </header>
  );
}
