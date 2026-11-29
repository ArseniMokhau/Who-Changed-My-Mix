import { describe, expect, it } from 'vitest';
import type { Song } from '@/api/types';
import { progressStage, registrationSteps } from './registration';

function song(overrides: Partial<Song>): Song {
  return {
    id: 's-1',
    title: 'Glass Harbour',
    artist: 'Mira Kos',
    fileHash: '0x' + '11'.repeat(32),
    status: 'PENDING',
    txHash: null,
    blockNumber: null,
    confirmations: null,
    requiredConfirmations: 2,
    registeredAt: null,
    registrant: null,
    lastError: null,
    createdAt: '2026-11-29T13:46:02Z',
    ...overrides,
  };
}

const states = (s: Song) => registrationSteps(s, { timeZone: 'UTC' }).map((step) => step.state);

describe('registrationSteps', () => {
  it('starts with Saved as the current step', () => {
    const steps = registrationSteps(song({}), { timeZone: 'UTC' });
    expect(steps[0]).toMatchObject({ title: 'Saved · waiting for batch', detail: '13:46:02', state: 'current' });
    expect(states(song({}))).toEqual(['current', 'upcoming', 'upcoming', 'upcoming']);
  });

  it('waits for mining after the batch is sent', () => {
    const steps = registrationSteps(song({ status: 'SUBMITTED', txHash: '0x4a1c' + 'e'.repeat(56) + 'e09f' }), { timeZone: 'UTC' });
    expect(steps[1]).toMatchObject({ title: 'Submitted · waiting to be mined', state: 'current' });
    expect(steps[1].detail).toBe('tx 0x4a1c…e09f');
  });

  it('counts confirmations once the batch is mined', () => {
    const s = song({ status: 'SUBMITTED', txHash: '0xabc', blockNumber: 1283, confirmations: 1 });
    const steps = registrationSteps(s, { timeZone: 'UTC' });
    expect(steps[1]).toMatchObject({ title: 'Submitted', detail: 'tx 0xabc · block 1,283', state: 'done' });
    expect(steps[2]).toMatchObject({ title: 'Confirming · 1 of 2 blocks', state: 'current' });
    expect(states(s)).toEqual(['done', 'done', 'current', 'upcoming']);
  });

  it('marks every step done once confirmed', () => {
    const s = song({
      status: 'CONFIRMED',
      txHash: '0xabc',
      blockNumber: 1283,
      confirmations: 3,
      registeredAt: '2026-11-29T13:46:30Z',
    });
    const steps = registrationSteps(s, { timeZone: 'UTC' });
    expect(states(s)).toEqual(['done', 'done', 'done', 'done']);
    expect(steps[3]).toMatchObject({ title: 'Confirmed', detail: 'block 1,283 · 13:46:30' });
  });

  it('ends with a failed step and the reason when registration gave up', () => {
    const steps = registrationSteps(song({ status: 'FAILED', lastError: 'Transaction reverted.' }), { timeZone: 'UTC' });
    expect(steps.at(-1)).toMatchObject({ title: 'Registration failed', detail: 'Transaction reverted.', state: 'failed' });
  });
});

describe('progressStage', () => {
  it('maps a song to step 1, 2 or 3 of Saved → Submitted → Confirmed', () => {
    expect(progressStage(song({}))).toBe(1);
    expect(progressStage(song({ status: 'SUBMITTED' }))).toBe(2);
    expect(progressStage(song({ status: 'CONFIRMED' }))).toBe(3);
  });
});
