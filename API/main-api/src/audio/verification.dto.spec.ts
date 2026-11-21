import { AudioMetadata } from './audio.entity';
import { Song, SongStatus } from '../songs/song.entity';
import { toAiState, toVerificationResponse } from './verification.dto';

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
    manipulationScore: null,
    isManipulated: null,
    aiError: null,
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
    expect(toVerificationResponse(makeRecord({}), null)).toEqual({
      id: 'v-1',
      fileName: 'mix.wav',
      createdAt: '2026-11-22T10:00:00.000Z',
      blockchain: {
        fileHash: '0x' + 'ab'.repeat(32),
        match: 'NOT_REGISTERED',
        matchedSong: null,
      },
      ai: { status: 'PENDING', score: null, isManipulated: null, error: null },
    });
  });

  it('includes the matched song and the AI verdict', () => {
    const song = Object.assign(new Song(), {
      id: 's-1',
      title: 'Original',
      artist: 'Band',
      status: SongStatus.Confirmed,
    });
    const response = toVerificationResponse(
      makeRecord({
        status: 'completed',
        blockchainMatch: 'REGISTERED',
        matchedSongId: 's-1',
        manipulationScore: 0.12,
        isManipulated: false,
      }),
      song,
    );

    expect(response.blockchain.matchedSong).toEqual({
      id: 's-1',
      title: 'Original',
      artist: 'Band',
    });
    expect(response.ai).toEqual({
      status: 'COMPLETED',
      score: 0.12,
      isManipulated: false,
      error: null,
    });
  });

  it('passes the failure reason through', () => {
    const response = toVerificationResponse(
      makeRecord({ status: 'failed', aiError: 'Format not recognised.' }),
      null,
    );

    expect(response.ai).toEqual({
      status: 'FAILED',
      score: null,
      isManipulated: null,
      error: 'Format not recognised.',
    });
  });
});
