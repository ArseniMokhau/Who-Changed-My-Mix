import type { Queue } from 'bull';
import type { Repository } from 'typeorm';
import type { BlockchainConfig } from '../blockchain/blockchain.config';
import type { BlockchainService } from '../blockchain/blockchain.service';
import { Song, SongStatus } from './song.entity';
import { SongRegistrationService } from './song-registration.service';

const config: BlockchainConfig = {
  rpcUrl: 'http://chain.test',
  deploymentFile: 'unused.json',
  privateKey: undefined,
  confirmations: 2,
  batchIntervalMs: 5_000,
  batchSize: 100,
  submitTimeoutMs: 120_000,
  maxAttempts: 3,
  readTimeoutMs: 1_000,
};

function makeSong(overrides: Partial<Song>): Song {
  return Object.assign(new Song(), {
    id: 'song-1',
    title: 'Song',
    artist: null,
    originalFileName: 'song.wav',
    fileHash: '0x' + '11'.repeat(32),
    status: SongStatus.Pending,
    attempts: 0,
    txHash: null,
    submittedAt: null,
    blockNumber: null,
    registeredAt: null,
    registrant: null,
    lastError: null,
    createdAt: new Date('2026-11-20T12:00:00Z'),
    ...overrides,
  });
}

function setup(songsByStatus: Partial<Record<SongStatus, Song[]>>) {
  const songs = {
    find: jest.fn(({ where }: { where: { status: SongStatus } }) =>
      Promise.resolve(songsByStatus[where.status] ?? []),
    ),
    update: jest.fn(() => Promise.resolve()),
  };
  const blockchain = {
    getBlockNumber: jest.fn(),
    getMinedTransaction: jest.fn(),
    getRecord: jest.fn(),
    submitBatch: jest.fn(),
  };
  const service = new SongRegistrationService(
    songs as unknown as Repository<Song>,
    blockchain as unknown as BlockchainService,
    config,
    {} as Queue,
  );
  return { service, songs, blockchain };
}

describe('SongRegistrationService.tick', () => {
  const now = new Date('2026-11-20T12:00:30Z');

  it('sends all pending songs in one batch and marks them submitted', async () => {
    const pending = [
      makeSong({ id: 'a', fileHash: '0x' + 'aa'.repeat(32) }),
      makeSong({ id: 'b', fileHash: '0x' + 'bb'.repeat(32) }),
    ];
    const { service, songs, blockchain } = setup({
      [SongStatus.Pending]: pending,
    });
    blockchain.submitBatch.mockResolvedValue('0xtx');

    await service.tick(now);

    expect(blockchain.submitBatch).toHaveBeenCalledTimes(1);
    expect(blockchain.submitBatch).toHaveBeenCalledWith([
      pending[0].fileHash,
      pending[1].fileHash,
    ]);
    expect(songs.update).toHaveBeenCalledWith(
      { id: expect.anything() as unknown },
      expect.objectContaining({
        status: SongStatus.Submitted,
        txHash: '0xtx',
        submittedAt: now,
      }),
    );
  });

  it('leaves songs pending when the chain cannot be reached', async () => {
    const { service, songs, blockchain } = setup({
      [SongStatus.Pending]: [makeSong({})],
    });
    blockchain.submitBatch.mockRejectedValue(new Error('connect ECONNREFUSED'));

    await expect(service.tick(now)).rejects.toThrow('ECONNREFUSED');
    expect(songs.update).not.toHaveBeenCalled();
  });

  it('confirms a submitted song once it has enough confirmations', async () => {
    const submitted = makeSong({
      status: SongStatus.Submitted,
      txHash: '0xtx',
      submittedAt: new Date('2026-11-20T12:00:00Z'),
      attempts: 1,
    });
    const registeredAt = new Date('2026-11-20T12:00:12Z');
    const { service, songs, blockchain } = setup({
      [SongStatus.Submitted]: [submitted],
    });
    blockchain.getBlockNumber.mockResolvedValue(6);
    blockchain.getMinedTransaction.mockResolvedValue({
      blockNumber: 5,
      succeeded: true,
    });
    blockchain.getRecord.mockResolvedValue({ registeredAt, registrant: '0x1' });

    await service.tick(now);

    expect(songs.update).toHaveBeenCalledWith('song-1', {
      status: SongStatus.Confirmed,
      blockNumber: 5,
      registeredAt,
      registrant: '0x1',
      lastError: null,
    });
  });

  it('stores the mined block while waiting for more confirmations', async () => {
    const submitted = makeSong({
      status: SongStatus.Submitted,
      txHash: '0xtx',
      submittedAt: new Date('2026-11-20T12:00:00Z'),
      attempts: 1,
    });
    const { service, songs, blockchain } = setup({
      [SongStatus.Submitted]: [submitted],
    });
    blockchain.getBlockNumber.mockResolvedValue(5);
    blockchain.getMinedTransaction.mockResolvedValue({
      blockNumber: 5,
      succeeded: true,
    });

    await service.tick(now);

    expect(songs.update).toHaveBeenCalledTimes(1);
    expect(songs.update).toHaveBeenCalledWith('song-1', { blockNumber: 5 });
  });

  it('does not write again while the stored mined block is unchanged', async () => {
    const submitted = makeSong({
      status: SongStatus.Submitted,
      txHash: '0xtx',
      submittedAt: new Date('2026-11-20T12:00:00Z'),
      attempts: 1,
      blockNumber: 5,
    });
    const { service, songs, blockchain } = setup({
      [SongStatus.Submitted]: [submitted],
    });
    blockchain.getBlockNumber.mockResolvedValue(5);
    blockchain.getMinedTransaction.mockResolvedValue({
      blockNumber: 5,
      succeeded: true,
    });

    await service.tick(now);

    expect(songs.update).not.toHaveBeenCalled();
  });

  it('puts a reverted song back to pending for another attempt', async () => {
    const submitted = makeSong({
      status: SongStatus.Submitted,
      txHash: '0xtx',
      submittedAt: new Date('2026-11-20T12:00:00Z'),
      attempts: 1,
    });
    const { service, songs, blockchain } = setup({
      [SongStatus.Submitted]: [submitted],
    });
    blockchain.getBlockNumber.mockResolvedValue(10);
    blockchain.getMinedTransaction.mockResolvedValue({
      blockNumber: 5,
      succeeded: false,
    });

    await service.tick(now);

    expect(songs.update).toHaveBeenCalledWith(
      'song-1',
      expect.objectContaining({
        status: SongStatus.Pending,
        txHash: null,
        blockNumber: null,
      }),
    );
  });
});
