import type { AiLabel, BlockchainMatch, SongCounts, SongStatus, Verification } from '@/api/types';
import { aiOutcome, type IconName, type Tone } from './headline';

export interface View {
  label: string;
  tone: Tone;
  icon: IconName;
  detail: string;
}

export type Badge = Pick<View, 'label' | 'tone' | 'icon'>;

/** The 0.50 line above which the model flags a file as modified. */
export const THRESHOLD = 0.5;

const SONG_STATUS: Record<SongStatus, View> = {
  PENDING: { label: 'Pending', tone: 'neutral', icon: 'clock', detail: 'Saved, waiting for the next batch to the chain.' },
  SUBMITTED: { label: 'Submitted', tone: 'neutral', icon: 'clock', detail: 'Sent to the chain, waiting for confirmations.' },
  CONFIRMED: { label: 'Confirmed', tone: 'original', icon: 'check', detail: 'Registered on the blockchain.' },
  FAILED: { label: 'Failed', tone: 'error', icon: 'error', detail: 'Registration gave up after the last attempt.' },
};

export function songStatusView(status: SongStatus): View {
  return SONG_STATUS[status];
}

export function isSongSettled(status: SongStatus): boolean {
  return status === 'CONFIRMED' || status === 'FAILED';
}

export function songsInFlight(counts: SongCounts): number {
  return counts.PENDING + counts.SUBMITTED;
}

const MATCH: Record<BlockchainMatch, View> = {
  REGISTERED: {
    label: 'In the registry',
    tone: 'original',
    icon: 'check',
    detail: 'These exact bytes are registered and the AudioRegistry contract confirms it.',
  },
  PENDING: {
    label: 'Registration pending',
    tone: 'neutral',
    icon: 'clock',
    detail: 'Registered in the database, but not on the chain yet.',
  },
  NOT_REGISTERED: {
    label: 'Not in the registry',
    tone: 'neutral',
    icon: 'info',
    detail: 'Checked the index: no registered original has exactly these bytes.',
  },
  CHAIN_MISMATCH: {
    label: 'Chain mismatch',
    tone: 'error',
    icon: 'error',
    detail: 'The database lists this file, but the AudioRegistry contract does not.',
  },
  CHAIN_UNAVAILABLE: {
    label: 'Chain unavailable',
    tone: 'error',
    icon: 'error',
    detail: 'The blockchain could not be reached to confirm the registration.',
  },
};

export function matchView(match: BlockchainMatch | null): View {
  return match
    ? MATCH[match]
    : { label: 'Not checked', tone: 'neutral', icon: 'info', detail: 'No blockchain check was made.' };
}

const MATCH_SHORT: Record<string, string> = {
  REGISTERED: 'Registered original',
  PENDING: 'Pending on chain',
  NOT_REGISTERED: 'Not registered',
  CHAIN_MISMATCH: 'Chain mismatch',
  CHAIN_UNAVAILABLE: 'Chain unavailable',
  null: 'Not checked',
};

/** What the model says about a segment. Whether a file is a registered original is another question. */
export const LABEL_NAME: Record<AiLabel, string> = {
  original: 'No signs found',
  time_stretch: 'Time-stretch',
  pitch_shift: 'Pitch-shift',
  resample: 'Speed change',
};

/** The badge on a recent check: what a reader needs to know at a glance. */
export function checkBadge(v: Verification, now: Date): Badge {
  const outcome = aiOutcome(v.ai, v.createdAt, now);
  switch (outcome.kind) {
    case 'failed':
      return { label: 'Failed', tone: 'error', icon: 'error' };
    case 'pending':
      return { label: 'Checking', tone: 'neutral', icon: 'clock' };
    case 'stalled':
      return { label: 'No answer', tone: 'neutral', icon: 'clock' };
    case 'modified':
      return { label: 'Modified', tone: 'modified', icon: 'alert' };
    case 'clean':
      return v.blockchain.match === 'REGISTERED'
        ? { label: 'Original', tone: 'original', icon: 'check' }
        : { label: 'No signs', tone: 'neutral', icon: 'info' };
  }
}

/** One line under the file name: the registry result and the AI result. */
export function checkDetail(v: Verification, now: Date): string {
  const outcome = aiOutcome(v.ai, v.createdAt, now);
  const score = v.ai.score === null ? '' : ` ${formatScore(v.ai.score)}`;
  const ai = {
    failed: 'AI failed',
    pending: 'AI still listening',
    stalled: 'no AI answer yet',
    clean: `AI${score}`,
    modified: `speed or pitch${score}`,
  }[outcome.kind];
  return `${MATCH_SHORT[String(v.blockchain.match)]} · ${ai}`;
}

export function formatScore(score: number): string {
  return score.toFixed(2);
}

export function formatSeconds(totalSeconds: number): string {
  const seconds = Math.floor(totalSeconds);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

/** Time of day, 24-hour clock. `timeZone` is for tests; the browser's zone is used otherwise. */
export function formatClock(iso: string, options: { seconds?: boolean; timeZone?: string } = {}): string {
  return new Date(iso).toLocaleTimeString('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    second: options.seconds ? '2-digit' : undefined,
    timeZone: options.timeZone,
  });
}

export function shortHash(hash: string): string {
  return hash.length > 12 ? `${hash.slice(0, 6)}…${hash.slice(-4)}` : hash;
}
