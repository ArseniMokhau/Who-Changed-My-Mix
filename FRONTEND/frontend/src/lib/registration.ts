import type { Song } from '@/api/types';
import { formatClock, shortHash } from './format';

export type StepState = 'done' | 'current' | 'upcoming' | 'failed';

export interface RegistrationStep {
  title: string;
  detail: string | null;
  state: StepState;
}

const blockText = (block: number) => `block ${block.toLocaleString('en-US')}`;

/** The vertical stepper for one registration: Saved → Submitted → Confirming n of N → Confirmed. */
export function registrationSteps(song: Song, clock: { timeZone?: string } = {}): RegistrationStep[] {
  const time = (iso: string) => formatClock(iso, { seconds: true, timeZone: clock.timeZone });
  const tx = song.txHash ? `tx ${shortHash(song.txHash)}` : null;
  const mined = song.blockNumber !== null;
  const { status } = song;

  const saved: RegistrationStep = {
    title: status === 'PENDING' ? 'Saved · waiting for batch' : 'Saved',
    detail: time(song.createdAt),
    state: status === 'PENDING' ? 'current' : 'done',
  };

  if (status === 'FAILED') {
    return [saved, { title: 'Registration failed', detail: song.lastError, state: 'failed' }];
  }

  const submitted: RegistrationStep = {
    title: status === 'SUBMITTED' && !mined ? 'Submitted · waiting to be mined' : 'Submitted',
    detail: tx && mined ? `${tx} · ${blockText(song.blockNumber!)}` : tx,
    state: status === 'PENDING' ? 'upcoming' : status === 'SUBMITTED' && !mined ? 'current' : 'done',
  };

  const needed = song.requiredConfirmations;
  const have = Math.min(song.confirmations ?? 0, needed);
  const confirming: RegistrationStep = {
    title: status === 'CONFIRMED' ? `Confirmed by ${needed} blocks` : `Confirming · ${have} of ${needed} blocks`,
    detail: null,
    state: status === 'CONFIRMED' ? 'done' : status === 'SUBMITTED' && mined ? 'current' : 'upcoming',
  };

  const confirmed: RegistrationStep = {
    title: 'Confirmed',
    detail:
      status === 'CONFIRMED' && mined
        ? [blockText(song.blockNumber!), song.registeredAt && time(song.registeredAt)].filter(Boolean).join(' · ')
        : null,
    state: status === 'CONFIRMED' ? 'done' : 'upcoming',
  };

  return [saved, submitted, confirming, confirmed];
}

/** Which of the three compact steps (Saved, Submitted, Confirmed) a song has reached. */
export function progressStage(song: Song): 1 | 2 | 3 {
  if (song.status === 'CONFIRMED') return 3;
  if (song.status === 'SUBMITTED') return 2;
  return 1;
}
