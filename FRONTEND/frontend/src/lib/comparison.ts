import type { ChangeType, Comparison, ComparisonReport, FoundChange, Loudness, Scope } from '@/api/types';
import { formatSeconds } from './format';
import type { IconName, Tone } from './headline';

/** A whole song takes about a minute without a graphics card. After this long, suggest checking the worker. */
export const COMPARISON_STALL_MS = 5 * 60 * 1000;

export const SCOPE_NAME: Record<Scope, string> = { edit: 'Edit', mix: 'Mix', master: 'Master' };

/** The change types of AI/ai-worker/classify.py. */
const CHANGE_LABEL: Record<string, string> = {
  cut: 'Length',
  part_replaced: 'Part replaced',
  tempo: 'Tempo',
  pitch: 'Pitch',
  stem_added: 'Added',
  stem_removed: 'Removed',
  stem_gain: 'Volume',
  stem_eq: 'Tone (equaliser)',
  stem_reverb: 'Reverb',
  gain: 'Volume',
  eq: 'Tone (equaliser)',
  compression: 'Compression',
  reverb: 'Reverb',
};

export function stemName(stem: string): string {
  return stem === 'other' ? 'Other instruments' : stem[0].toUpperCase() + stem.slice(1);
}

export function changeName(change: FoundChange): string {
  const name = CHANGE_LABEL[change.type] ?? change.type;
  return change.stem ? `${stemName(change.stem)}: ${name.toLowerCase()}` : name;
}

function withUnit(value: number, unit: string): string {
  const digits = Math.abs(value).toFixed(1);
  return `${value < 0 && digits !== '0.0' ? '−' : ''}${digits} ${unit}`;
}

/** For differences, so an increase gets a plus. */
export function signed(value: number, unit: string): string {
  return `${value >= 0.05 ? '+' : ''}${withUnit(value, unit)}`;
}

export function changeAmount({ type, amount }: FoundChange): string | null {
  if (amount === null) return null;
  if (type === 'tempo') return signed((amount - 1) * 100, '%');
  if (type === 'pitch') return signed(amount, 'semitones');
  if (type === 'cut') return `${Math.abs(amount).toFixed(1)} s ${amount > 0 ? 'cut out' : 'added'}`;
  if (type === 'part_replaced') return `${amount.toFixed(1)} s`;
  return signed(amount, 'dB');
}

export interface Note {
  text: string;
  tone: Tone;
  icon: IconName;
}

const CLAIMED: Partial<Record<ChangeType, { scope: Scope; words: string }>> = {
  edit: { scope: 'edit', words: 'an edit' },
  mix: { scope: 'mix', words: 'a change of the mix' },
  master: { scope: 'master', words: 'a change of the master' },
};

/** What the author says next to what was measured. Null when the claim is not about this pair of files. */
export function claimNote({ isDirectChild, suspect, report }: Comparison): Note | null {
  if (!isDirectChild || !report || !suspect.changeType) return null;
  if (suspect.changeType === 'metadata') {
    return { text: 'The author says that only the tags changed, but the sound is different.', tone: 'modified', icon: 'alert' };
  }
  const claimed = CLAIMED[suspect.changeType];
  if (!claimed) return null;
  const found = Object.keys(report.scopes);
  if (found.length === 0) {
    return {
      text: `The author says this is ${claimed.words}. The program could not confirm or deny it.`,
      tone: 'neutral',
      icon: 'info',
    };
  }
  if (found.length === 1 && found[0] === claimed.scope) {
    return { text: `This fits what the author says: ${claimed.words}.`, tone: 'original', icon: 'check' };
  }
  return {
    text: `The author says this is ${claimed.words}. The program found: ${found.join(', ')}.`,
    tone: 'modified',
    icon: 'alert',
  };
}

export interface Mark {
  /** Percent of the compared file. */
  left: number;
  width: number;
  text: string;
}

/** The places that differ, for the strip and for the list under it. */
export function marksOf(regions: ComparisonReport['regions'], durationSec: number): Mark[] {
  const percent = (seconds: number) => Math.min(100, Math.max(0, (seconds / durationSec) * 100));
  const different = regions.different.map(({ start, end }) => ({
    left: percent(start),
    width: percent(end) - percent(start),
    text: `${formatSeconds(start)}–${formatSeconds(end)}: different from the original`,
  }));
  const cuts = regions.cuts.map(({ at, missing }) => ({
    left: percent(at),
    width: 0,
    text: `${formatSeconds(at)}: ${Math.abs(missing).toFixed(1)} s ${missing > 0 ? 'cut out here' : 'added here'}`,
  }));
  return [...different, ...cuts].sort((a, b) => a.left - b.left);
}

export interface MeasuredRow {
  name: string;
  before: string;
  after: string;
}

export function loudnessRows({ original, suspect }: { original: Loudness; suspect: Loudness }): MeasuredRow[] {
  const row = (name: string, key: keyof Loudness, unit: string): MeasuredRow => ({
    name,
    before: withUnit(original[key], unit),
    after: withUnit(suspect[key], unit),
  });
  return [
    row('Loudness', 'lufs', 'LUFS'),
    row('Loudness range', 'range_lu', 'LU'),
    row('Peaks above the average', 'crest_db', 'dB'),
  ];
}

export function stemRows(stems: ComparisonReport['metrics']['stems']): MeasuredRow[] {
  return Object.entries(stems).map(([stem, { share_before_db, share_after_db }]) => ({
    name: stemName(stem),
    before: signed(share_before_db, 'dB'),
    after: signed(share_after_db, 'dB'),
  }));
}

/** Where the sentences come from, so nobody takes them for more than they are. */
export function textOrigin({ textStatus, text }: Comparison): string {
  switch (textStatus) {
    case 'WRITING':
      return 'A language model is now wording this text. You can already read the plain version.';
    case 'CHECKED':
      return text?.sentences.every((s) => s.written_by === 'language model')
        ? 'Worded by a language model. Every sentence was checked against the measurements.'
        : 'Worded by a language model. Sentences that did not fit the measurements were replaced.';
    case 'FIXED':
      return 'Fixed sentences, filled in with the measurements.';
  }
}
