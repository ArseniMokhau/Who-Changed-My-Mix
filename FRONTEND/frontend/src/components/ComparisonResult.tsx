'use client';

import Link from 'next/link';
import type { ReactNode } from 'react';
import { useComparison } from '@/api/hooks';
import type { ComparedFile, Comparison, ComparisonReport } from '@/api/types';
import {
  changeAmount,
  changeName,
  claimNote,
  COMPARISON_STALL_MS,
  loudnessRows,
  marksOf,
  SCOPE_NAME,
  signed,
  stemRows,
  textOrigin,
  type MeasuredRow,
} from '@/lib/comparison';
import { formatSeconds } from '@/lib/format';
import { useNow } from '@/lib/use-now';
import { CHANGE_NAME } from '@/lib/versions';
import { Header } from './Header';
import { Icon } from './icons';
import { ErrorState, linkClass, LoadingState, TONE_SOFT } from './ui';

function FileCard({ title, file, claim }: { title: string; file: ComparedFile; claim?: string | null }) {
  return (
    <div className="min-w-0 rounded-xl border border-border bg-surface p-4 text-sm">
      <h2 className="text-xs font-semibold uppercase tracking-wide text-muted">{title}</h2>
      <p className="mt-1 break-words text-base font-semibold">{file.fileName}</p>
      <p className="break-words text-muted">
        {file.versionId ? `By ${file.authorName}` : 'Not registered'} · {formatSeconds(file.durationSec)}
      </p>
      {claim && <p className="break-words text-muted">Author says: {claim}</p>}
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="min-w-0 space-y-3 rounded-2xl border border-border bg-surface p-5 sm:p-6">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function Description({ comparison }: { comparison: Comparison }) {
  const claim = claimNote(comparison);
  return (
    <Section title="What was changed">
      <div aria-live="polite" className="space-y-3">
        <p className="break-words text-lg leading-relaxed">{comparison.text?.text}</p>
        <p className="flex items-start gap-2 text-sm text-muted">
          <Icon name={comparison.textStatus === 'WRITING' ? 'clock' : 'info'} />
          {textOrigin(comparison)}
        </p>
      </div>
      {claim && (
        <p className={`flex items-start gap-2 rounded-xl p-4 text-sm ${TONE_SOFT[claim.tone]}`}>
          <Icon name={claim.icon} />
          {claim.text}
        </p>
      )}
    </Section>
  );
}

export function Changes({ report }: { report: ComparisonReport }) {
  if (report.changes.length === 0) return null;
  return (
    <Section title="Found changes">
      <ul className="space-y-3">
        {report.changes.map((change) => {
          const percent = Math.round(change.confidence * 100);
          const amount = changeAmount(change);
          return (
            <li key={`${change.type}-${change.stem}`} className="space-y-1 text-sm">
              <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                <span className="font-semibold">
                  {changeName(change)}
                  {amount && <span className="font-normal"> {amount}</span>}
                </span>
                <span className="text-muted">
                  {SCOPE_NAME[change.scope]} · {change.measured ? 'measured' : `${percent}% sure`}
                </span>
              </div>
              {!change.measured && (
                <div aria-hidden="true" className="h-1.5 rounded-full bg-surface-muted">
                  <div className="h-full rounded-full bg-bar-stretch" style={{ width: `${percent}%` }} />
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </Section>
  );
}

/** The compared file from start to end, with the places that differ. The list says the same in words. */
export function Regions({ report, durationSec }: { report: ComparisonReport; durationSec: number }) {
  const marks = marksOf(report.regions, durationSec);
  return (
    <Section title="Where the files differ">
      {marks.length === 0 ? (
        <p className="text-sm text-muted">No single place stands out. A change of the whole song has no place either.</p>
      ) : (
        <>
          <div aria-hidden="true">
            <div className="relative h-10 overflow-hidden rounded-lg bg-surface-muted">
              {marks.map((mark, i) => (
                <span
                  key={i}
                  className="absolute inset-y-0 min-w-1 bg-bar-stretch"
                  style={{ left: `min(${mark.left}%, 100% - 0.25rem)`, width: `${mark.width}%` }}
                />
              ))}
            </div>
            <div className="mt-1 flex justify-between text-xs text-muted">
              <span>0:00</span>
              <span>{formatSeconds(durationSec)}</span>
            </div>
          </div>
          <ul className="space-y-1 text-sm">
            {marks.map((mark, i) => (
              <li key={i}>{mark.text}</li>
            ))}
          </ul>
          <p className="text-xs text-muted">Times in the compared file.</p>
        </>
      )}
    </Section>
  );
}

function Table({ caption, rows }: { caption: string; rows: MeasuredRow[] }) {
  return (
    <table className="w-full text-left text-sm">
      <caption className="pb-2 text-left text-muted">{caption}</caption>
      <thead>
        <tr className="border-b border-border">
          <th scope="col" className="py-2 pr-2 font-semibold">
            Measured
          </th>
          <th scope="col" className="py-2 pr-2 text-right font-semibold">
            Original
          </th>
          <th scope="col" className="py-2 text-right font-semibold">
            Compared
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.name} className="border-b border-border last:border-0">
            <th scope="row" className="py-2 pr-2 font-normal">
              {row.name}
            </th>
            <td className="whitespace-nowrap py-2 pr-2 text-right tabular-nums">{row.before}</td>
            <td className="whitespace-nowrap py-2 text-right tabular-nums">{row.after}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function Measurements({ report }: { report: ComparisonReport }) {
  if (report.comparable === false) return null; // a tempo or volume "change" between two songs means nothing
  const { metrics, changed } = report;
  const stems = stemRows(metrics.stems);
  const facts: [string, string][] = [
    ['Tempo', signed((metrics.tempo_ratio - 1) * 100, '%')],
    ['Pitch', signed(metrics.pitch_semitones, 'semitones')],
    ['Similarity', `${Math.round(metrics.similarity * 100)}%`],
    ['Anything changed?', changed === null ? 'Not checked' : `${Math.round(changed * 100)}% likely`],
  ];
  return (
    <Section title="Measurements">
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {facts.map(([name, value]) => (
          <div key={name} className="rounded-xl bg-surface-muted p-3">
            <dt className="text-xs text-muted">{name}</dt>
            <dd className="font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
        <Table caption="The whole sound" rows={loudnessRows(metrics.loudness)} />
        {stems.length > 0 && <Table caption="Each instrument group, compared with the whole mix" rows={stems} />}
      </div>
    </Section>
  );
}

function Waiting({ createdAt }: { createdAt: string }) {
  const now = useNow(5_000);
  const stalled = now.getTime() - new Date(createdAt).getTime() > COMPARISON_STALL_MS;
  return (
    <div role="status" className="flex items-start gap-3 rounded-2xl border border-dashed border-border-strong bg-surface p-6">
      <Icon name="clock" className="h-6 w-6" />
      <div>
        <p className="font-semibold">{stalled ? 'No answer yet' : 'Comparing the two files…'}</p>
        <p className="text-sm text-muted">
          {stalled
            ? 'This takes longer than usual. Check that the AI worker is running. The page updates by itself.'
            : 'The program lines the files up, separates the instruments and measures each one. A whole song takes about a minute.'}
        </p>
      </div>
    </div>
  );
}

function Loaded({ comparison }: { comparison: Comparison }) {
  const { report, suspect } = comparison;
  const claim = comparison.isDirectChild && suspect.changeType ? CHANGE_NAME[suspect.changeType] : null;
  return (
    <>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FileCard title="Original" file={comparison.original} />
        <FileCard title="Compared file" file={suspect} claim={claim} />
      </div>
      {comparison.status === 'PENDING' && <Waiting createdAt={comparison.createdAt} />}
      {comparison.status === 'FAILED' && (
        <ErrorState error={new Error(comparison.error ?? 'The comparison failed.')} />
      )}
      {report && (
        <>
          <Description comparison={comparison} />
          <Changes report={report} />
          <Regions report={report} durationSec={suspect.durationSec} />
          <Measurements report={report} />
          <p className="rounded-xl bg-surface-muted p-4 text-sm text-muted">
            The program can be wrong. It misses some changes and sometimes names the wrong one, so use it as a hint and listen
            to both files.
          </p>
        </>
      )}
    </>
  );
}

/** One comparison. The page keeps asking until the report and its text are ready. */
export function ComparisonResult({ id }: { id: string }) {
  const { data, isError, error, refetch } = useComparison(id);
  return (
    <>
      <Header />
      <main className="mx-auto w-full max-w-[1080px] space-y-6 px-4 py-8 sm:py-12">
        <div className="space-y-1">
          <Link href="/versions" className={`${linkClass} -ml-3`}>
            ← Versions
          </Link>
          <h1 className="text-2xl font-semibold sm:text-3xl">Comparison</h1>
        </div>
        {data ? (
          <Loaded comparison={data} />
        ) : isError ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : (
          <LoadingState label="Loading the comparison" />
        )}
      </main>
    </>
  );
}
