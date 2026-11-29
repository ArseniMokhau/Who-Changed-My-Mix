import type { AiLabel, AiSegment } from '@/api/types';
import { THRESHOLD } from './format';

/**
 * The verdict for one segment, by the same rule as the whole file (AI/ai-worker/analysis_result.py):
 * edited when 1 - P(original) is above the threshold, and then the more likely of the two edits.
 * `confidence` is the model's probability for that verdict, rounded to two decimals.
 */
export function segmentVerdict(segment: AiSegment): { label: AiLabel; confidence: number } {
  const { original, time_stretch, pitch_shift } = segment.probs;
  const edited = 1 - original;
  if (edited <= THRESHOLD) {
    return { label: 'original', confidence: Math.round(original * 100) / 100 };
  }
  return {
    label: pitch_shift > time_stretch ? 'pitch_shift' : 'time_stretch',
    confidence: Math.round(edited * 100) / 100,
  };
}
