import type { AiResult, BlockchainMatch, EditLabel } from '@/api/types';

/** Blue = original/registered, orange = modified, red = errors only, grey = everything else. */
export type Tone = 'original' | 'modified' | 'error' | 'neutral';

export type IconName = 'check' | 'alert' | 'error' | 'clock' | 'info';

export type AiOutcome =
  | { kind: 'pending' }
  | { kind: 'stalled' }
  | { kind: 'failed' }
  | { kind: 'clean' }
  | { kind: 'modified'; label: EditLabel };

/** After this long without an AI result, stop waiting and suggest checking the worker. */
export const AI_STALL_MS = 2 * 60 * 1000;

export function aiOutcome(ai: AiResult, createdAt: string, now: Date): AiOutcome {
  if (ai.status === 'FAILED') return { kind: 'failed' };
  if (ai.status === 'COMPLETED') {
    if (!ai.isManipulated) return { kind: 'clean' };
    // Older results have no label; time-stretch is the model's first manipulation class.
    return { kind: 'modified', label: ai.label && ai.label !== 'original' ? ai.label : 'time_stretch' };
  }
  const waitedMs = now.getTime() - new Date(createdAt).getTime();
  return waitedMs < AI_STALL_MS ? { kind: 'pending' } : { kind: 'stalled' };
}

const MATCH_PHRASE: Record<string, string> = {
  REGISTERED: 'Registered original',
  PENDING: 'Registered, but not on the chain yet',
  NOT_REGISTERED: 'Not a registered original',
  CHAIN_MISMATCH: 'Listed as registered, but the chain does not know this file',
  CHAIN_UNAVAILABLE: 'The registry could not be checked',
  null: 'Not checked against the registry',
};

const EDIT_PHRASE: Record<EditLabel, string> = {
  time_stretch: 'it was probably sped up or slowed down.',
  pitch_shift: 'its pitch was probably shifted.',
  resample: 'it was probably played faster or slower, pitch included.',
  reverb: 'reverb was probably added.',
};

const ICON: Record<Tone, IconName> = {
  original: 'check',
  modified: 'alert',
  error: 'error',
  neutral: 'info',
};

function sentence(matchPhrase: string, match: BlockchainMatch | null, outcome: AiOutcome): string {
  switch (outcome.kind) {
    case 'clean':
      return `${matchPhrase}. No speed or pitch changes found.`;
    case 'modified':
      return `${matchPhrase}, ${match === 'REGISTERED' ? 'but' : 'and'} ${EDIT_PHRASE[outcome.label]}`;
    case 'pending':
      return `${matchPhrase}; the model is still listening.`;
    case 'stalled':
      return `${matchPhrase}; the model has not answered yet.`;
    case 'failed':
      return `${matchPhrase}; the AI analysis failed.`;
  }
}

function toneOf(match: BlockchainMatch | null, outcome: AiOutcome): Tone {
  if (outcome.kind === 'modified') return 'modified';
  if (outcome.kind === 'failed') return 'error';
  if (match === 'CHAIN_MISMATCH' || match === 'CHAIN_UNAVAILABLE') return 'error';
  if (match === 'REGISTERED') return 'original';
  return 'neutral';
}

/** One plain-language sentence that answers both questions: is it registered, and was it changed? */
export function headline(
  match: BlockchainMatch | null,
  outcome: AiOutcome,
): { text: string; tone: Tone; icon: IconName } {
  const tone = toneOf(match, outcome);
  const waiting = outcome.kind === 'pending' || outcome.kind === 'stalled';
  return {
    text: sentence(MATCH_PHRASE[String(match)], match, outcome),
    tone,
    icon: waiting && tone === 'neutral' ? 'clock' : ICON[tone],
  };
}
