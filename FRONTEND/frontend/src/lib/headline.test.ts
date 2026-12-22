import { describe, expect, it } from 'vitest';
import type { BlockchainMatch } from '@/api/types';
import { headline, type AiOutcome } from './headline';

const MATCHES: (BlockchainMatch | null)[] = [
  'REGISTERED',
  'PENDING',
  'NOT_REGISTERED',
  'CHAIN_MISMATCH',
  'CHAIN_UNAVAILABLE',
  null,
];

const OUTCOMES: AiOutcome[] = [
  { kind: 'pending' },
  { kind: 'stalled' },
  { kind: 'failed' },
  { kind: 'clean' },
  { kind: 'modified', label: 'time_stretch' },
  { kind: 'modified', label: 'pitch_shift' },
  { kind: 'modified', label: 'resample' },
  { kind: 'modified', label: 'reverb' },
];

const MATCH_PHRASE: Record<string, string> = {
  REGISTERED: 'Registered original',
  PENDING: 'Registered, but not on the chain yet',
  NOT_REGISTERED: 'Not a registered original',
  CHAIN_MISMATCH: 'Listed as registered, but the chain does not know this file',
  CHAIN_UNAVAILABLE: 'The registry could not be checked',
  null: 'Not checked against the registry',
};

const AI_PHRASE: Record<string, string> = {
  pending: 'the model is still listening.',
  stalled: 'the model has not answered yet.',
  failed: 'the AI analysis failed.',
  clean: 'No speed or pitch changes found.',
  time_stretch: 'it was probably sped up or slowed down.',
  pitch_shift: 'its pitch was probably shifted.',
  resample: 'it was probably played faster or slower, pitch included.',
  reverb: 'reverb was probably added.',
};

const key = (o: AiOutcome) => (o.kind === 'modified' ? o.label : o.kind);

describe('headline', () => {
  it.each(MATCHES.flatMap((match) => OUTCOMES.map((outcome) => [match, outcome] as const)))(
    'combines %s with %o into one sentence about both checks',
    (match, outcome) => {
      const result = headline(match, outcome);

      expect(result.text.startsWith(MATCH_PHRASE[String(match)])).toBe(true);
      expect(result.text.endsWith(AI_PHRASE[key(outcome)])).toBe(true);
      expect(result.text).toMatch(/^[A-Z].*\.$/);
    },
  );

  it('reads naturally for the examples in the design', () => {
    expect(headline('NOT_REGISTERED', { kind: 'modified', label: 'time_stretch' }).text).toBe(
      'Not a registered original, and it was probably sped up or slowed down.',
    );
    expect(headline('REGISTERED', { kind: 'clean' }).text).toBe(
      'Registered original. No speed or pitch changes found.',
    );
    expect(headline('NOT_REGISTERED', { kind: 'pending' }).text).toBe(
      'Not a registered original; the model is still listening.',
    );
    expect(headline('REGISTERED', { kind: 'modified', label: 'pitch_shift' }).text).toBe(
      'Registered original, but its pitch was probably shifted.',
    );
  });

  it('uses orange for edits, red only for errors and blue for clean originals', () => {
    for (const match of MATCHES) {
      expect(headline(match, { kind: 'modified', label: 'time_stretch' }).tone).toBe('modified');
      expect(headline(match, { kind: 'failed' }).tone).toBe('error');
    }
    expect(headline('REGISTERED', { kind: 'clean' }).tone).toBe('original');
    expect(headline('CHAIN_MISMATCH', { kind: 'clean' }).tone).toBe('error');
    expect(headline('CHAIN_UNAVAILABLE', { kind: 'pending' }).tone).toBe('error');
    expect(headline('NOT_REGISTERED', { kind: 'clean' }).tone).toBe('neutral');
    expect(headline('NOT_REGISTERED', { kind: 'pending' }).tone).toBe('neutral');
  });

  it('gives every tone its own icon, so colour is never the only signal', () => {
    const icons = new Map<string, string>();
    for (const match of MATCHES) {
      for (const outcome of OUTCOMES) {
        const { tone, icon } = headline(match, outcome);
        if (tone !== 'neutral') {
          expect(icons.get(tone) ?? icon).toBe(icon);
          icons.set(tone, icon);
        }
      }
    }
    expect(new Set(icons.values()).size).toBe(icons.size);
  });
});
