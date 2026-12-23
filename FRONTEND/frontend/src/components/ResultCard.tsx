'use client';

import { useVerification } from '@/api/hooks';
import type { ChainProof, Verification } from '@/api/types';
import { formatClock, shortHash } from '@/lib/format';
import { aiOutcome, headline } from '@/lib/headline';
import { explanations, resultSteps, summary } from '@/lib/result';
import { useNow } from '@/lib/use-now';
import { Icon } from './icons';
import { SegmentChart } from './SegmentChart';
import { ErrorState, focusClass, LoadingState, TILE_TONE, TONE_SOFT, TONE_TEXT } from './ui';

function shortSha(hash: string | null): string {
  if (!hash) return 'not available';
  const hex = hash.replace(/^0x/, '');
  return `${hex.slice(0, 6)}…${hex.slice(-6)}`;
}

function Proof({ proof }: { proof: ChainProof }) {
  const rows: [string, React.ReactNode][] = [
    ['Block', `#${proof.blockNumber.toLocaleString('en-US')}`],
    [
      'Confirmations',
      proof.confirmations === null ? 'Unknown: the chain did not answer' : proof.confirmations.toLocaleString('en-US'),
    ],
    [
      'Transaction',
      proof.txHash ? (
        <span title={proof.txHash} className="font-mono">
          {shortHash(proof.txHash)}
        </span>
      ) : (
        'Not recorded'
      ),
    ],
    [
      'Registrar',
      proof.registrar ? (
        <span title={proof.registrar} className="font-mono">
          {shortHash(proof.registrar)}
        </span>
      ) : (
        'Not recorded'
      ),
    ],
    [
      'Registered at',
      proof.registeredAt ? new Date(proof.registeredAt).toLocaleString('en-GB') : 'Not recorded',
    ],
  ];

  return (
    <details className="group rounded-xl border border-border">
      <summary
        className={`flex min-h-11 cursor-pointer list-none items-center justify-between gap-2 rounded-xl px-4 text-sm font-semibold ${focusClass}`}
      >
        <span className="flex items-center gap-2">
          <Icon name="check" className="h-5 w-5 text-original-fg" />
          On-chain proof
        </span>
        <span aria-hidden="true" className="text-muted transition-transform group-open:rotate-180">
          ▾
        </span>
      </summary>
      <div className="space-y-3 border-t border-border px-4 py-3">
        <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[auto_1fr]">
          {rows.map(([term, value]) => (
            <div key={term} className="contents">
              <dt className="text-muted">{term}</dt>
              <dd className="break-all">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="text-sm text-muted">Proves these exact bytes were registered at that time, not who owns the song.</p>
      </div>
    </details>
  );
}

function Result({ verification }: { verification: Verification }) {
  const now = useNow(5_000);
  const outcome = aiOutcome(verification.ai, verification.createdAt, now);
  const top = headline(verification.blockchain.match, outcome);
  const steps = resultSteps(verification, now);
  const notes = explanations(verification, now);
  const analysed = outcome.kind === 'clean' || outcome.kind === 'modified';

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-sm text-muted">
        <p>
          Result for <span className="font-semibold text-foreground">{verification.fileName}</span> · checked{' '}
          {formatClock(verification.createdAt)}
        </p>
        <p title={verification.blockchain.fileHash ?? undefined}>sha256 {shortSha(verification.blockchain.fileHash)}</p>
      </div>

      <div className="flex items-start gap-4">
        <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-xl ${TONE_SOFT[top.tone]}`}>
          <Icon name={top.icon} className="h-6 w-6" />
        </span>
        <div className="space-y-1.5">
          <h2 className="text-xl font-bold leading-snug sm:text-2xl">{top.text}</h2>
          <p className="text-muted">{summary(verification, now)}</p>
        </div>
      </div>

      <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map((step) => (
          <li key={step.kicker} className={`rounded-xl p-4 ${TILE_TONE[step.tone]}`}>
            <p className={`text-xs font-semibold uppercase tracking-wide ${TONE_TEXT[step.tone]}`}>{step.kicker}</p>
            <p className="mt-1 flex items-center gap-1.5 font-semibold">
              <Icon name={step.icon} className={`h-4 w-4 ${TONE_TEXT[step.tone]}`} />
              {step.title}
            </p>
            <p className="mt-1 break-words text-sm text-muted">{step.detail}</p>
          </li>
        ))}
      </ol>

      {notes.length > 0 && (
        <div className="space-y-2">
          {notes.map((note) => (
            <p key={note} className="flex items-start gap-2 rounded-xl bg-neutral-bg p-4 text-sm text-neutral-fg">
              <Icon name="info" className="h-5 w-5" />
              {note}
            </p>
          ))}
        </div>
      )}

      {analysed ? (
        <SegmentChart segments={verification.ai.segments} score={verification.ai.score} />
      ) : (
        outcome.kind === 'pending' && (
          <p className="flex items-center gap-2 rounded-xl border border-dashed border-border-strong px-4 py-6 text-sm text-muted">
            <Icon name="clock" />
            The segment chart appears when the model has listened.
          </p>
        )
      )}

      <p className="rounded-xl bg-surface-muted p-4 text-sm text-muted">
        The model listens only for changes in speed or pitch. It misses many of them, so “no signs” does not prove that a file is original. A very strong echo can sound like an edit.
      </p>

      {verification.blockchain.proof && <Proof proof={verification.blockchain.proof} />}

      {verification.ai.modelVersion && (
        <p className="text-xs text-muted">Model {verification.ai.modelVersion}</p>
      )}
    </div>
  );
}

/** The result of one verification. Polls while the AI is still working. */
export function ResultCard({ verificationId }: { verificationId: string }) {
  const { data, isPending, isError, error, refetch } = useVerification(verificationId);

  return (
    <section
      id="result"
      tabIndex={-1}
      aria-label="Result"
      aria-live="polite"
      aria-busy={isPending}
      className="scroll-mt-4 rounded-2xl border border-border bg-surface p-5 shadow-sm focus:outline-none sm:p-7"
    >
      {isPending && <LoadingState label="Loading the result" rows={2} />}
      {isError && <ErrorState error={error} onRetry={() => refetch()} />}
      {data && <Result verification={data} />}
    </section>
  );
}
