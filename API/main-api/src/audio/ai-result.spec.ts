import { toAiResultUpdate } from './ai-result';

describe('toAiResultUpdate', () => {
  it('stores score and verdict for a completed analysis', () => {
    expect(
      toAiResultUpdate({
        metadataId: 'id-1',
        status: 'completed',
        score: 0.82,
        isManipulated: true,
      }),
    ).toEqual({
      status: 'completed',
      manipulationScore: 0.82,
      isManipulated: true,
      aiError: null,
    });
  });

  it('treats a payload without status as completed (older workers)', () => {
    expect(
      toAiResultUpdate({
        metadataId: 'id-1',
        score: 0.1,
        isManipulated: false,
      }),
    ).toEqual({
      status: 'completed',
      manipulationScore: 0.1,
      isManipulated: false,
      aiError: null,
    });
  });

  it('stores the reason for a failed analysis', () => {
    expect(
      toAiResultUpdate({
        metadataId: 'id-2',
        status: 'failed',
        error: 'No trained weights.',
      }),
    ).toEqual({
      status: 'failed',
      manipulationScore: null,
      isManipulated: null,
      aiError: 'No trained weights.',
    });
  });

  it('gives a failed analysis without a reason a generic one', () => {
    expect(toAiResultUpdate({ metadataId: 'id-3', status: 'failed' })).toEqual({
      status: 'failed',
      manipulationScore: null,
      isManipulated: null,
      aiError: 'The AI worker reported a failure without a reason.',
    });
  });
});
