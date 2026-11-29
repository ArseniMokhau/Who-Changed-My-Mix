import { describe, expect, it } from 'vitest';
import type { Verification } from '@/api/types';
import {
  checkBadge,
  checkDetail,
  formatClock,
  formatScore,
  formatSeconds,
  isSongSettled,
  matchView,
  shortHash,
  songStatusView,
  songsInFlight,
} from './format';

const NOW = new Date('2026-11-22T12:00:00Z');

function verification(overrides: {
  match?: Verification['blockchain']['match'];
  ai?: Partial<Verification['ai']>;
  createdAt?: string;
}): Verification {
  return {
    id: 'v-1',
    fileName: 'mix.wav',
    createdAt: overrides.createdAt ?? '2026-11-22T11:59:50Z',
    updatedAt: '2026-11-22T11:59:55Z',
    blockchain: { fileHash: null, match: overrides.match ?? 'NOT_REGISTERED', matchedSong: null, proof: null },
    ai: {
      status: 'PENDING',
      score: null,
      isManipulated: null,
      error: null,
      label: null,
      segments: null,
      modelVersion: null,
      ...overrides.ai,
    },
  };
}

describe('songStatusView', () => {
  it('gives every status a label, tone and icon', () => {
    expect(songStatusView('PENDING')).toMatchObject({ label: 'Pending', tone: 'neutral', icon: 'clock' });
    expect(songStatusView('SUBMITTED')).toMatchObject({ label: 'Submitted', tone: 'neutral', icon: 'clock' });
    expect(songStatusView('CONFIRMED')).toMatchObject({ label: 'Confirmed', tone: 'original', icon: 'check' });
    expect(songStatusView('FAILED')).toMatchObject({ label: 'Failed', tone: 'error', icon: 'error' });
  });
});

describe('isSongSettled / songsInFlight', () => {
  it('treats only CONFIRMED and FAILED as settled', () => {
    expect(isSongSettled('PENDING')).toBe(false);
    expect(isSongSettled('SUBMITTED')).toBe(false);
    expect(isSongSettled('CONFIRMED')).toBe(true);
    expect(isSongSettled('FAILED')).toBe(true);
  });

  it('counts pending and submitted songs as in flight', () => {
    expect(songsInFlight({ PENDING: 2, SUBMITTED: 3, CONFIRMED: 9, FAILED: 1 })).toBe(5);
  });
});

describe('matchView', () => {
  it('uses blue for registered, red for chain problems, grey otherwise', () => {
    expect(matchView('REGISTERED')).toMatchObject({ label: 'In the registry', tone: 'original' });
    expect(matchView('PENDING')).toMatchObject({ label: 'Registration pending', tone: 'neutral' });
    expect(matchView('NOT_REGISTERED')).toMatchObject({ label: 'Not in the registry', tone: 'neutral' });
    expect(matchView('CHAIN_MISMATCH')).toMatchObject({ label: 'Chain mismatch', tone: 'error' });
    expect(matchView('CHAIN_UNAVAILABLE')).toMatchObject({ label: 'Chain unavailable', tone: 'error' });
    expect(matchView(null)).toMatchObject({ label: 'Not checked', tone: 'neutral' });
  });
});

describe('checkBadge / checkDetail', () => {
  it('marks an edited file as Modified with the edit and score', () => {
    const v = verification({ ai: { status: 'COMPLETED', score: 0.82, isManipulated: true, label: 'time_stretch' } });
    expect(checkBadge(v, NOW)).toEqual({ label: 'Modified', tone: 'modified', icon: 'alert' });
    expect(checkDetail(v, NOW)).toBe('Not registered · time-stretch 0.82');
  });

  it('marks a registered, unedited file as Original', () => {
    const v = verification({
      match: 'REGISTERED',
      ai: { status: 'COMPLETED', score: 0.07, isManipulated: false, label: 'original' },
    });
    expect(checkBadge(v, NOW)).toEqual({ label: 'Original', tone: 'original', icon: 'check' });
    expect(checkDetail(v, NOW)).toBe('Registered original · AI 0.07');
  });

  it('marks an unregistered, unedited file as No edits', () => {
    const v = verification({ ai: { status: 'COMPLETED', score: 0.1, isManipulated: false } });
    expect(checkBadge(v, NOW)).toEqual({ label: 'No edits', tone: 'neutral', icon: 'info' });
  });

  it('marks a running analysis as Checking', () => {
    const v = verification({ match: 'PENDING' });
    expect(checkBadge(v, NOW)).toEqual({ label: 'Checking', tone: 'neutral', icon: 'clock' });
    expect(checkDetail(v, NOW)).toBe('Pending on chain · AI still listening');
  });

  it('marks a failed analysis and an overdue one', () => {
    const failed = verification({ ai: { status: 'FAILED', error: 'Bad file.' } });
    expect(checkBadge(failed, NOW)).toEqual({ label: 'Failed', tone: 'error', icon: 'error' });
    expect(checkDetail(failed, NOW)).toBe('Not registered · AI failed');

    const stalled = verification({ createdAt: '2026-11-22T11:50:00Z' });
    expect(checkBadge(stalled, NOW)).toEqual({ label: 'No answer', tone: 'neutral', icon: 'clock' });
    expect(checkDetail(stalled, NOW)).toBe('Not registered · no AI answer yet');
  });
});

describe('formatScore / formatSeconds / formatClock / shortHash', () => {
  it('formats a score with two decimals', () => {
    expect(formatScore(0)).toBe('0.00');
    expect(formatScore(0.8234)).toBe('0.82');
    expect(formatScore(1)).toBe('1.00');
  });

  it('formats seconds as m:ss', () => {
    expect(formatSeconds(0)).toBe('0:00');
    expect(formatSeconds(4.5)).toBe('0:04');
    expect(formatSeconds(75)).toBe('1:15');
  });

  it('formats a time of day', () => {
    expect(formatClock('2026-11-22T14:02:09Z', { timeZone: 'UTC' })).toBe('14:02');
    expect(formatClock('2026-11-22T14:02:09Z', { timeZone: 'UTC', seconds: true })).toBe('14:02:09');
  });

  it('shortens a hash to its start and end', () => {
    expect(shortHash('0x5FbDB2315678afecb367f032d93F642f64180aa3')).toBe('0x5FbD…0aa3');
    expect(shortHash('0x1234')).toBe('0x1234');
  });
});
