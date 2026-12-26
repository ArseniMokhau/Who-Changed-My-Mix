'use client';

import Link from 'next/link';
import { useChainStatus } from '@/api/hooks';
import { Logo } from './icons';
import { linkClass } from './ui';

function ChainPill() {
  const { data, isPending, isError, error } = useChainStatus();

  let tone = 'bg-neutral-bg text-neutral-fg';
  let text = 'Checking chain…';
  let title: string | undefined;
  if (isError) {
    tone = 'bg-error-bg text-error-fg';
    text = 'API unreachable';
    title = error.message;
  } else if (data && !data.reachable) {
    tone = 'bg-error-bg text-error-fg';
    text = 'Chain offline';
    title = data.error ?? undefined;
  } else if (data && !data.contractDeployed) {
    tone = 'bg-error-bg text-error-fg';
    text = 'No contract deployed';
  } else if (data) {
    tone = 'bg-online-bg text-online-fg';
    text = `Chain online · block ${data.blockNumber?.toLocaleString('en-US')}`;
    title = data.contractAddress ? `AudioRegistry ${data.contractAddress} on chain ${data.chainId}` : undefined;
  }

  return (
    <p
      role="status"
      title={title}
      className={`inline-flex min-h-9 items-center gap-2 rounded-full px-3 text-sm font-medium ${tone}`}
    >
      <span
        aria-hidden="true"
        className={`h-2 w-2 rounded-full bg-current ${isPending ? 'animate-pulse' : ''}`}
      />
      {text}
    </p>
  );
}

export function Header() {
  return (
    <header className="border-b border-border bg-surface">
      <div className="mx-auto flex max-w-[1080px] flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
        <Link href="/#top" className="flex min-h-11 items-center gap-2.5 rounded-md font-semibold">
          <Logo />
          <span className="text-lg">Audio-VIPS</span>
        </Link>
        <nav aria-label="Sections" className="flex flex-wrap items-center gap-x-1 gap-y-2">
          <Link href="/#recent-checks" className={linkClass}>
            Recent checks
          </Link>
          <Link href="/#registry" className={linkClass}>
            Registry
          </Link>
          <Link href="/versions" className={linkClass}>
            Versions
          </Link>
          <Link href="/check" className={linkClass}>
            Check a file
          </Link>
          <ChainPill />
        </nav>
      </div>
    </header>
  );
}
