import type { AiLabel, AiSegment, EditLabel } from '@/api/types';
import { THRESHOLD } from './format';

export const EDIT_LABELS: EditLabel[] = ['time_stretch', 'pitch_shift', 'resample', 'reverb'];

/**
 * The verdict for one segment, by the same rule as the whole file (AI/ai-worker/analysis_result.py):
 * edited when 1 - P(original) is above the threshold, and then the most likely edit.
 * `confidence` is the model's probability for that verdict, rounded to two decimals.
 */
export function segmentVerdict(segment: AiSegment): { label: AiLabel; confidence: number } {
  const { probs } = segment;
  const edited = 1 - probs.original;
  if (edited <= THRESHOLD) {
    return { label: 'original', confidence: Math.round(probs.original * 100) / 100 };
  }
  const label = EDIT_LABELS.reduce((best, edit) => ((probs[edit] ?? 0) > (probs[best] ?? 0) ? edit : best));
  return { label, confidence: Math.round(edited * 100) / 100 };
}

/** Edits found besides the main one: model v2 can hear several edits in one file. */
export function otherEdits(segments: AiSegment[], main: EditLabel): EditLabel[] {
  const mean = (edit: EditLabel) => segments.reduce((sum, s) => sum + (s.probs[edit] ?? 0), 0) / segments.length;
  return EDIT_LABELS.filter((edit) => edit !== main && mean(edit) > THRESHOLD);
}
