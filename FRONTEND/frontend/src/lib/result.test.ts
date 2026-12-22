import { describe, expect, it } from 'vitest';
import type { Verification } from '@/api/types';
import { explanations, resultSteps, summary } from './result';

const NOW = new Date('2026-11-22T12:00:00Z');
const SEGMENT = { index: 0, startSec: 0, endSec: 3, probs: { original: 0.1, time_stretch: 0.8, pitch_shift: 0.1 } };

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
    blockchain: { fileHash: '0xab', match: overrides.match ?? 'NOT_REGISTERED', matchedSong: null, proof: null },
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

describe('resultSteps', () => {
  it('walks through hashing, the registry, the model and the verdict', () => {
    const steps = resultSteps(
      verification({
        ai: { status: 'COMPLETED', score: 0.82, isManipulated: true, label: 'time_stretch', segments: [SEGMENT, SEGMENT] },
      }),
      NOW,
    );

    expect(steps.map((s) => s.title)).toEqual([
      'Hashed the file',
      'Not in the registry',
      'Model listened',
      'Likely time-stretched',
    ]);
    expect(steps[2].detail).toBe('2 segments × 3 s turned into Mel spectrograms and classified.');
    expect(steps[3]).toMatchObject({ tone: 'modified', detail: 'Score 0.82, above the 0.50 line.' });
  });

  it('names a second edit in the verdict', () => {
    const both = { ...SEGMENT, probs: { original: 0.1, time_stretch: 0.9, pitch_shift: 0.8, resample: 0.1, reverb: 0 } };
    const steps = resultSteps(
      verification({ ai: { status: 'COMPLETED', score: 0.9, isManipulated: true, label: 'time_stretch', segments: [both] } }),
      NOW,
    );
    expect(steps[3].detail).toBe('Score 0.90, above the 0.50 line. Also heard: pitch-shifting.');
  });

  it('shows the model as listening and the verdict as waiting while pending', () => {
    const steps = resultSteps(verification({}), NOW);
    expect(steps[2]).toMatchObject({ title: 'Listening…', icon: 'clock' });
    expect(steps[3]).toMatchObject({ title: 'Waiting for the model', tone: 'neutral' });
  });

  it('shows the failure reason in the model step', () => {
    const steps = resultSteps(verification({ ai: { status: 'FAILED', error: 'Format not recognised.' } }), NOW);
    expect(steps[2]).toMatchObject({ title: 'Analysis failed', detail: 'Format not recognised.', tone: 'error' });
  });

  it('reports a clean verdict below the threshold in blue', () => {
    const steps = resultSteps(verification({ ai: { status: 'COMPLETED', score: 0.07, isManipulated: false } }), NOW);
    expect(steps[3]).toMatchObject({
      title: 'No speed or pitch changes',
      tone: 'original',
      detail: 'Score 0.07, below the 0.50 line.',
    });
  });
});

describe('summary', () => {
  const stretch = { index: 0, startSec: 0, endSec: 3, probs: { original: 0.1, time_stretch: 0.8, pitch_shift: 0.1 } };
  const clean = { index: 1, startSec: 3, endSec: 6, probs: { original: 0.9, time_stretch: 0.05, pitch_shift: 0.05 } };

  it('counts the segments where the model heard the edit', () => {
    const v = verification({
      ai: { status: 'COMPLETED', score: 0.6, isManipulated: true, label: 'time_stretch', segments: [stretch, stretch, clean] },
    });
    expect(summary(v, NOW)).toBe(
      'The exact bytes are not in the registry, and the model heard time-stretching in 2 of 3 segments.',
    );
  });

  it('names the matched song for a registered file', () => {
    const v = verification({ match: 'REGISTERED', ai: { status: 'COMPLETED', score: 0.05, isManipulated: false, segments: [clean] } });
    v.blockchain.matchedSong = { id: 's-1', title: 'Glass Harbour', artist: 'Mira Kos' };
    expect(summary(v, NOW)).toBe(
      'These exact bytes are registered as “Glass Harbour” by Mira Kos, and the model found no speed or pitch changes in 1 segment.',
    );
  });

  it('says the model is still listening while pending', () => {
    expect(summary(verification({}), NOW)).toBe(
      'The exact bytes are not in the registry; the model is still listening.',
    );
  });
});

describe('explanations', () => {
  it('explains chain problems, AI failures and the timeout', () => {
    expect(explanations(verification({ match: 'CHAIN_MISMATCH' }), NOW)[0]).toContain('restarted');
    expect(explanations(verification({ match: 'CHAIN_UNAVAILABLE' }), NOW)[0]).toContain('did not answer');
    expect(explanations(verification({ ai: { status: 'FAILED', error: 'Bad file.' } }), NOW)[0]).toContain('Bad file.');
    expect(explanations(verification({ createdAt: '2026-11-22T11:50:00Z' }), NOW)[0]).toContain('2 minutes');
  });

  it('has nothing to explain for a normal result', () => {
    expect(
      explanations(verification({ match: 'REGISTERED', ai: { status: 'COMPLETED', score: 0.1, isManipulated: false } }), NOW),
    ).toEqual([]);
  });
});
