import { describe, expect, it } from 'vitest';
import { segmentVerdict } from './segments';

const seg = (original: number, time_stretch: number, pitch_shift: number) => ({
  index: 0,
  startSec: 0,
  endSec: 3,
  probs: { original, time_stretch, pitch_shift },
});

describe('segmentVerdict', () => {
  it('calls a segment original when P(original) is at least 0.5', () => {
    expect(segmentVerdict(seg(0.9, 0.05, 0.05))).toEqual({ label: 'original', confidence: 0.9 });
    expect(segmentVerdict(seg(0.5, 0.3, 0.2))).toEqual({ label: 'original', confidence: 0.5 });
  });

  it('uses the same rule as the file verdict: edited when 1 - P(original) is above 0.5', () => {
    // Original is the single largest class here, but the two edits together are 0.62.
    expect(segmentVerdict(seg(0.38, 0.29, 0.33))).toEqual({ label: 'pitch_shift', confidence: 0.62 });
  });

  it('picks the more likely edit for an edited segment', () => {
    expect(segmentVerdict(seg(0.1, 0.8, 0.1))).toEqual({ label: 'time_stretch', confidence: 0.9 });
  });
});
