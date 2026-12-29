'use client';

import Link from 'next/link';
import { useChainStatus, useWorkerStatus } from '@/api/hooks';
import { workerPill, type PillView } from '@/lib/worker';
import { Logo } from './icons';
import { linkClass } from './ui';

function Pill({ tone, text, title, busy = false }: PillView & { busy?: boolean }) {
  return (
    <p
      role="status"
      title={title}
      className={`inline-flex min-h-9 items-center gap-2 rounded-full px-3 text-sm font-medium ${tone}`}
    >
      <span aria-hidden="true" className={`h-2 w-2 rounded-full bg-current ${busy ? 'animate-pulse' : ''}`} />
      {text}
    </p>
  );
}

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

  return <Pill tone={tone} text={text} title={title} busy={isPending} />;
}

function WorkerPill() {
  const { data, isPending, isError } = useWorkerStatus();
  if (isError) return null; // the chain already says that the API is unreachable
  const view = data ? workerPill(data) : { tone: 'bg-neutral-bg text-neutral-fg', text: 'Checking AI worker…' };
  return <Pill {...view} busy={isPending} />;
}

export function Header() {
  return (
    <header className="border-b border-border bg-surface">
      <div className="mx-auto flex max-w-[1080px] flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
        <Link href="/#top" className="flex min-h-11 items-center gap-2.5 rounded-md font-semibold">
          <Logo />
          <span className="text-lg">WCMM</span>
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
          <WorkerPill />
        </nav>
      </div>
    </header>
  );
}
