import type { BlockchainService } from '../blockchain/blockchain.service';
import { RegistrationStatus } from '../blockchain/chain-entry.entity';
import { sha256Hex } from '../blockchain/file-hash';
import type { StorageService } from '../storage/storage.service';
import { IntegrityService } from './integrity.service';
import type { StandardCopyService } from './standard-copy.service';
import type { Track } from './track.entity';
import type { TracksService } from './tracks.service';
import { buildMetadata } from './version-metadata';
import { Version } from './version.entity';
import type { VersionsService } from './versions.service';

const file = {
  buffer: Buffer.from('mix'),
  originalname: 'mix.wav',
} as Express.Multer.File;
const createdAt = new Date('2026-12-29T10:00:00Z');
const track = {
  id: 'track-1',
  title: 'Song',
  artist: null,
  createdAt,
} as Track;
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
  artifactType: 'mix',
  changeType: 'mix',
  description: 'louder vocals',
  source: null,
  originalFileName: 'mix.wav',
  durationSec: 40,
  createdAt,
  parentHashes: ['0xdrums'],
  authorName: 'Anna',
  authorAddress: '0xAnna',
  status: RegistrationStatus.Confirmed,
  signature: '0xsigned',
});
const signedMetadata = buildMetadata({
  track,
  version: { ...mix, parentIds: ['drums'] },
  createdAt,
  file: { name: 'mix.wav', sizeBytes: 3, sha256: mix.fileHash, uri: '' },
  audio: {
    sha256: '0xaudio',
    format: 'wav',
    channels: 2,
    durationSec: 40,
    madeWith: 'ffmpeg',
    uri: '',
  },
  parentHashes: ['0xdrums'],
});
mix.metadataHash = sha256Hex(signedMetadata);

function setup(sound = '0xaudio', stored = mix) {
  const versions = {
    findSigned: (by: { fileHash?: string; audioHash?: string }) =>
      Promise.resolve(
        by.fileHash === mix.fileHash || by.audioHash === mix.audioHash
          ? [stored]
          : [],
      ),
    ofTrack: () => Promise.resolve([drums, stored]),
    describe: ([v]: Version[]) => Promise.resolve([{ id: v.id }]),
  };
  const blockchain = {
    getVersion: jest.fn(() =>
      Promise.resolve({
        registeredAt: new Date(0),
        author: '0xAnna',
        metadataHash: mix.metadataHash,
        parents: ['0xdrums'],
      }),
    ),
  };
  const storage = {
    currentHash: jest.fn((_: string, hash: string) =>
      Promise.resolve<string | null>(hash),
    ),
    read: jest.fn(() => Promise.resolve<Buffer | null>(signedMetadata)),
  };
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
      record: 'VALID',
      changedFields: [],
    });
  });

  it('names what was edited only in the database, although the chain is right', async () => {
    const edited = Object.assign(new Version(), mix, {
      description: 'something else',
      authorName: 'Piotr',
    });

    expect(
      (await setup('0xaudio', edited).service.check(file)).matches[0],
    ).toMatchObject({
      chain: 'REGISTERED',
      storage: { metadata: 'VALID' },
      record: 'CHANGED',
      changedFields: ['description', 'authorName'],
    });
  });

  it('does not compare the database with metadata that is missing or not the signed one', async () => {
    const { service, storage } = setup();
    storage.read
      .mockResolvedValueOnce(null)
      .mockResolvedValueOnce(Buffer.from('{}'));

    for (const metadata of ['MISSING', 'CHANGED']) {
      expect((await service.check(file)).matches[0]).toMatchObject({
        storage: { metadata },
        record: 'UNAVAILABLE',
        changedFields: [],
      });
    }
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
      metadataHash: mix.metadataHash,
      parents: ['0xdrums'],
    });

    expect((await service.check(file)).matches[0].chain).toBe('CHAIN_MISMATCH');
  });

  it('still answers when the chain and the storage fail', async () => {
    const { service, blockchain, storage } = setup();
    blockchain.getVersion.mockRejectedValue(new Error('offline'));
    storage.currentHash
      .mockResolvedValueOnce('0xother')
      .mockResolvedValueOnce(null);
    storage.read.mockRejectedValue(new Error('offline'));

    expect((await service.check(file)).matches[0]).toMatchObject({
      chain: 'CHAIN_UNAVAILABLE',
      storage: {
        original: 'CHANGED',
        standard: 'MISSING',
        metadata: 'UNAVAILABLE',
      },
      record: 'UNAVAILABLE',
    });
  });
});
