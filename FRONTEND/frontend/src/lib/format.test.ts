import { describe, expect, it } from 'vitest';
import {
  AI_STALL_MS,
  aiView,
  formatRelative,
  formatScore,
  isSongSettled,
  matchView,
  shortHash,
  songStatusView,
  songsInFlight,
} from './format';

const NOW = new Date('2026-11-22T12:00:00Z');
const secondsAgo = (s: number) => new Date(NOW.getTime() - s * 1000).toISOString();

describe('songStatusView', () => {
  it('gives every status a label and tone', () => {
    expect(songStatusView('PENDING')).toMatchObject({ label: 'Pending', tone: 'warning' });
    expect(songStatusView('SUBMITTED')).toMatchObject({ label: 'Submitted', tone: 'info' });
    expect(songStatusView('CONFIRMED')).toMatchObject({ label: 'Confirmed', tone: 'success' });
    expect(songStatusView('FAILED')).toMatchObject({ label: 'Failed', tone: 'danger' });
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
  it('describes each blockchain match', () => {
    expect(matchView('REGISTERED')).toMatchObject({ label: 'Registered original', tone: 'success' });
    expect(matchView('PENDING')).toMatchObject({ label: 'Registration pending', tone: 'info' });
    expect(matchView('NOT_REGISTERED')).toMatchObject({ label: 'Not registered', tone: 'neutral' });
    expect(matchView('CHAIN_MISMATCH')).toMatchObject({ label: 'Chain mismatch', tone: 'warning' });
    expect(matchView('CHAIN_UNAVAILABLE')).toMatchObject({ label: 'Chain unavailable', tone: 'warning' });
    expect(matchView(null)).toMatchObject({ label: 'Not checked', tone: 'neutral' });
  });
});

describe('aiView', () => {
  const pending = { status: 'PENDING', score: null, isManipulated: null, error: null } as const;

  it('is analysing while a pending result is recent', () => {
    expect(aiView(pending, secondsAgo(30), NOW)).toMatchObject({
      label: 'Analysing…',
      tone: 'info',
      waiting: true,
    });
  });

  it('stops waiting and asks about the worker once the result is overdue', () => {
    const view = aiView(pending, secondsAgo(AI_STALL_MS / 1000 + 1), NOW);
    expect(view).toMatchObject({ label: 'No result yet', tone: 'warning', waiting: false });
    expect(view.detail).toContain('Is it running?');
  });

  it('shows the failure reason', () => {
    expect(
      aiView({ status: 'FAILED', score: null, isManipulated: null, error: 'Format not recognised.' }, secondsAgo(5), NOW),
    ).toEqual({ label: 'Analysis failed', tone: 'danger', detail: 'Format not recognised.', waiting: false });
  });

  it('reports a likely edit with its score', () => {
    expect(
      aiView({ status: 'COMPLETED', score: 0.823, isManipulated: true, error: null }, secondsAgo(5), NOW),
    ).toEqual({ label: 'Likely edited', tone: 'danger', detail: 'Manipulation score 82%', waiting: false });
  });

  it('reports no edits with its score', () => {
    expect(
      aiView({ status: 'COMPLETED', score: 0.04, isManipulated: false, error: null }, secondsAgo(5), NOW),
    ).toEqual({ label: 'No edits found', tone: 'success', detail: 'Manipulation score 4%', waiting: false });
  });
});

describe('formatScore / shortHash / formatRelative', () => {
  it('formats a score as a whole percentage', () => {
    expect(formatScore(0)).toBe('0%');
    expect(formatScore(0.555)).toBe('56%');
    expect(formatScore(1)).toBe('100%');
  });

  it('shortens a hash to its start and end', () => {
    expect(shortHash('0x5FbDB2315678afecb367f032d93F642f64180aa3')).toBe('0x5FbD…0aa3');
    expect(shortHash('0x1234')).toBe('0x1234');
  });

  it('describes how long ago something happened', () => {
    expect(formatRelative(secondsAgo(10), NOW)).toBe('just now');
    expect(formatRelative(secondsAgo(5 * 60), NOW)).toBe('5 min ago');
    expect(formatRelative(secondsAgo(3 * 3600), NOW)).toBe('3 h ago');
    expect(formatRelative(secondsAgo(3 * 86400), NOW)).toBe('3 days ago');
  });
});
