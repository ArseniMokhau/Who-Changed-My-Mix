import { describe, expect, it } from 'vitest';
import type { Comparison, ComparisonReport, FoundChange } from '@/api/types';
import { changeAmount, changeName, claimNote, marksOf, signed, stemRows, textOrigin } from './comparison';

const change = (fields: Partial<FoundChange>): FoundChange => ({
  type: 'gain',
  scope: 'master',
  confidence: 0.9,
  stem: null,
  amount: null,
  detail: null,
  ...fields,
});

function comparison(changeType: string, scopes: ComparisonReport['scopes'], isDirectChild = true): Comparison {
  return { isDirectChild, suspect: { changeType }, report: { scopes } } as Comparison;
}

describe('changes', () => {
  it('names the stem and the change', () => {
    expect(changeName(change({ type: 'stem_gain', stem: 'drums' }))).toBe('Drums: volume');
    expect(changeName(change({ type: 'stem_added', stem: 'other' }))).toBe('Other instruments: added');
    expect(changeName(change({ type: 'compression' }))).toBe('Compression');
  });

  it('gives every amount its own unit', () => {
    expect(changeAmount(change({ amount: 6.9 }))).toBe('+6.9 dB');
    expect(changeAmount(change({ type: 'tempo', amount: 0.9 }))).toBe('−10.0 %');
    expect(changeAmount(change({ type: 'pitch', amount: 2 }))).toBe('+2.0 semitones');
    expect(changeAmount(change({ type: 'cut', amount: 6.91 }))).toBe('6.9 s cut out');
    expect(changeAmount(change({ type: 'cut', amount: -3 }))).toBe('3.0 s added');
    expect(changeAmount(change({ type: 'compression' }))).toBeNull();
  });
});

describe('claimNote', () => {
  it('compares what the author says with what was measured', () => {
    expect(claimNote(comparison('mix', { mix: 0.9 }))?.tone).toBe('original');
    expect(claimNote(comparison('mix', { mix: 0.9, master: 0.8 }))?.text).toContain('found: mix, master');
    expect(claimNote(comparison('metadata', {}))?.tone).toBe('modified');
  });

  it('does not accuse the author when nothing could be named', () => {
    expect(claimNote(comparison('master', {}))?.tone).toBe('neutral');
  });

  it('says nothing when the claim is not about this pair', () => {
    expect(claimNote(comparison('mix', { edit: 0.9 }, false))).toBeNull();
    expect(claimNote(comparison('other', { edit: 0.9 }))).toBeNull();
  });
});

describe('measurements', () => {
  it('places the marks on the compared file, in order and inside the strip', () => {
    const marks = marksOf({ different: [{ start: 30, end: 45 }], cuts: [{ at: 10, missing: 6.9 }] }, 40);

    expect(marks.map((m) => [m.left, m.width])).toEqual([[25, 0], [75, 25]]);
    expect(marks[0].text).toBe('0:10: 6.9 s cut out here');
  });

  it('shows no sign for a change that rounds to nothing', () => {
    expect([signed(-0.01, 'dB'), signed(0.01, 'dB'), signed(0.4, 'dB')]).toEqual(['0.0 dB', '0.0 dB', '+0.4 dB']);
  });

  it('shows how strong a stem was in both files', () => {
    expect(stemRows({ vocals: { share_before_db: -39.4, share_after_db: -8 } })).toEqual([
      { name: 'Vocals', before: '−39.4 dB', after: '−8.0 dB' },
    ]);
  });
});

describe('textOrigin', () => {
  it('admits when sentences of the language model were replaced', () => {
    const text = (writers: string[]) =>
      ({ textStatus: 'CHECKED', text: { text: '', sentences: writers.map((written_by) => ({ written_by })) } }) as Comparison;

    expect(textOrigin(text(['language model']))).toContain('Every sentence was checked');
    expect(textOrigin(text(['language model', 'template']))).toContain('replaced');
  });
});
