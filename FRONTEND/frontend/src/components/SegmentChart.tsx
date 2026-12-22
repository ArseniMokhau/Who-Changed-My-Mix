import type { AiLabel, AiSegment } from '@/api/types';
import { formatScore, formatSeconds, LABEL_NAME, THRESHOLD } from '@/lib/format';
import { EDIT_LABELS, segmentVerdict } from '@/lib/segments';

const BAR_CLASS: Record<AiLabel, string> = {
  original: 'bg-bar-original',
  time_stretch: 'bg-bar-stretch',
  pitch_shift: 'bg-bar-pitch',
  resample: 'bg-bar-resample',
  reverb: 'bg-bar-reverb',
};

/** A letter under each bar, so the class is readable without colour. */
const LETTER: Record<AiLabel, string> = { original: 'O', time_stretch: 'T', pitch_shift: 'P', resample: 'S', reverb: 'R' };

/** One bar per analysed 3-second segment: colour and letter show the class, height the model's confidence. */
export function SegmentChart({ segments, score }: { segments: AiSegment[] | null; score: number | null }) {
  if (!segments || segments.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-border px-4 py-6 text-center text-sm text-muted">
        No segment data for this check.
      </p>
    );
  }

  // Label roughly five bars on the time axis, plus the end of the last segment.
  const every = Math.max(1, Math.ceil(segments.length / 5));
  const last = segments[segments.length - 1];
  // Only the classes this model version knows.
  const classes: AiLabel[] = ['original', ...EDIT_LABELS.filter((edit) => edit in segments[0].probs)];

  return (
    <figure className="space-y-2">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-sm">
        <span>
          <span className="font-semibold">Where the model heard changes</span>
          <span className="text-muted"> · {segments.length} segments of 3 s</span>
        </span>
        {score !== null && (
          <span className="text-muted">
            manipulation score {formatScore(score)} · flagged above {formatScore(THRESHOLD)}
          </span>
        )}
      </figcaption>

      <ol aria-label="Model result per 3-second segment" className="flex h-28 items-end gap-1">
        {segments.map((segment) => {
          const { label, confidence } = segmentVerdict(segment);
          const name = LABEL_NAME[label];
          const percent = Math.round(confidence * 100);
          return (
            <li
              key={segment.index}
              data-segment={segment.index}
              className="flex h-full min-w-0 flex-1 flex-col items-center justify-end"
              title={`${formatSeconds(segment.startSec)}–${formatSeconds(segment.endSec)}: ${name}, ${percent}%`}
            >
              <span className="sr-only">
                {formatSeconds(segment.startSec)}–{formatSeconds(segment.endSec)}: {name}, {percent}% confidence
              </span>
              <span
                aria-hidden="true"
                data-class={label}
                className={`w-full rounded-t-sm ${BAR_CLASS[label]}`}
                style={{ height: `${percent}%` }}
              />
            </li>
          );
        })}
      </ol>

      <div aria-hidden="true" className="flex gap-1 text-[10px] font-semibold leading-none text-muted">
        {segments.map((segment) => (
          <span key={segment.index} className="min-w-0 flex-1 text-center">
            {LETTER[segmentVerdict(segment).label]}
          </span>
        ))}
      </div>

      <div aria-hidden="true" className="flex gap-1 text-xs text-muted">
        {segments.map((segment, i) => (
          <span key={segment.index} className="min-w-0 flex-1 whitespace-nowrap">
            {i % every === 0 ? formatSeconds(segment.startSec) : ''}
          </span>
        ))}
        <span className="whitespace-nowrap">{formatSeconds(last.endSec)}</span>
      </div>

      <ul className="flex flex-wrap gap-x-4 gap-y-1 pt-1 text-xs text-muted">
        {classes.map((label) => (
          <li key={label} className="flex items-center gap-1.5">
            <span aria-hidden="true" className={`inline-block h-3 w-3 rounded-sm ${BAR_CLASS[label]}`} />
            {LETTER[label]} = {LABEL_NAME[label]}
          </li>
        ))}
        <li>Bar height = model confidence</li>
      </ul>
    </figure>
  );
}
