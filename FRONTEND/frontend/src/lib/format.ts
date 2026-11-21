import type { AiResult, BlockchainMatch, SongCounts, SongStatus } from '@/api/types';

export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';

export interface View {
  label: string;
  tone: Tone;
  detail: string;
}

/** After this long without an AI result, the dashboard stops waiting and suggests checking the worker. */
export const AI_STALL_MS = 2 * 60 * 1000;

const SONG_STATUS: Record<SongStatus, View> = {
  PENDING: { label: 'Pending', tone: 'warning', detail: 'Saved, waiting for the next batch to the chain.' },
  SUBMITTED: { label: 'Submitted', tone: 'info', detail: 'Sent to the chain, waiting for confirmations.' },
  CONFIRMED: { label: 'Confirmed', tone: 'success', detail: 'Registered on the blockchain.' },
  FAILED: { label: 'Failed', tone: 'danger', detail: 'Registration gave up after the last attempt.' },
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
    label: 'Registered original',
    tone: 'success',
    detail: 'This exact file is registered and the blockchain confirms it.',
  },
  PENDING: {
    label: 'Registration pending',
    tone: 'info',
    detail: 'This file is registered but not on the blockchain yet.',
  },
  NOT_REGISTERED: {
    label: 'Not registered',
    tone: 'neutral',
    detail: 'No registered original has exactly this file.',
  },
  CHAIN_MISMATCH: {
    label: 'Chain mismatch',
    tone: 'warning',
    detail: 'The database lists this file as registered, but the blockchain does not. Was the chain reset?',
  },
  CHAIN_UNAVAILABLE: {
    label: 'Chain unavailable',
    tone: 'warning',
    detail: 'The blockchain could not be reached to confirm the registration.',
  },
};

export function matchView(match: BlockchainMatch | null): View {
  return match ? MATCH[match] : { label: 'Not checked', tone: 'neutral', detail: 'No blockchain check was made.' };
}

export function formatScore(score: number): string {
  return `${Math.round(score * 100)}%`;
}

/** `waiting` is true while a result can still be expected, so the caller keeps polling quickly. */
export function aiView(ai: AiResult, createdAt: string, now: Date): View & { waiting: boolean } {
  if (ai.status === 'FAILED') {
    return {
      label: 'Analysis failed',
      tone: 'danger',
      detail: ai.error ?? 'The AI worker reported a failure.',
      waiting: false,
    };
  }
  if (ai.status === 'COMPLETED') {
    const detail = ai.score === null ? 'No score reported.' : `Manipulation score ${formatScore(ai.score)}`;
    return ai.isManipulated
      ? { label: 'Likely edited', tone: 'danger', detail, waiting: false }
      : { label: 'No edits found', tone: 'success', detail, waiting: false };
  }
  if (now.getTime() - new Date(createdAt).getTime() < AI_STALL_MS) {
    return { label: 'Analysing…', tone: 'info', detail: 'The AI worker is processing the file.', waiting: true };
  }
  return {
    label: 'No result yet',
    tone: 'warning',
    detail: 'No answer from the AI worker after 2 minutes. Is it running?',
    waiting: false,
  };
}

export function shortHash(hash: string): string {
  return hash.length > 12 ? `${hash.slice(0, 6)}…${hash.slice(-4)}` : hash;
}

export function formatRelative(iso: string, now: Date): string {
  const seconds = Math.max(0, Math.round((now.getTime() - new Date(iso).getTime()) / 1000));
  if (seconds < 45) return 'just now';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  return days === 1 ? '1 day ago' : `${days} days ago`;
}
