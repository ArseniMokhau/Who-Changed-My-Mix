import { describe, expect, it } from 'vitest';
import type { IntegrityCheck, IntegrityMatch } from '@/api/types';
import { integrityChecks, integrityHeadline } from './integrity';

const found = {
  version: { fileName: 'mix.wav' },
  track: { title: 'Song' },
  chain: 'REGISTERED',
  storage: { original: 'VALID', standard: 'CHANGED', metadata: 'UNAVAILABLE' },
  record: 'UNAVAILABLE',
  changedFields: [],
} as unknown as IntegrityMatch;

describe('integrityHeadline', () => {
  it('tells the exact file, the same sound and an unknown file apart', () => {
    const tone = (match: IntegrityCheck['match'], matches: IntegrityMatch[]) =>
      integrityHeadline({ fileName: 'x.wav', fileHash: '0x1', match, matches }).tone;

    expect(tone('EXACT_FILE', [found])).toBe('original');
    expect(tone('SAME_AUDIO', [found])).toBe('modified');
    expect(tone('NONE', [])).toBe('neutral');
  });
});

describe('integrityChecks', () => {
  it('reports a changed copy as an error, but not one that could not be read', () => {
    expect(integrityChecks(found).map((c) => c.tone)).toEqual(['original', 'original', 'error', 'neutral', 'neutral']);
  });

  it('names the fields that were edited only in the database', () => {
    const edited: IntegrityMatch = { ...found, record: 'CHANGED', changedFields: ['description', 'authorName'] };

    expect(integrityChecks(edited).at(-1)).toMatchObject({
      name: 'Database entry',
      text: 'Not as signed: description, author',
      tone: 'error',
    });
  });
});
