import { BadRequestException } from '@nestjs/common';
import { RegistrationStatus } from '../blockchain/chain-entry.entity';
import { Version } from './version.entity';
import {
  changeTypeProblem,
  matchesChain,
  parentProblems,
  parseNewVersion,
  parseSignature,
  pickBatch,
} from './version-rules';

const ADDRESS = '0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266';
const ID = '11111111-1111-4111-8111-111111111111';
const OTHER_ID = '22222222-2222-4222-8222-222222222222';
const valid = {
  artifactType: 'mix',
  changeType: 'mix',
  authorName: ' Anna ',
  authorAddress: ADDRESS.toLowerCase(),
  parentIds: ID,
};

function problemsOf(run: () => unknown): string[] {
  try {
    run();
  } catch (error) {
    return (
      (error as BadRequestException).getResponse() as { message: string[] }
    ).message;
  }
  return [];
}

function makeVersion(overrides: Partial<Version>): Version {
  return Object.assign(new Version(), {
    id: ID,
    trackId: 'track-1',
    fileHash: '0xmix',
    audioHash: '0xaudio',
    metadataHash: '0xmeta',
    parentHashes: ['0xdrums', '0xbass'],
    authorAddress: ADDRESS,
    signature: '0xsigned',
    status: RegistrationStatus.Confirmed,
    ...overrides,
  });
}

describe('parseNewVersion', () => {
  it('trims text, adds the address checksum and accepts one parent as text', () => {
    expect(parseNewVersion(valid, true)).toEqual({
      artifactType: 'mix',
      changeType: 'mix',
      description: null,
      source: null,
      authorName: 'Anna',
      authorAddress: ADDRESS,
      parentIds: [ID],
    });
  });

  it('lists every problem at once', () => {
    expect(
      problemsOf(() =>
        parseNewVersion(
          {
            artifactType: 'song',
            changeType: 'initial',
            authorAddress: '0x1',
            parentIds: [ID, ID],
          },
          false,
        ),
      ),
    ).toEqual([
      'An audio file is required in the "file" field.',
      'artifactType must be one of stem, mix, master, draft.',
      'authorName is required.',
      'parentIds must not repeat a version.',
      'authorAddress must be a wallet address.',
      "changeType 'initial' is only for versions without parents.",
    ]);
  });

  it('wants a parent for every change that is not the first version', () => {
    expect(
      problemsOf(() => parseNewVersion({ ...valid, parentIds: '' }, true)),
    ).toEqual(["changeType 'mix' needs at least one parent."]);
  });
});

describe('parseSignature', () => {
  it('accepts 65 bytes in hex and nothing else', () => {
    const signature = '0x' + 'ab'.repeat(65);
    expect(parseSignature({ signature })).toBe(signature);
    expect(
      problemsOf(() => parseSignature({ signature: '0xab' })),
    ).toHaveLength(1);
    expect(problemsOf(() => parseSignature(undefined))).toHaveLength(1);
  });
});

describe('parentProblems', () => {
  it('accepts a signed version of the same track', () => {
    expect(parentProblems([ID], [makeVersion({})], 'track-1')).toEqual([]);
  });

  it('explains why a version cannot be a parent', () => {
    const problem = (overrides: Partial<Version>) =>
      parentProblems([ID], [makeVersion(overrides)], 'track-1')[0];

    expect(parentProblems([OTHER_ID], [], 'track-1')[0]).toContain('not found');
    expect(problem({ trackId: 'track-2' })).toContain('another track');
    expect(problem({ signature: null })).toContain('not signed');
    expect(problem({ status: RegistrationStatus.Failed })).toContain(
      'could not be registered',
    );
  });
});

describe('changeTypeProblem', () => {
  const parents = [makeVersion({ audioHash: '0xsame' })];

  it("believes 'metadata' only when the sound is the same as a parent's", () => {
    expect(changeTypeProblem('metadata', '0xsame', parents)).toBeNull();
    expect(changeTypeProblem('metadata', '0xother', parents)).toContain(
      'the sound differs',
    );
    expect(changeTypeProblem('edit', '0xother', parents)).toBeNull();
  });
});

describe('pickBatch', () => {
  const drums = { fileHash: 'drums', parentHashes: [] };
  const mix = { fileHash: 'mix', parentHashes: ['drums', 'bass'] };
  const master = { fileHash: 'master', parentHashes: ['mix'] };

  it('takes children together with parents that come earlier in the batch', () => {
    expect(pickBatch([drums, mix, master], new Set(['bass']), 100)).toEqual([
      drums,
      mix,
      master,
    ]);
  });

  it('leaves children waiting while a parent is not on its way', () => {
    expect(pickBatch([drums, mix, master], new Set(), 100)).toEqual([drums]);
  });

  it('counts parents towards the size, but always takes at least one version', () => {
    const sent = new Set(['bass']);
    expect(pickBatch([drums, mix, master], sent, 4)).toEqual([drums, mix]);
    expect(pickBatch([mix], new Set(['drums', 'bass']), 1)).toEqual([mix]);
  });
});

describe('matchesChain', () => {
  const chain = {
    registeredAt: new Date(0),
    author: ADDRESS,
    metadataHash: '0xmeta',
    parents: ['0xdrums', '0xbass'],
  };

  it('is true only when author, metadata and parents are all the same', () => {
    expect(matchesChain(makeVersion({}), chain)).toBe(true);
    expect(matchesChain(makeVersion({ metadataHash: '0xnew' }), chain)).toBe(
      false,
    );
    expect(matchesChain(makeVersion({ authorAddress: '0xno' }), chain)).toBe(
      false,
    );
    expect(
      matchesChain(makeVersion({ parentHashes: ['0xdrums'] }), chain),
    ).toBe(false);
  });
});
