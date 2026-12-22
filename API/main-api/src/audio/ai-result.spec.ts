import { BadRequestException } from '@nestjs/common';
import { parseAiResultBody, toAiResultUpdate } from './ai-result';

const ID = '5b0c1a64-6f6e-4a53-9c43-2f0d1a2b3c4d';
const SEGMENT = {
  index: 0,
  startSec: 0,
  endSec: 3,
  probs: { original: 0.1, time_stretch: 0.8, pitch_shift: 0.1 },
};

function rejects(body: unknown, problem: string) {
  try {
    parseAiResultBody(body);
  } catch (error) {
    expect(error).toBeInstanceOf(BadRequestException);
    const response = (error as BadRequestException).getResponse() as {
      message: string[];
    };
    expect(response.message.join(' ')).toContain(problem);
    return;
  }
  throw new Error(`Expected the body to be rejected for: ${problem}`);
}

describe('parseAiResultBody', () => {
  it('accepts a completed result with segments, label and model version', () => {
    const body = {
      metadataId: ID,
      status: 'completed',
      score: 0.82,
      isManipulated: true,
      label: 'time_stretch',
      segments: [SEGMENT],
      modelVersion: 'mixauditor.pt@2026-10-26T21:13:05+00:00',
    };

    expect(parseAiResultBody(body)).toEqual(body);
  });

  it('accepts a completed result from an older worker without the new fields', () => {
    expect(
      parseAiResultBody({ metadataId: ID, score: 0.1, isManipulated: false }),
    ).toEqual({ metadataId: ID, score: 0.1, isManipulated: false });
  });

  it('accepts the classes of model v2', () => {
    const body = {
      metadataId: ID,
      score: 0.9,
      isManipulated: true,
      label: 'resample',
      segments: [
        {
          ...SEGMENT,
          probs: {
            original: 0.1,
            time_stretch: 0.2,
            pitch_shift: 0.1,
            resample: 0.9,
            reverb: 0,
          },
        },
      ],
    };

    expect(parseAiResultBody(body)).toEqual(body);
  });

  it('accepts a failure with its reason', () => {
    expect(
      parseAiResultBody({
        metadataId: ID,
        status: 'failed',
        error: 'No weights.',
      }),
    ).toEqual({ metadataId: ID, status: 'failed', error: 'No weights.' });
  });

  it('rejects bodies that are not objects or have no valid id', () => {
    rejects(null, 'body must be a JSON object');
    rejects({ score: 0.1, isManipulated: false }, 'metadataId');
    rejects(
      { metadataId: 'abc', score: 0.1, isManipulated: false },
      'metadataId',
    );
  });

  it('rejects a completed result without a valid score or verdict', () => {
    rejects({ metadataId: ID, isManipulated: true }, 'score');
    rejects({ metadataId: ID, score: 1.5, isManipulated: true }, 'score');
    rejects({ metadataId: ID, score: 0.5 }, 'isManipulated');
  });

  it('rejects an unknown status or label', () => {
    rejects({ metadataId: ID, status: 'done' }, 'status');
    rejects(
      { metadataId: ID, score: 0.5, isManipulated: true, label: 'chorus' },
      'label',
    );
  });

  it('rejects malformed segments', () => {
    const base = { metadataId: ID, score: 0.5, isManipulated: true };
    rejects({ ...base, segments: 'none' }, 'segments must be a list');
    rejects(
      { ...base, segments: Array.from({ length: 21 }, () => SEGMENT) },
      'at most 20',
    );
    rejects(
      {
        ...base,
        segments: [{ ...SEGMENT, probs: { ...SEGMENT.probs, original: 2 } }],
      },
      'segments[0].probs.original',
    );
    rejects(
      { ...base, segments: [{ ...SEGMENT, probs: { time_stretch: 1 } }] },
      'segments[0].probs.original',
    );
    rejects(
      {
        ...base,
        segments: [{ ...SEGMENT, probs: { ...SEGMENT.probs, chorus: 0.1 } }],
      },
      'segments[0].probs.chorus is not a known class',
    );
    rejects(
      { ...base, segments: [{ ...SEGMENT, endSec: -1 }] },
      'segments[0].endSec',
    );
  });
});

describe('toAiResultUpdate', () => {
  it('stores score, verdict, label, segments and model version for a completed analysis', () => {
    expect(
      toAiResultUpdate({
        metadataId: ID,
        status: 'completed',
        score: 0.82,
        isManipulated: true,
        label: 'time_stretch',
        segments: [SEGMENT],
        modelVersion: 'mixauditor.pt@x',
      }),
    ).toEqual({
      status: 'completed',
      manipulationScore: 0.82,
      isManipulated: true,
      aiError: null,
      label: 'time_stretch',
      segments: [SEGMENT],
      modelVersion: 'mixauditor.pt@x',
    });
  });

  it('treats a payload without status as completed (older workers)', () => {
    expect(
      toAiResultUpdate({ metadataId: ID, score: 0.1, isManipulated: false }),
    ).toEqual({
      status: 'completed',
      manipulationScore: 0.1,
      isManipulated: false,
      aiError: null,
      label: null,
      segments: null,
      modelVersion: null,
    });
  });

  it('stores the reason for a failed analysis and clears the result fields', () => {
    expect(
      toAiResultUpdate({
        metadataId: ID,
        status: 'failed',
        error: 'No trained weights.',
      }),
    ).toEqual({
      status: 'failed',
      manipulationScore: null,
      isManipulated: null,
      aiError: 'No trained weights.',
      label: null,
      segments: null,
      modelVersion: null,
    });
  });

  it('gives a failed analysis without a reason a generic one', () => {
    expect(toAiResultUpdate({ metadataId: ID, status: 'failed' }).aiError).toBe(
      'The AI worker reported a failure without a reason.',
    );
  });
});
