import type { BlockchainService } from '../blockchain/blockchain.service';
import { RegistrationStatus } from '../blockchain/chain-entry.entity';
import { sha256Hex } from '../blockchain/file-hash';
import type { StorageService } from '../storage/storage.service';
import { IntegrityService } from './integrity.service';
import type { StandardCopyService } from './standard-copy.service';
import type { TracksService } from './tracks.service';
import { Version } from './version.entity';
import type { VersionsService } from './versions.service';

const file = {
  buffer: Buffer.from('mix'),
  originalname: 'mix.wav',
} as Express.Multer.File;
const drums = Object.assign(new Version(), {
  id: 'drums',
  trackId: 'track-1',
  fileHash: '0xdrums',
  parentHashes: [],
  signature: '0xsigned',
});
const mix = Object.assign(new Version(), {
  id: 'mix',
  trackId: 'track-1',
  fileHash: sha256Hex(file.buffer),
  audioHash: '0xaudio',
  metadataHash: '0xmeta',
  parentHashes: ['0xdrums'],
  authorAddress: '0xAnna',
  status: RegistrationStatus.Confirmed,
  signature: '0xsigned',
});

function setup(sound = '0xaudio') {
  const versions = {
    findSigned: (by: { fileHash?: string; audioHash?: string }) =>
      Promise.resolve(
        by.fileHash === mix.fileHash || by.audioHash === mix.audioHash
          ? [mix]
          : [],
      ),
    ofTrack: () => Promise.resolve([drums, mix]),
    describe: ([v]: Version[]) => Promise.resolve([{ id: v.id }]),
  };
  const blockchain = {
    getVersion: jest.fn(() =>
      Promise.resolve({
        registeredAt: new Date(0),
        author: '0xAnna',
        metadataHash: '0xmeta',
        parents: ['0xdrums'],
      }),
    ),
  };
  const storage = {
    currentHash: jest.fn((_: string, hash: string) =>
      Promise.resolve<string | null>(hash),
    ),
  };
  const track = { id: 'track-1', title: 'Song', createdAt: new Date(0) };
  const service = new IntegrityService(
    versions as unknown as VersionsService,
    { get: () => Promise.resolve(track) } as unknown as TracksService,
    blockchain as unknown as BlockchainService,
    storage as unknown as StorageService,
    {
      make: () => Promise.resolve({ copy: { sha256: sound } }),
    } as unknown as StandardCopyService,
  );
  return { service, blockchain, storage };
}

describe('IntegrityService', () => {
  it('finds the exact version, its place in the history and intact files', async () => {
    const result = await setup().service.check(file);

    expect(result.match).toBe('EXACT_FILE');
    expect(result.matches[0]).toMatchObject({
      version: { id: 'mix' },
      history: { generation: 2, parentIds: ['drums'], versionsInTrack: 2 },
      chain: 'REGISTERED',
      storage: { original: 'VALID', standard: 'VALID', metadata: 'VALID' },
    });
  });

  it('recognises the same sound in another file, and says when nothing fits', async () => {
    const other = { ...file, buffer: Buffer.from('mix with new tags') };

    expect((await setup().service.check(other)).match).toBe('SAME_AUDIO');
    expect(await setup('0xnew').service.check(other)).toMatchObject({
      match: 'NONE',
      matches: [],
    });
  });

  it('reports a database that no longer says what the chain says', async () => {
    const { service, blockchain } = setup();
    blockchain.getVersion.mockResolvedValue({
      registeredAt: new Date(0),
      author: '0xPiotr',
      metadataHash: '0xmeta',
      parents: ['0xdrums'],
    });

    expect((await service.check(file)).matches[0].chain).toBe('CHAIN_MISMATCH');
  });

  it('still answers when the chain and the storage fail', async () => {
    const { service, blockchain, storage } = setup();
    blockchain.getVersion.mockRejectedValue(new Error('offline'));
    storage.currentHash
      .mockResolvedValueOnce('0xother')
      .mockResolvedValueOnce(null)
      .mockRejectedValueOnce(new Error('offline'));

    expect((await service.check(file)).matches[0]).toMatchObject({
      chain: 'CHAIN_UNAVAILABLE',
      storage: {
        original: 'CHANGED',
        standard: 'MISSING',
        metadata: 'UNAVAILABLE',
      },
    });
  });
});
