import { toSongResponse } from './song.dto';
import { Song, SongStatus } from './song.entity';

function makeSong(overrides: Partial<Song>): Song {
  return Object.assign(new Song(), {
    id: 'song-1',
    title: 'Glass Harbour',
    artist: 'Mira Kos',
    originalFileName: 'glass_harbour.flac',
    fileHash: '0x' + '11'.repeat(32),
    status: SongStatus.Submitted,
    attempts: 1,
    txHash: '0xtx',
    submittedAt: new Date('2026-11-29T13:46:05Z'),
    blockNumber: null,
    registeredAt: null,
    registrant: null,
    lastError: null,
    createdAt: new Date('2026-11-29T13:46:02Z'),
    ...overrides,
  });
}

describe('toSongResponse', () => {
  it('has no confirmations while the transaction is not mined', () => {
    expect(toSongResponse(makeSong({}), 1283, 2)).toMatchObject({
      blockNumber: null,
      confirmations: null,
      requiredConfirmations: 2,
    });
  });

  it('counts the mining block as the first confirmation', () => {
    expect(
      toSongResponse(makeSong({ blockNumber: 1283 }), 1283, 2),
    ).toMatchObject({ blockNumber: 1283, confirmations: 1 });
    expect(
      toSongResponse(makeSong({ blockNumber: 1283 }), 1290, 2),
    ).toMatchObject({ confirmations: 8 });
  });

  it('has no confirmations when the current block is unknown', () => {
    expect(
      toSongResponse(makeSong({ blockNumber: 1283 }), null, 2).confirmations,
    ).toBeNull();
  });

  it('includes the registrant and registration time once confirmed', () => {
    const response = toSongResponse(
      makeSong({
        status: SongStatus.Confirmed,
        blockNumber: 1283,
        registrant: '0xf39F',
        registeredAt: new Date('2026-11-29T13:46:30Z'),
      }),
      1284,
      2,
    );

    expect(response).toMatchObject({
      status: 'CONFIRMED',
      registrant: '0xf39F',
      registeredAt: '2026-11-29T13:46:30.000Z',
      confirmations: 2,
    });
  });
});
