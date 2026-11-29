import { AudioMetadata } from './audio.entity';
import { Song, SongStatus } from '../songs/song.entity';
import { toAiState, toVerificationResponse } from './verification.dto';

const SEGMENT = {
  index: 0,
  startSec: 0,
  endSec: 3,
  probs: { original: 0.1, time_stretch: 0.8, pitch_shift: 0.1 },
};

function makeRecord(overrides: Partial<AudioMetadata>): AudioMetadata {
  return Object.assign(new AudioMetadata(), {
    id: 'v-1',
    originalFileName: 'mix.wav',
    storagePath: '/tmp/mix.wav',
    status: 'PENDING',
    blockchainHash: '0x' + 'ab'.repeat(32),
    blockchainMatch: 'NOT_REGISTERED',
    matchedSongId: null,
    createdAt: new Date('2026-11-22T10:00:00Z'),
    updatedAt: new Date('2026-11-22T10:00:01Z'),
    manipulationScore: null,
    isManipulated: null,
    aiError: null,
    label: null,
    segments: null,
    modelVersion: null,
    ...overrides,
  });
}

function makeSong(overrides: Partial<Song>): Song {
  return Object.assign(new Song(), {
    id: 's-1',
    title: 'Original',
    artist: 'Band',
    status: SongStatus.Confirmed,
    txHash: '0x' + 'cd'.repeat(32),
    blockNumber: 1276,
    registrant: '0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266',
    registeredAt: new Date('2026-11-22T09:00:00Z'),
    ...overrides,
  });
}

describe('toAiState', () => {
  it('maps the stored AI status to one consistent value', () => {
    expect(toAiState('PENDING')).toBe('PENDING');
    expect(toAiState('completed')).toBe('COMPLETED');
    expect(toAiState('failed')).toBe('FAILED');
  });
});

describe('toVerificationResponse', () => {
  it('describes a pending analysis of an unknown file', () => {
    expect(toVerificationResponse(makeRecord({}), null, 1284)).toEqual({
      id: 'v-1',
      fileName: 'mix.wav',
      createdAt: '2026-11-22T10:00:00.000Z',
      updatedAt: '2026-11-22T10:00:01.000Z',
      blockchain: {
        fileHash: '0x' + 'ab'.repeat(32),
        match: 'NOT_REGISTERED',
        matchedSong: null,
        proof: null,
      },
      ai: {
        status: 'PENDING',
        score: null,
        isManipulated: null,
        error: null,
        label: null,
        segments: null,
        modelVersion: null,
      },
    });
  });

  it('includes the label, segments and model version of a completed analysis', () => {
    const response = toVerificationResponse(
      makeRecord({
        status: 'completed',
        manipulationScore: 0.82,
        isManipulated: true,
        label: 'time_stretch',
        segments: [SEGMENT],
        modelVersion: 'mixauditor.pt@x',
      }),
      null,
      1284,
    );

    expect(response.ai).toEqual({
      status: 'COMPLETED',
      score: 0.82,
      isManipulated: true,
      error: null,
      label: 'time_stretch',
      segments: [SEGMENT],
      modelVersion: 'mixauditor.pt@x',
    });
  });

  it('adds the on-chain proof for a registered file', () => {
    const response = toVerificationResponse(
      makeRecord({ blockchainMatch: 'REGISTERED', matchedSongId: 's-1' }),
      makeSong({}),
      1284,
    );

    expect(response.blockchain.matchedSong).toEqual({
      id: 's-1',
      title: 'Original',
      artist: 'Band',
    });
    expect(response.blockchain.proof).toEqual({
      blockNumber: 1276,
      confirmations: 9,
      txHash: '0x' + 'cd'.repeat(32),
      registrar: '0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266',
      registeredAt: '2026-11-22T09:00:00.000Z',
    });
  });

  it('leaves confirmations empty when the current block is unknown', () => {
    const response = toVerificationResponse(
      makeRecord({ blockchainMatch: 'REGISTERED', matchedSongId: 's-1' }),
      makeSong({}),
      null,
    );

    expect(response.blockchain.proof?.confirmations).toBeNull();
  });

  it('has no proof unless the file matched as REGISTERED', () => {
    for (const match of [
      'PENDING',
      'CHAIN_MISMATCH',
      'CHAIN_UNAVAILABLE',
    ] as const) {
      const response = toVerificationResponse(
        makeRecord({ blockchainMatch: match, matchedSongId: 's-1' }),
        makeSong({}),
        1284,
      );
      expect(response.blockchain.proof).toBeNull();
    }
  });

  it('passes the failure reason through', () => {
    const response = toVerificationResponse(
      makeRecord({ status: 'failed', aiError: 'Format not recognised.' }),
      null,
      null,
    );

    expect(response.ai).toMatchObject({
      status: 'FAILED',
      error: 'Format not recognised.',
    });
  });
});
