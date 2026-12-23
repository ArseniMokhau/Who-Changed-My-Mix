import { Wallet } from 'ethers';
import type { Repository } from 'typeorm';
import type { BlockchainConfig } from '../blockchain/blockchain.config';
import type { BlockchainService } from '../blockchain/blockchain.service';
import { RegistrationStatus } from '../blockchain/chain-entry.entity';
import { sha256Hex } from '../blockchain/file-hash';
import {
  signatureRequest,
  VERSION_TYPES,
} from '../blockchain/version-signature';
import type { VersionMessage } from '../blockchain/version-signature';
import type { StorageService } from '../storage/storage.service';
import type { StandardCopyService } from './standard-copy.service';
import type { TracksService } from './tracks.service';
import { Version } from './version.entity';
import type { NewVersion } from './version-rules';
import { messageOf, VersionsService } from './versions.service';

const CONTRACT = '0x5FbDB2315678afecb367f032d93F642f64180aa3';
const author = new Wallet('0x' + '11'.repeat(32));
const stranger = new Wallet('0x' + '22'.repeat(32));
const input: NewVersion = {
  artifactType: 'stem',
  changeType: 'initial',
  description: null,
  source: 'Reaper',
  authorName: 'Anna',
  authorAddress: author.address,
  parentIds: [],
};
const file = {
  buffer: Buffer.from('audio'),
  originalname: 'bębny.wav',
  size: 5,
} as Express.Multer.File;

function setup() {
  const rows: Version[] = [];
  const stored = new Map<string, Buffer>();
  const repository = {
    create: (v: Partial<Version>) =>
      Object.assign(new Version(), {
        signature: null,
        blockNumber: null,
        status: RegistrationStatus.Pending,
        ...v,
      }),
    save: jest.fn((v: Version) => {
      v.id = `version-${rows.length + 1}`;
      rows.push(v);
      return Promise.resolve(v);
    }),
    findOne: ({ where }: { where: { id: string } }) =>
      Promise.resolve(rows.find((v) => v.id === where.id) ?? null),
    find: ({ where }: { where: { fileHash: string } }) =>
      Promise.resolve(
        rows.filter(
          (v) => v.signature !== null && v.fileHash === where.fileHash,
        ),
      ),
    update: jest.fn((id: string, changes: Partial<Version>) => {
      Object.assign(rows.find((v) => v.id === id)!, changes);
      return Promise.resolve();
    }),
  };
  const storage = {
    uri: (kind: string, hash: string) => `s3://versions/${kind}/${hash}`,
    put: jest.fn((kind: string, hash: string, data: Buffer) => {
      stored.set(`${kind}/${hash}`, data);
      return Promise.resolve();
    }),
  };
  const blockchain = {
    getSignatureRequest: jest.fn((message: VersionMessage) =>
      Promise.resolve(signatureRequest(31337, CONTRACT, message)),
    ),
  };
  const track = { id: 'track-1', title: 'Song', artist: null };
  const copy = {
    sha256: '0xaudio',
    format: 'WAV',
    channels: 2,
    durationSec: 1,
  };
  const service = new VersionsService(
    repository as unknown as Repository<Version>,
    { get: () => Promise.resolve(track) } as unknown as TracksService,
    blockchain as unknown as BlockchainService,
    storage as unknown as StorageService,
    {
      make: () => Promise.resolve({ wav: Buffer.from('wav'), copy }),
    } as unknown as StandardCopyService,
    { confirmations: 2 } as BlockchainConfig,
  );
  const signedBy = (wallet: Wallet, version: Version) => {
    const { domain, message } = signatureRequest(
      31337,
      CONTRACT,
      messageOf(version),
    );
    return wallet.signTypedData(domain, VERSION_TYPES, message);
  };
  return { service, repository, storage, blockchain, stored, signedBy };
}

describe('VersionsService.propose', () => {
  it('stores the file, the copy and metadata whose hash the author will sign', async () => {
    const { service, stored } = setup();

    const version = await service.propose('track-1', file, input);

    const metadata = stored.get(`metadata/${version.metadataHash}`)!;
    expect(sha256Hex(metadata)).toBe(version.metadataHash);
    expect(JSON.parse(metadata.toString('utf8'))).toMatchObject({
      author: { name: 'Anna', address: author.address },
      source: 'Reaper',
      file: {
        name: 'bębny.wav',
        sha256: version.fileHash,
        uri: `s3://versions/original/${version.fileHash}`,
      },
      parents: [],
    });
    expect(stored.has(`original/${version.fileHash}`)).toBe(true);
    expect(stored.has('standard/0xaudio')).toBe(true);
    expect((await service.describe([version]))[0].status).toBe(
      'AWAITING_SIGNATURE',
    );
  });

  it('saves nothing and answers 503 when the storage is down', async () => {
    const { service, storage, repository } = setup();
    storage.put.mockRejectedValue(new Error('ECONNREFUSED'));

    await expect(service.propose('track-1', file, input)).rejects.toMatchObject(
      { status: 503 },
    );
    expect(repository.save).not.toHaveBeenCalled();
  });
});

describe('VersionsService.sign', () => {
  it("accepts the author's signature and queues the version", async () => {
    const { service, signedBy } = setup();
    const version = await service.propose('track-1', file, input);

    const signed = await service.sign(
      version.id,
      await signedBy(author, version),
    );

    expect(signed.status).toBe(RegistrationStatus.Pending);
    expect((await service.describe([signed]))[0]).toMatchObject({
      status: 'PENDING',
      signatureRequest: null,
    });
  });

  it("refuses somebody else's signature", async () => {
    const { service, repository, signedBy } = setup();
    const version = await service.propose('track-1', file, input);

    await expect(
      service.sign(version.id, await signedBy(stranger, version)),
    ).rejects.toMatchObject({ status: 400 });
    expect(repository.update).not.toHaveBeenCalled();
  });

  it('gives a file to whoever signs it first', async () => {
    const { service, signedBy } = setup();
    const first = await service.propose('track-1', file, input);
    const second = await service.propose('track-1', file, {
      ...input,
      authorAddress: stranger.address,
    });
    await service.sign(first.id, await signedBy(author, first));

    await expect(
      service.sign(second.id, await signedBy(stranger, second)),
    ).rejects.toMatchObject({ status: 400 });
    await expect(service.propose('track-1', file, input)).rejects.toMatchObject(
      { status: 400 },
    );
  });

  it('starts over when the author signs a failed version again', async () => {
    const { service, repository, signedBy } = setup();
    const version = await service.propose('track-1', file, input);
    const signature = await signedBy(author, version);
    await service.sign(version.id, signature);
    await repository.update(version.id, {
      status: RegistrationStatus.Failed,
      attempts: 3,
    });

    const again = await service.sign(version.id, signature);

    expect(again).toMatchObject({
      status: RegistrationStatus.Pending,
      attempts: 0,
    });
  });
});
